using System.Net;
using System.Net.NetworkInformation;
using System.Net.Sockets;
using System.Buffers.Binary;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.Json.Serialization;
using Microsoft.VisualBasic.FileIO;

namespace MicaCollector;

public sealed record Source
{
    public char Code { get; init; }
    public bool Enabled { get; init; }
    public string Protocol { get; init; } = "ua";
    public string Address { get; init; } = "";
    public string ProgId { get; init; } = "OPCServer.WinCC";
    /// <summary>另开一个子进程，用 OPC A&amp;E 收 WinCC 自己的故障消息。只支持 DA 来源</summary>
    public bool Alarms { get; init; }
    public string AlarmProgId { get; init; } = "";
    public string Policy { get; init; } = "Basic256Sha256";
    public string SecurityMode { get; init; } = "SignAndEncrypt";
    public string TrustedSha256 { get; init; } = "";
    public string User { get; init; } = "";
    public string PasswordEncrypted { get; init; } = "";
    [JsonIgnore] public string Password { get; init; } = "";
    public string Target { get; init; } = "";
    public int Port { get; init; } = 5100;
    public string KeyEncrypted { get; init; } = "";
    [JsonIgnore] public string Key { get; init; } = "";
    public int PeriodSeconds { get; init; } = 1;
    public int[] RepeatSeconds { get; init; } = [2, 60, 900];
    public int ArchiveDays { get; init; } = 7;
    public long ArchiveBytes { get; init; } = 16L << 30;
    public Tag[] Tags { get; init; } = [];

    public void ValidateUaMode()
    {
        if (SecurityMode is not ("Sign" or "SignAndEncrypt" or "None"))
            throw new ArgumentException("UA 安全模式无效");
        if (SecurityMode == "None" && (User.Length > 0 || Password.Length > 0))
            throw new ArgumentException("None 不加密、不验证身份，只允许匿名连接，不能填写用户名或密码");
    }

    // /31 和 /32 没有子网广播地址。不能单靠最后一段是否为 255 来判断。
    internal static bool IsBroadcast(IPAddress target, IPAddress local, int prefix)
    {
        if (prefix is <= 0 or >= 31) return false;
        uint host = uint.MaxValue >> prefix;
        return BinaryPrimitives.ReadUInt32BigEndian(target.GetAddressBytes()) ==
            (BinaryPrimitives.ReadUInt32BigEndian(local.GetAddressBytes()) | host);
    }

    internal static IPAddress Unicast(string target, string field)
    {
        if (!IPAddress.TryParse(target, out var ip) || ip.AddressFamily != AddressFamily.InterNetwork ||
            ip.ToString() != target || ip.GetAddressBytes()[0] is 0 or >= 224)
            throw new ArgumentException($"请填写{field}的 IPv4 单播地址，不能使用 0.0.0.0、广播、组播或 IPv6 地址");
        return ip;
    }

    internal static IPAddress Destination(string target, string field = "MICA 服务器")
    {
        var ip = Unicast(target, field);
        try
        {
            foreach (var adapter in NetworkInterface.GetAllNetworkInterfaces())
                foreach (var local in adapter.GetIPProperties().UnicastAddresses)
                    if (local.Address.AddressFamily == AddressFamily.InterNetwork &&
                        IsBroadcast(ip, local.Address, local.PrefixLength))
                        throw new ArgumentException($"{field} IP 是本机所在子网的广播地址，请填写 IPv4 单播地址");
        }
        catch (NetworkInformationException ex)
        {
            throw new InvalidOperationException("无法读取本机网卡，不能核对目标 IP 是否为广播地址，请检查网络配置", ex);
        }
        return ip;
    }

    public void Validate()
    {
        if (Code is < 'A' or > 'Z' || Protocol is not ("da" or "ua") || PeriodSeconds is not (1 or 2 or 5 or 10))
            throw new ArgumentException("来源、协议或采集周期无效");
        if (ArchiveDays is < 1 or > 3650 || ArchiveBytes < 1024 * 1024 ||
            RepeatSeconds.Length > 3 || RepeatSeconds.Any(t => t is < 1 or > 3600) ||
            !RepeatSeconds.SequenceEqual(RepeatSeconds.Distinct().Order()))
            throw new ArgumentException("请检查存档天数、容量和重发间隔");
        PointFile.Validate(Tags);
        if (Protocol == "ua" && Address.Contains('@'))
            throw new ArgumentException("UA 地址中不得包含用户名或密码，请使用单独的输入框");
        if (Protocol == "ua") ValidateUaMode();
        if (!Enabled) return;
        if (string.IsNullOrWhiteSpace(Address) || Tags.Length == 0)
            throw new ArgumentException("启用来源前请填写地址和点表");
        if (Protocol == "da" && Alarms && string.IsNullOrWhiteSpace(AlarmProgId))
            throw new ArgumentException("请先查找或填写报警服务器 ProgID");
        Destination(Target);
        if (Port is < 1 or > 65535) throw new ArgumentException("目标端口必须在 1 到 65535 之间");
        if (!Convert.TryFromBase64String(Key, new byte[32], out int n) || n != 32)
            throw new ArgumentException("密钥必须是 32 字节的 Base64 文本");
        if (Protocol == "ua" && SecurityMode != "None" && TrustedSha256.Length != 64)
            throw new ArgumentException("请先测试连接并核对服务器证书");
    }
}

public interface ISecrets
{
    string Seal(string value);
    string Open(string value);
}

public sealed class MachineSecrets : ISecrets
{
    public string Seal(string value) => OperatingSystem.IsWindows()
        ? Convert.ToBase64String(ProtectedData.Protect(Encoding.UTF8.GetBytes(value), null, DataProtectionScope.LocalMachine))
        : throw new PlatformNotSupportedException();
    public string Open(string value) => OperatingSystem.IsWindows()
        ? Encoding.UTF8.GetString(ProtectedData.Unprotect(Convert.FromBase64String(value), null, DataProtectionScope.LocalMachine))
        : throw new PlatformNotSupportedException();
}

public sealed class Settings(string path, ISecrets secrets)
{
    public static readonly string Root = Path.Combine(Environment.GetFolderPath(
        Environment.SpecialFolder.CommonApplicationData), "MicaCollector");

    sealed record Config
    {
        [JsonPropertyName("sources")] public Source[] Sources { get; init; } = [new() { Code = 'A' }, new() { Code = 'B' }];
        [JsonPropertyName("relay")] public RelaySettings Relay { get; init; } = new();
    }

    Config Read()
    {
        if (!File.Exists(path)) return new();
        using var file = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.Read | FileShare.Delete);
        using var doc = JsonDocument.Parse(file);
        var root = doc.RootElement;
        // 旧版直接把来源数组写在根节点。
        return root.ValueKind == JsonValueKind.Array ? new Config { Sources = root.Deserialize<Source[]>()! }
            : root.Deserialize<Config>() ?? throw new InvalidDataException("配置内容为空");
    }

    public RelaySettings LoadRelay() => Read().Relay;

    /// <summary>转发子进程用：配置可能被手工改过，启动前再查一遍</summary>
    public RelaySettings CheckedRelay()
    {
        var config = Read();
        if (!config.Relay.Enabled) throw new InvalidOperationException("转发没有启用");
        config.Relay.Validate(config.Sources);
        return config.Relay;
    }

    // 服务只枚举已启用的代码，子进程仅解密自己的凭据。
    public char[] EnabledCodes() => Read().Sources.Where(s => s.Enabled && s.Code is >= 'A' and <= 'Z')
        .Select(s => s.Code).Distinct().ToArray();

    public char[] AlarmCodes() => Read().Sources.Where(s => s is { Enabled: true, Alarms: true, Protocol: "da", Code: >= 'A' and <= 'Z' })
        .Select(s => s.Code).Distinct().ToArray();

    public Source[] Load(char? code = null)
    {
        return Read().Sources.Where(s => code == null || s.Code == code).Select(s => s with
        {
            Key = s.KeyEncrypted == "" ? "" : secrets.Open(s.KeyEncrypted),
            Password = s.PasswordEncrypted == "" ? "" : secrets.Open(s.PasswordEncrypted)
        }).ToArray();
    }

    public void Save(Source[] sources, RelaySettings? relay = null)
    {
        relay ??= Read().Relay;
        relay.Validate(sources);
        foreach (var s in sources) s.Validate();
        if (sources.DistinctBy(s => s.Code).Count() != sources.Length)
            throw new ArgumentException("来源代码重复");
        var encrypted = sources.Select(s => s with
        {
            KeyEncrypted = s.Key == "" ? "" : secrets.Seal(s.Key),
            PasswordEncrypted = s.Password == "" ? "" : secrets.Seal(s.Password)
        }).ToArray();
        // 没用过转发就仍写旧格式，换回旧版程序也能读。
        if (relay is { Enabled: false, Stations.Length: 0 }) AtomicJson(path, encrypted);
        else AtomicJson(path, new Config { Sources = encrypted, Relay = relay });
    }

    public static void AtomicJson<T>(string path, T data)
    {
        Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(path))!);
        string tmp = path + "." + Guid.NewGuid().ToString("N") + ".tmp";
        try
        {
            using (var file = File.Create(tmp))
            {
                JsonSerializer.Serialize(file, data, new JsonSerializerOptions { WriteIndented = true });
                file.Flush(true);
            }
            File.Move(tmp, path, true);
        }
        finally { File.Delete(tmp); }
    }
}

public static class PointFile
{
    /// <summary>每路点数上限。发送、补发速度和转发限速都按它留了余量，要再加大得一起核对</summary>
    public const int MaxPoints = 5000;
    const string Prefix = "=+-@'";
    public static void Validate(Tag[] tags)
    {
        if (tags.Length > MaxPoints || tags.DistinctBy(t => t.ItemID).Count() != tags.Length)
            throw new ArgumentException($"每路最多 {MaxPoints} 点，ItemID 不得重复");
        foreach (var t in tags)
            if (string.IsNullOrWhiteSpace(t.ItemID) || t.Kind is not (1 or 2) ||
                (t.ItemID + t.Alias + t.Unit).Any(char.IsControl))
                throw new ArgumentException("位号为空、类型错误或含控制字符");
        // 点表每 30 秒整份重发一遍，文字太多会堵住实时数据。1000 点以内最多 1000 包，不受影响。
        if (V4.Table(tags).Length > 1000)
            throw new ArgumentException("位号、别名、单位的文字太多，请缩短别名或减少点数");
    }

    public static Tag[] Load(string path)
    {
        if (new FileInfo(path).Length > 8 << 20) throw new ArgumentException("CSV 文件超过 8 MB");
        using var parser = new TextFieldParser(path, new UTF8Encoding(false, true));
        parser.SetDelimiters(",");
        var tags = new List<Tag>();
        while (!parser.EndOfData)
        {
            var fields = parser.ReadFields()!;
            if (tags.Count == 0 && fields[0].Equals("ItemID", StringComparison.OrdinalIgnoreCase)) continue;
            if (fields.Length > 3) throw new FormatException("列顺序应为 ItemID、别名、单位");
            string Field(int i)
            {
                var s = fields.ElementAtOrDefault(i)?.Trim() ?? "";
                return s.Length > 1 && s[0] == '\'' && Prefix.Contains(s[1]) ? s[1..] : s;
            }
            tags.Add(new Tag(Field(0), Field(1), Field(2)));
        }
        Validate(tags.ToArray());
        return tags.ToArray();
    }

    public static void Save(string path, Tag[] tags)
    {
        Validate(tags);
        static string Quote(string s)
        {
            if (s.Length > 0 && Prefix.Contains(s[0])) s = "'" + s;
            return "\"" + s.Replace("\"", "\"\"") + "\"";
        }
        File.WriteAllLines(path, tags.Select(t => $"{Quote(t.ItemID)},{Quote(t.Alias)},{Quote(t.Unit)}")
            .Prepend("ItemID,Alias,Unit"), new UTF8Encoding(true));
    }
}

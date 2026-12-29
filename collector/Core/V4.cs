using System.Buffers.Binary;
using System.IO.Hashing;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;

[assembly: System.Runtime.CompilerServices.InternalsVisibleTo("Tests")]

namespace MicaCollector;

public record Tag(string ItemID, string Alias = "", string Unit = "", byte Kind = 1);
public record Reading(object? Value, ushort Quality, long? SourceMs = null)
{
    public static readonly Reading Bad = new(null, 0);
    public bool Good => (Quality & 0xC0) == 0xC0 && Value switch
    {
        bool or byte or sbyte or short or ushort or int or uint or long or ulong or decimal => true,
        float f => float.IsFinite(f),
        double d => double.IsFinite(d),
        _ => false
    };
}

// 只保留包体。每次真正发出前再填发送时间、标志并签名。
public record Packet(byte Type, uint Version, ushort Count, byte[] Body);
public record Heartbeat(string protocol, string state, string error, int points, int good,
    int period_ms, long spool_oldest, string app = "1.1.0");

/// <summary>
/// AES-256-GCM 加密。每次启动随机取 salt，由来源密钥派生这次专用的密钥。
/// 每发一个包（包括重发）计数器加一，同一把密钥下 nonce 绝不重复。
/// </summary>
public sealed class Sealer : IDisposable
{
    public readonly char Source;
    readonly byte[] salt;
    readonly AesGcm aes;
    ulong counter;

    public Sealer(byte[] key, char source) : this(key, source, RandomNumberGenerator.GetBytes(16), 0) { }

    // 固定 salt 只用于和接收端对测试向量，正式程序不能调用。
    internal Sealer(byte[] key, char source, byte[] salt, ulong counter)
    {
        if (key.Length != 32 || salt.Length != 16 || source is < 'A' or > 'Z')
            throw new ArgumentException("来源或密钥长度错误");
        Source = source;
        this.salt = salt;
        this.counter = counter;
        aes = new AesGcm(HKDF.DeriveKey(HashAlgorithmName.SHA256, key, 32, salt,
            Encoding.ASCII.GetBytes("MICA-WINCC-V4" + source)), 16);
    }

    public byte[] Seal(ReadOnlySpan<byte> plain)
    {
        ulong number = Interlocked.Increment(ref counter);
        if (number == 0) throw new CryptographicException("计数器用尽，请重启程序");
        var packet = new byte[32 + plain.Length + 16];
        "MWC4"u8.CopyTo(packet);
        packet[4] = (byte)Source;
        salt.CopyTo(packet, 8);
        BinaryPrimitives.WriteUInt64LittleEndian(packet.AsSpan(24), number);
        Span<byte> nonce = stackalloc byte[12];
        nonce.Clear();
        packet.AsSpan(24, 8).CopyTo(nonce[4..]);
        lock (aes) aes.Encrypt(nonce, plain, packet.AsSpan(32, plain.Length), packet.AsSpan(32 + plain.Length), packet.AsSpan(0, 32));
        return packet;
    }

    public void Dispose() => aes.Dispose();
}

public static class V4
{
    // 外层 32 + 内层包头 40 + 校验 16
    public const int MaxBody = 1200 - 32 - 40 - 16;
    public const int MaxValues = (MaxBody - 8) / 20;

    public static byte[] Encode(Packet packet, char source, ushort flags, ulong session,
        ulong sequence, long sentMs, Sealer seal)
    {
        if (source != seal.Source || sequence == 0 || flags > 3 || packet.Body.Length > MaxBody)
            throw new ArgumentException("来源、密钥或包长度错误");
        using var stream = new MemoryStream(1200);
        using var w = new BinaryWriter(stream);
        w.Write("MWC4"u8);
        w.Write(packet.Type);
        w.Write((byte)source);
        w.Write(flags);
        w.Write(session);
        w.Write(sequence);
        w.Write(sentMs);
        w.Write(packet.Version);
        w.Write(packet.Count);
        w.Write((ushort)0);
        w.Write(packet.Body);
        return seal.Seal(stream.GetBuffer().AsSpan(0, (int)stream.Length));
    }

    static readonly JsonSerializerOptions HeartbeatJson = new()
    {
        Encoder = System.Text.Encodings.Web.JavaScriptEncoder.UnsafeRelaxedJsonEscaping
    };

    public static Packet Pulse(uint version, Heartbeat status) =>
        new(3, version, 0, JsonSerializer.SerializeToUtf8Bytes(status, HeartbeatJson));

    public static IEnumerable<Packet> Data(uint version, long sampleMs, IEnumerable<(ushort Index, Reading Value)> rows)
    {
        foreach (var chunk in rows.Chunk(MaxValues))
        {
            using var stream = new MemoryStream();
            using var w = new BinaryWriter(stream);
            w.Write(sampleMs);
            foreach (var (id, value) in chunk)
            {
                var kind = !value.Good ? 0 : value.Value is bool ? 2 : 1;
                w.Write(id);
                w.Write((byte)kind);
                w.Write((byte)0);
                w.Write(value.Quality);
                w.Write((ushort)0);
                // 用更宽的中间值避免相减溢出，按接收端的有符号 32 位范围截断。
                w.Write(value.SourceMs is long t
                    ? (int)Math.Clamp((decimal)t - sampleMs, int.MinValue, int.MaxValue)
                    : int.MinValue);
                w.Write(kind == 0 ? 0d : Convert.ToDouble(value.Value));
            }
            yield return new Packet(1, version, (ushort)chunk.Length, stream.ToArray());
        }
    }

    public static Packet[] Table(IEnumerable<Tag> tags) =>
        Table(tags.Select((tag, i) => ((ushort)(i + 1), tag)));

    public static Packet[] Table(IEnumerable<(ushort Index, Tag Tag)> tags)
    {
        var crc = new Crc32();
        var parts = new List<Packet>();
        using var stream = new MemoryStream();
        ushort count = 0;
        void Finish()
        {
            parts.Add(new Packet(2, 0, count, stream.ToArray()));
            count = 0;
            stream.SetLength(0);
        }
        foreach (var (index, tag) in tags.OrderBy(t => t.Index))
        {
            using var row = new MemoryStream();
            using var w = new BinaryWriter(row);
            w.Write(index);
            w.Write(tag.Kind);
            foreach (var s in new[] { tag.ItemID, tag.Alias, tag.Unit })
            {
                byte[] bytes = Encoding.UTF8.GetBytes(s);
                w.Write(checked((ushort)bytes.Length));
                w.Write(bytes);
            }
            if (row.Length + 4 > MaxBody) throw new ArgumentException("单个点的文字超过包长度限制");
            if (stream.Length + row.Length > MaxBody) Finish();
            if (count == 0) stream.Write(new byte[4]);
            count++;
            var entry = row.ToArray();
            crc.Append(entry);
            stream.Write(entry);
        }
        if (count != 0) Finish();
        var version = crc.GetCurrentHashAsUInt32();
        for (int i = 0; i < parts.Count; i++)
        {
            parts[i] = parts[i] with { Version = version };
            BinaryPrimitives.WriteUInt16LittleEndian(parts[i].Body, (ushort)(i + 1));
            BinaryPrimitives.WriteUInt16LittleEndian(parts[i].Body.AsSpan(2), (ushort)parts.Count);
        }
        return parts.ToArray();
    }
}

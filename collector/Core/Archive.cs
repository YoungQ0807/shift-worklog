using System.Globalization;
using System.IO.Hashing;

namespace MicaCollector;

// 每小时首帧及版本变化时存整份点表。帧包含同一轮的所有包，长度与 CRC 用于识别断电残帧。
public sealed class Archive(string directory, int days, long capacity) : IDisposable
{
    const int Header = 12;
    const int MaxFrame = 16 * 1024 * 1024;
    FileStream? writer;
    uint? lastVersion;
    long total;
    public long Oldest { get; private set; }

    static string Hour(long ms) => DateTimeOffset.FromUnixTimeMilliseconds(ms)
        .ToString("yyyyMMddHH", CultureInfo.InvariantCulture);
    IEnumerable<FileInfo> Files() => new DirectoryInfo(directory).EnumerateFiles("??????????.mwc")
        .OrderBy(f => f.Name, StringComparer.Ordinal);

    static byte[] Frame(IEnumerable<Packet> packets)
    {
        using var stream = new MemoryStream();
        using var w = new BinaryWriter(stream);
        foreach (var p in packets)
        {
            w.Write(p.Type);
            w.Write(p.Version);
            w.Write(p.Count);
            w.Write((ushort)p.Body.Length);
            w.Write(p.Body);
        }
        return stream.ToArray();
    }

    static IEnumerable<Packet[]> Scan(Stream file, bool repair)
    {
        using var r = new BinaryReader(file, System.Text.Encoding.UTF8, true);
        long end = file.Length;
        long validEnd = 0;
        while (file.Position + Header <= end)
        {
            long start = file.Position;
            if (r.ReadUInt32() != 0x3343574D)
            {
                file.Position = start + 1;
                continue;
            }
            int length = r.ReadInt32();
            uint crc = r.ReadUInt32();
            if (length is <= 0 or > MaxFrame || file.Position + length > end)
            {
                file.Position = start + 1;
                continue;
            }
            byte[] raw = r.ReadBytes(length);
            if (raw.Length != length || Crc32.HashToUInt32(raw) != crc)
            {
                file.Position = start + 1;
                continue;
            }
            validEnd = file.Position;
            using var body = new BinaryReader(new MemoryStream(raw));
            var packets = new List<Packet>();
            while (body.BaseStream.Position < length)
                packets.Add(new Packet(body.ReadByte(), body.ReadUInt32(), body.ReadUInt16(),
                    body.ReadBytes(body.ReadUInt16())));
            yield return packets.ToArray();
        }
        if (repair && validEnd < end) file.SetLength(validEnd);
    }

    static FileStream OpenRead(string path) => new(path, FileMode.Open, FileAccess.Read,
        FileShare.ReadWrite | FileShare.Delete);

    // 点多时一个小时文件有几百 MB，整份读一遍会卡住采样。只跳着读每帧的包头，遇到损坏再整份核对。
    static long OldestIn(string path)
    {
        using var file = OpenRead(path);
        using var r = new BinaryReader(file);
        long end = file.Length, oldest = 0, found = 0;
        while (file.Position + Header <= end)
        {
            long start = file.Position;
            uint magic = r.ReadUInt32();
            int length = r.ReadInt32();
            r.ReadUInt32();
            long next = file.Position + length;
            if (magic != 0x3343574D || length is <= 0 or > MaxFrame || next > end) return Full();
            while (file.Position + 9 <= next)
            {
                byte type = r.ReadByte();
                file.Position += 6;
                int size = r.ReadUInt16();
                if (type != 1) { file.Position += size; continue; }
                if (size < 8 || file.Position + size > next) return Full();
                long sample = r.ReadInt64();
                if (oldest == 0 || sample < oldest) (oldest, found) = (sample, start);
                break;
            }
            file.Position = next;
        }
        if (oldest == 0) return 0;
        // 只核对选中的这一帧，内容坏了就退回整份核对。
        file.Position = found + 4;
        int size0 = r.ReadInt32();
        uint crc = r.ReadUInt32();
        return Crc32.HashToUInt32(r.ReadBytes(size0)) == crc ? oldest : Full();

        // 回拨后同一小时内的追加顺序不一定等于时间顺序。每帧只查第一个数据包。
        long Full()
        {
            file.Position = 0;
            return Scan(file, false).Select(frame => frame.FirstOrDefault(p => p.Type == 1))
                .Where(p => p != null).Select(p => BitConverter.ToInt64(p!.Body)).DefaultIfEmpty().Min();
        }
    }

    void Trim(long sample, long extra)
    {
        var cutoff = Hour(sample - days * 86400000L) + ".mwc";
        var files = Files().ToList();
        total = files.Sum(f => f.Length);
        Oldest = 0;
        foreach (var f in files)
        {
            if (f.FullName != writer!.Name && (string.CompareOrdinal(f.Name, cutoff) < 0 || total + extra > capacity))
            {
                var size = f.Length;
                f.Delete();
                total -= size;
                continue;
            }
            if (Oldest == 0) Oldest = OldestIn(f.FullName);
        }
    }

    public void Append(long sample, Packet[] table, Packet[] data)
    {
        try
        {
            Directory.CreateDirectory(directory);
            var path = Path.GetFullPath(Path.Combine(directory, Hour(sample) + ".mwc"));
            bool opening = writer?.Name != path;
            if (opening)
            {
                Dispose();
                writer = new FileStream(path, FileMode.OpenOrCreate, FileAccess.ReadWrite, FileShare.Read);
                foreach (var _ in Scan(writer, true)) { }
                writer.Position = writer.Length;
            }
            bool includeTable = lastVersion != table[0].Version;
            byte[] frame = Frame(includeTable ? table.Concat(data) : data);
            if (opening || total + frame.Length + Header > capacity)
                Trim(sample, frame.Length + Header);
            if (total + frame.Length + Header > capacity)
                throw new IOException("本小时已达存档容量上限，请增大容量");
            using var w = new BinaryWriter(writer!, System.Text.Encoding.UTF8, true);
            w.Write(0x3343574Du);
            w.Write(frame.Length);
            w.Write(Crc32.HashToUInt32(frame));
            w.Write(frame);
            writer!.Flush(true);
            total += frame.Length + Header;
            lastVersion = table[0].Version;
            if (Oldest == 0 || sample < Oldest) Oldest = sample;
        }
        catch { Dispose(); throw; }
    }

    // 左闭右开，读者只读取打开时已落盘的完整帧。
    public IEnumerable<Packet> Replay(long start, long end)
    {
        if (start >= end) throw new ArgumentException("结束时间必须晚于开始时间");
        if (!Directory.Exists(directory)) yield break;
        foreach (var f in Files().Where(f => string.CompareOrdinal(f.Name, Hour(start)) >= 0 &&
                     string.CompareOrdinal(f.Name[..10], Hour(end - 1)) <= 0))
        {
            using var file = OpenRead(f.FullName);
            Packet[] table = [];
            long? announced = null;
            foreach (var frame in Scan(file, false))
            {
                if (frame[0].Type == 2)
                {
                    table = frame.TakeWhile(p => p.Type == 2).ToArray();
                    announced = null;
                }
                foreach (var p in frame.Where(p => p.Type == 1))
                {
                    long sample = BitConverter.ToInt64(p.Body);
                    if (sample < start || sample >= end || table.Length == 0 || p.Version != table[0].Version) continue;
                    if (announced == null || sample - announced >= 30000)
                    {
                        foreach (var part in table) yield return part;
                        announced = sample;
                    }
                    yield return p;
                }
            }
        }
    }

    public void Dispose()
    {
        lastVersion = null;
        writer?.Dispose();
        writer = null;
    }
}

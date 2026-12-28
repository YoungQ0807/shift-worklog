using System.Security.Cryptography;
using System.Text;
using System.Text.Json;

namespace MicaCollector;

public class ProtocolTests
{
    [Fact]
    public void NativeDaLayout() => DaLayout.Assert();

    [Fact]
    public void MatchesBackendVectorsByteForByte()
    {
        using var json = JsonDocument.Parse(File.ReadAllBytes(Path.Combine(AppContext.BaseDirectory, "wincc_v4_vectors.json")));
        var key = json.RootElement.GetProperty("key_base64").GetBytesFromBase64();
        var vectors = json.RootElement.GetProperty("vectors");
        Assert.True(vectors.GetArrayLength() >= 5);
        foreach (var v in vectors.EnumerateArray())
        {
            JsonElement Get(string field) => v.GetProperty(field);
            var version = Get("version").GetUInt32();
            Packet packet;
            switch (Get("type").GetInt32())
            {
                case 1:
                    var stamp = Get("sample_ms").GetInt64();
                    packet = V4.Data(version, stamp, Get("values").EnumerateArray().Select(row =>
                    {
                        object? value = row[1].GetInt32() switch
                        {
                            1 => row[4].GetDouble(), 2 => row[4].GetDouble() == 1, _ => null
                        };
                        int delta = row[3].GetInt32();
                        return (row[0].GetUInt16(), new Reading(value, row[2].GetUInt16(), delta == int.MinValue ? null : stamp + delta));
                    })).Single();
                    break;
                case 2:
                    packet = Assert.Single(V4.Table(Get("points").EnumerateArray().Reverse().Select(row =>
                        (row[0].GetUInt16(), new Tag(row[2].GetString()!, row[3].GetString()!, row[4].GetString()!, row[1].GetByte())))));
                    Assert.Equal(version, packet.Version);
                    break;
                case 3:
                    packet = V4.Pulse(version, JsonSerializer.Deserialize<Heartbeat>(Get("heartbeat_json").GetString()!)!);
                    break;
                default: throw new InvalidDataException();
            }
            byte[] actual = V4.Encode(packet, Get("source").GetString()![0], Get("flags").GetUInt16(),
                Get("session").GetUInt64(), Get("seq").GetUInt64(), Get("sent_ms").GetInt64(),
                new Sealer(key, Get("source").GetString()![0], Convert.FromHexString(Get("salt").GetString()!), Get("counter").GetUInt64() - 1));
            Assert.Equal(Convert.FromHexString(Get("hex").GetString()!), actual);
        }
    }

    /// <summary>解开成 40 字节内层包头 + 内容，末尾仍带 16 字节校验，方便按原位置检查</summary>
    public static byte[] Open(byte[] raw, byte[] key)
    {
        Assert.InRange(raw.Length, 88, 1200);
        Assert.Equal("MWC4"u8.ToArray(), raw[..4]);
        var plain = new byte[raw.Length - 32];
        using var aes = new AesGcm(HKDF.DeriveKey(HashAlgorithmName.SHA256, key, 32, raw[8..24],
            Encoding.ASCII.GetBytes("MICA-WINCC-V4" + (char)raw[4])), 16);
        aes.Decrypt([0, 0, 0, 0, .. raw[24..32]], raw[32..^16], raw[^16..], plain.AsSpan(0, raw.Length - 48), raw[..32]);
        raw[^16..].CopyTo(plain, raw.Length - 48);
        return plain;
    }

    [Fact]
    public void NonceNeverRepeatsAndTextIsHidden()
    {
        var key = RandomNumberGenerator.GetBytes(32);
        var packet = V4.Table([new Tag("DEMO_VISIBLE")]).Single();
        var seen = new HashSet<string>();
        foreach (var seal in new[] { new Sealer(key, 'A'), new Sealer(key, 'A') })
            for (int i = 0; i < 100; i++)
            {
                var raw = V4.Encode(packet, 'A', 0, 1, 1, 1, seal);
                Assert.True(seen.Add(Convert.ToHexString(raw, 8, 24)));
                Assert.DoesNotContain("DEMO_VISIBLE", Encoding.ASCII.GetString(raw));
                Assert.Equal(packet.Body, Open(raw, key)[40..^16]);
            }
        var changed = V4.Encode(packet, 'A', 0, 1, 1, 1, new Sealer(key, 'A'));
        changed[5] ^= 1;
        Assert.ThrowsAny<CryptographicException>(() => Open(changed, key));
        Assert.Throws<ArgumentException>(() => V4.Encode(packet, 'B', 0, 1, 1, 1, new Sealer(key, 'A')));
    }

    [Fact]
    public void SplitAndNormalize()
    {
        var tags = Enumerable.Range(0, 1000).Select(i => new Tag($"DEMO_{i}", "量", "m³")).ToArray();
        var table = V4.Table(tags);
        Assert.Equal(1000, table.Sum(p => p.Count));
        for (int i = 0; i < table.Length; i++)
        {
            Assert.Equal(i + 1, BitConverter.ToUInt16(table[i].Body));
            Assert.Equal(table.Length, BitConverter.ToUInt16(table[i].Body, 2));
            Assert.Equal(table[0].Version, table[i].Version);
        }
        var values = V4.Data(table[0].Version, 1000, tags.Select((_, i) => ((ushort)i, Reading.Bad))).ToArray();
        Assert.Equal(19, values.Length);
        Assert.Equal(1000, values.Sum(p => p.Count));
        Assert.All(values.Concat(table), p => Assert.InRange(p.Body.Length, 1, 1112));
        foreach (var value in new[] { new Reading(double.NaN, 192), new Reading(double.PositiveInfinity, 192),
                     new Reading("文字", 192), new Reading(true, 64), new Reading(42, 0) })
        {
            var body = V4.Data(0, 42, [(1, value)]).Single().Body;
            Assert.Equal(0, body[10]);
            Assert.Equal(int.MinValue, BitConverter.ToInt32(body, 16));
            Assert.Equal(0d, BitConverter.ToDouble(body, 20));
        }
        var clipped = V4.Data(0, 1, [(1, new Reading(1, 192, long.MaxValue))]).Single();
        Assert.Equal(int.MaxValue, BitConverter.ToInt32(clipped.Body, 16));
        var negative = V4.Data(0, 1, [(1, new Reading(1, 192, long.MinValue))]).Single();
        Assert.Equal(int.MinValue, BitConverter.ToInt32(negative.Body, 16));
    }
}

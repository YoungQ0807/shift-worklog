using System.Runtime.InteropServices;

namespace MicaCollector;

// OPC A&E 1.10 的 ONEVENTSTRUCT。FILETIME 按两个 DWORD 声明，理由同 ItemState。
[StructLayout(LayoutKind.Sequential)]
internal struct NativeEvent
{
    public ushort ChangeMask, NewState;
    public IntPtr Source;
    public uint LowTime, HighTime;
    public IntPtr Message;
    public int Type, Category, Severity;
    public IntPtr Condition, Subcondition;
    public ushort Quality, Reserved;
    public int AckRequired;
    public uint LowActive, HighActive;
    public int Cookie, AttributeCount;
    public IntPtr Attributes, Actor;
}

internal static class AeLayout
{
    public static void Assert()
    {
        bool wide = IntPtr.Size == 8;
        int At(string field) => (int)Marshal.OffsetOf<NativeEvent>(field);
        if (Marshal.SizeOf<NativeEvent>() != (wide ? 104 : 72) || At("LowTime") != (wide ? 16 : 8) || At("Type") != (wide ? 32 : 20) ||
            At("Condition") != (wide ? 48 : 32) || At("AckRequired") != (wide ? 68 : 44) || At("Cookie") != (wide ? 80 : 56) ||
            At("Attributes") != (wide ? 88 : 64))
            throw new PlatformNotSupportedException("OPC A&E 结构布局不符合 Windows 的要求");
    }
}

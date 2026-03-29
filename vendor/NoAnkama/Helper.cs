using System;
using System.Collections.Generic;
using System.ComponentModel;
using System.Linq;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading.Tasks;

namespace NoAnkama
{
    public static class Helper
    {
        public static int CalculateJmp(int source, int dest)
        {
            if (source > dest)
                return dest - source - 5;
            return source - dest - 5;
        }

        public static ushort FormatPort(int port)
        {
            /* 5555 = 0x15B3, but it has to be 0xB315
             * 0x15B3 = 00010101 10110011 and 0xB315 = 10110011 00010101
             * We have to rotate right (or left since it's short and it's only 2 bytes).
             * (00010101 10110011) << 8 = 10110011 00000000
             * (00010101 10110011) >> 8 = 00000000 00010101
             * In this case, "add" and "or" does the same, so we have just the or the 2 nums to rotate bytes.
             */

            return (ushort)((port << 8) | (port >> 8));
        }

        public static bool DetectHook(IntPtr hProcess, IntPtr lpAddress, int trampolineSize, bool replace)
        {
            byte[] bytes = new byte[Math.Max(5, trampolineSize)];
            if (!NativeMethods.ReadProcessMemory(hProcess, lpAddress, bytes, bytes.Length, out IntPtr _))
                throw new Win32Exception(Marshal.GetLastWin32Error());

            bool isHooked = (bytes[0] == 0xFF && bytes[1] == 0x25) || (bytes[0] == 0xE9);
            return isHooked;
        }

    }
}

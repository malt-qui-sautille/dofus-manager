using System;
using System.Collections.Generic;
using System.ComponentModel;
using System.Diagnostics;
using System.Linq;
using System.Net;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading.Tasks;

namespace NoAnkama
{
    public class WinsockHook
    {
        private IntPtr _handle;
        private Process _process;
        private bool _prepared;
        private IntPtr _apiAdd;
        private IntPtr _hookAdd;
        private IntPtr _continueAdd;
        private byte[] _originalBytes;
        private byte[] _trampoline;
        private byte[] _continue;
        private byte[] _patchBytes;
        private const int X64_TRAMPOLINE_SIZE = 14;

        public IList<IPAddress> SourceIPs { get; set; }
        public IPEndPoint RemoteIP { get; set; }
        public bool IsHook { get; private set; }
        public bool AllowReplace { get; set; }
        public bool RedirectAll { get; set; }

        public delegate void WinsockHookEventHandler(object sender, Events.WinsockHookEventArgs e);
        public event WinsockHookEventHandler OnHook;
        public event WinsockHookEventHandler OnUnhook;
        public event WinsockHookEventHandler OnHookDetected;

        public WinsockHook(Process process)
        {
            _handle = process.Handle;
            _process = process;
        }

        public WinsockHook(int pid)
        {
            _process = Process.GetProcessById(pid);
            _handle = _process.Handle;
        }

        public WinsockHook(string processName, int index = 0)
        {
            var procs = Process.GetProcessesByName(processName);
            if (procs == null || procs.Length == 0)
                throw new InvalidOperationException("Processus '" + processName + "' introuvable.");
            if (index >= procs.Length) index = 0;
            _process = procs[index];
            _handle = _process.Handle;
        }

        public void Prepare()
        {
            if (_prepared) throw new NotSupportedException();

            // #region agent log
            DebugLog.Log("B", "WinsockHook.Prepare", "GetProcOffset call", "{\"step\":\"before_getoffset\"}");
            // #endregion
            _apiAdd = GetRemoteAPIAddress("ws2_32.dll", "connect");
            // #region agent log
            DebugLog.Log("A", "WinsockHook.Prepare", "GetRemoteAPIAddress done", "{\"apiAdd\":" + (long)_apiAdd + "}");
            // #endregion
            if (_apiAdd == IntPtr.Zero) HandleError();

            // #region agent log
            DebugLog.Log("E", "WinsockHook.Prepare", "DetectHook call", "{\"step\":\"before_detecthook\"}");
            // #endregion
            bool alreadyHooked = Helper.DetectHook(_handle, _apiAdd, X64_TRAMPOLINE_SIZE, AllowReplace);
            if (alreadyHooked)
            {
                HandleEvent(OnHookDetected);
                if (!AllowReplace)
                    throw new InvalidOperationException("connect() est déjà hooké.");
                // L'ancien hook pointe vers de la mémoire libérée - restaurer les octets originaux
                // puis réinstaller un hook frais
                IntPtr localConnect = NativeMethods.GetAPIAddress("ws2_32.dll", "connect");
                _originalBytes = new byte[X64_TRAMPOLINE_SIZE];
                Marshal.Copy(localConnect, _originalBytes, 0, X64_TRAMPOLINE_SIZE);

                if (!NativeMethods.VirtualProtectEx(_handle, _apiAdd, new UIntPtr(X64_TRAMPOLINE_SIZE),
                    (uint)NativeMethods.MemoryProtection.ExecuteReadWrite, out uint tmpProt))
                    HandleError();
                if (!NativeMethods.WriteProcessMemory(_handle, _apiAdd, _originalBytes, _originalBytes.Length, out IntPtr _w))
                    HandleError();
                NativeMethods.VirtualProtectEx(_handle, _apiAdd, new UIntPtr(X64_TRAMPOLINE_SIZE), tmpProt, out tmpProt);
            }
            else
            {
                _originalBytes = new byte[X64_TRAMPOLINE_SIZE];
                if (!NativeMethods.ReadProcessMemory(_handle, _apiAdd, _originalBytes, X64_TRAMPOLINE_SIZE, out IntPtr _r))
                    HandleError();
            }

            CreateContinue();
            CreateDetour();
            CreateTrampoline();
            _prepared = true;
        }

        public void Hook()
        {
            if (IsHook) throw new NotSupportedException();
            if (!_prepared) Prepare();

            if (!NativeMethods.VirtualProtectEx(_handle, _apiAdd, new UIntPtr((uint)_trampoline.Length),
                (uint)NativeMethods.MemoryProtection.ExecuteReadWrite, out uint oldProtection))
                HandleError();

            if (!NativeMethods.WriteProcessMemory(_handle, _apiAdd, _trampoline, _trampoline.Length, out IntPtr _))
                HandleError();

            NativeMethods.VirtualProtectEx(_handle, _apiAdd, new UIntPtr((uint)_trampoline.Length), oldProtection, out oldProtection);
            IsHook = true;
            HandleEvent(OnHook);
        }

        public void Unhook()
        {
            if (!IsHook) throw new NotSupportedException();

            if (!NativeMethods.VirtualProtectEx(_handle, _apiAdd, new UIntPtr((uint)_originalBytes.Length),
                (uint)NativeMethods.MemoryProtection.ExecuteReadWrite, out uint oldProtection))
                HandleError();

            if (!NativeMethods.WriteProcessMemory(_handle, _apiAdd, _originalBytes, _originalBytes.Length, out IntPtr _))
                HandleError();

            NativeMethods.VirtualProtectEx(_handle, _apiAdd, new UIntPtr((uint)_originalBytes.Length), oldProtection, out oldProtection);
            IsHook = false;
            HandleEvent(OnUnhook);
        }

        private IntPtr GetRemoteAPIAddress(string moduleName, string procName)
        {
            // #region agent log
            DebugLog.Log("B", "GetRemoteAPIAddress", "GetProcOffset start", "{\"module\":\"" + moduleName + "\",\"proc\":\"" + procName + "\"}");
            // #endregion
            long offset = NativeMethods.GetProcOffset(moduleName, procName);
            // #region agent log
            DebugLog.Log("B", "GetRemoteAPIAddress", "GetProcOffset ok", "{\"offset\":" + offset + "}");
            // #endregion
            IntPtr[] modules = new IntPtr[1024];
            uint cb = (uint)(modules.Length * IntPtr.Size);
            // #region agent log
            DebugLog.Log("A", "GetRemoteAPIAddress", "EnumProcessModulesEx call", "{\"handle\":\"" + _handle + "\",\"cb\":" + cb + "}");
            // #endregion
            if (!NativeMethods.EnumProcessModulesEx(_handle, modules, cb, out uint lpcbNeeded, NativeMethods.LIST_MODULES_64BIT))
            {
                // #region agent log
                var err = Marshal.GetLastWin32Error();
                DebugLog.Log("A", "GetRemoteAPIAddress", "EnumProcessModulesEx FAILED", "{\"lastError\":" + err + "}");
                // #endregion
                throw new Win32Exception(err);
            }

            int count = (int)(lpcbNeeded / (uint)IntPtr.Size);
            foreach (var mod in modules.Take(count))
            {
                var sb = new StringBuilder(260);
                if (NativeMethods.GetModuleBaseName(_handle, mod, sb, sb.Capacity) > 0 &&
                    string.Equals(sb.ToString(), moduleName, StringComparison.OrdinalIgnoreCase))
                {
                    return new IntPtr((long)mod + offset);
                }
            }
            // #region agent log
            DebugLog.Log("A", "GetRemoteAPIAddress", "ws2_32 not found in modules", "{\"count\":" + count + "}");
            // #endregion
            return IntPtr.Zero;
        }

        private void CreateContinue()
        {
            _continue = new byte[X64_TRAMPOLINE_SIZE + 14];
            Array.Copy(_originalBytes, 0, _continue, 0, X64_TRAMPOLINE_SIZE);
            _continue[X64_TRAMPOLINE_SIZE] = 0xFF;
            _continue[X64_TRAMPOLINE_SIZE + 1] = 0x25;
            Array.Copy(BitConverter.GetBytes(0), 0, _continue, X64_TRAMPOLINE_SIZE + 2, 4);
            long retAddr = (long)_apiAdd + X64_TRAMPOLINE_SIZE;
            Array.Copy(BitConverter.GetBytes(retAddr), 0, _continue, X64_TRAMPOLINE_SIZE + 6, 8);

            _continueAdd = NativeMethods.VirtualAllocEx(_handle, IntPtr.Zero, (uint)_continue.Length,
                NativeMethods.AllocationType.Commit | NativeMethods.AllocationType.Reserve,
                NativeMethods.MemoryProtection.ExecuteReadWrite);
            if (_continueAdd == IntPtr.Zero) HandleError();

            long addrOfAddr = (long)_continueAdd + X64_TRAMPOLINE_SIZE + 6;
            Array.Copy(BitConverter.GetBytes(addrOfAddr), 0, _continue, X64_TRAMPOLINE_SIZE + 6, 8);
            if (!NativeMethods.WriteProcessMemory(_handle, _continueAdd, _continue, _continue.Length, out IntPtr _))
                HandleError();
        }

        private void CreateDetour()
        {
            ushort portNet = Helper.FormatPort(RemoteIP.Port);
            byte[] ipBytes = RemoteIP.Address.GetAddressBytes();
            uint ipAddr = (uint)(ipBytes[0] | (ipBytes[1] << 8) | (ipBytes[2] << 16) | (ipBytes[3] << 24));

            var tmp = new List<byte>();
            tmp.AddRange(new byte[] { 0x48, 0x83, 0xEC, 0x40 });

            List<int> jeOffsets = new List<int>();
            if (!RedirectAll && SourceIPs != null && SourceIPs.Count > 0)
            {
                foreach (var ip in SourceIPs)
                {
                    byte[] b = ip.GetAddressBytes();
                    uint u = (uint)(b[0] | (b[1] << 8) | (b[2] << 16) | (b[3] << 24));
                    tmp.AddRange(new byte[] { 0x81, 0x7A, 0x04 });
                    tmp.AddRange(BitConverter.GetBytes(u));
                    tmp.AddRange(new byte[] { 0x0F, 0x84 });
                    jeOffsets.Add(tmp.Count);
                    tmp.AddRange(new byte[4]);
                }
                tmp.AddRange(new byte[] { 0xFF, 0x25, 0x00, 0x00, 0x00, 0x00 });
                tmp.AddRange(new byte[8]);
            }

            int redirectPos = tmp.Count;
            tmp.AddRange(new byte[] { 0x66, 0xC7, 0x44, 0x24, 0x20, 0x02, 0x00 });
            tmp.AddRange(new byte[] { 0x66, 0xC7, 0x44, 0x24, 0x22 });
            tmp.AddRange(BitConverter.GetBytes(portNet));
            tmp.AddRange(new byte[] { 0xC7, 0x44, 0x24, 0x24 });
            tmp.AddRange(BitConverter.GetBytes(ipAddr));
            tmp.AddRange(new byte[] { 0x48, 0x8D, 0x54, 0x24, 0x20 });
            tmp.AddRange(new byte[] { 0x41, 0xB8, 0x10, 0x00, 0x00, 0x00 });
            tmp.AddRange(new byte[] { 0xFF, 0x25, 0x00, 0x00, 0x00, 0x00 });
            tmp.AddRange(new byte[8]);

            _patchBytes = tmp.ToArray();
            int jmpContinueIdx = _patchBytes.Length - 8;
            Array.Copy(BitConverter.GetBytes((long)_continueAdd), 0, _patchBytes, jmpContinueIdx, 8);

            if (jeOffsets.Count > 0)
            {
                int noMatchJmpIdx = redirectPos - 14;
                Array.Copy(BitConverter.GetBytes((long)_continueAdd), 0, _patchBytes, noMatchJmpIdx, 8);
                for (int i = 0; i < jeOffsets.Count; i++)
                {
                    int rel = redirectPos - (jeOffsets[i] + 6);
                    Array.Copy(BitConverter.GetBytes(rel), 0, _patchBytes, jeOffsets[i], 4);
                }
            }
            _hookAdd = NativeMethods.VirtualAllocEx(_handle, IntPtr.Zero, (uint)_patchBytes.Length,
                NativeMethods.AllocationType.Commit | NativeMethods.AllocationType.Reserve,
                NativeMethods.MemoryProtection.ExecuteReadWrite);
            if (_hookAdd == IntPtr.Zero) HandleError();

            int addrIdx = _patchBytes.Length - 8;
            long continueTarget = (long)_continueAdd;
            Array.Copy(BitConverter.GetBytes(continueTarget), 0, _patchBytes, addrIdx, 8);
            if (!NativeMethods.WriteProcessMemory(_handle, _hookAdd, _patchBytes, _patchBytes.Length, out IntPtr _))
                HandleError();
        }

        private void CreateTrampoline()
        {
            _trampoline = new byte[X64_TRAMPOLINE_SIZE];
            _trampoline[0] = 0xFF;
            _trampoline[1] = 0x25;
            Array.Copy(BitConverter.GetBytes(0), 0, _trampoline, 2, 4);
            long target = (long)_hookAdd;
            Array.Copy(BitConverter.GetBytes(target), 0, _trampoline, 6, 8);
        }

        private void HandleError()
        {
            int err = Marshal.GetLastWin32Error();
            // #region agent log
            DebugLog.Log("D", "HandleError", "Win32Exception", "{\"lastError\":" + err + "}");
            // #endregion
            if (_hookAdd != IntPtr.Zero)
            {
                NativeMethods.VirtualFreeEx(_handle, _hookAdd, 0, NativeMethods.AllocationType.Release);
                _hookAdd = IntPtr.Zero;
            }
            if (_continueAdd != IntPtr.Zero)
            {
                NativeMethods.VirtualFreeEx(_handle, _continueAdd, 0, NativeMethods.AllocationType.Release);
                _continueAdd = IntPtr.Zero;
            }
            throw new Win32Exception(err);
        }

        private void HandleEvent(WinsockHookEventHandler h)
        {
            h?.Invoke(this, new Events.WinsockHookEventArgs(_process, _apiAdd, _hookAdd, _continueAdd));
        }
    }
}

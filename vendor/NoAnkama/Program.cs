using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Linq;
using System.Net;
using System.Net.Sockets;
using System.Threading;

namespace NoAnkama
{
    class Program
    {
        static void Main(string[] args)
        {
            string processName = "Dofus Retro";
            int port = 5555;
            bool redirectAll = false;
            var sourceIPs = new List<IPAddress>();

            for (int i = 0; i < args.Length; i++)
            {
                if (args[i] == "--process" && i + 1 < args.Length)
                    processName = args[++i];
                else if (args[i] == "--port" && i + 1 < args.Length)
                    int.TryParse(args[++i], out port);
                else if (args[i] == "--all")
                    redirectAll = true;
                else if (args[i] == "--resolve" && i + 1 < args.Length)
                {
                    foreach (var ip in Dns.GetHostAddresses(args[++i]))
                        if (ip.AddressFamily == AddressFamily.InterNetwork)
                            sourceIPs.Add(ip);
                }
            }

            if (sourceIPs.Count == 0 && !redirectAll)
            {
                foreach (var host in new[] { "dofusretro-co-production.ankama-games.com", "haapi.ankama.com" })
                {
                    try
                    {
                        foreach (var ip in Dns.GetHostAddresses(host))
                            if (ip.AddressFamily == AddressFamily.InterNetwork)
                                sourceIPs.Add(ip);
                    }
                    catch { }
                }
                if (sourceIPs.Count == 0)
                    sourceIPs.AddRange(new[] { IPAddress.Parse("213.248.126.40"), IPAddress.Parse("213.248.126.41") });
            }

            ConsoleColor consoleColor = Console.ForegroundColor;
            var hooks = new List<WinsockHook>();

            try
            {
                var procs = Process.GetProcessesByName(processName.Replace(".exe", ""));
                if (procs == null || procs.Length == 0)
                {
                    Console.ForegroundColor = ConsoleColor.Red;
                    Console.WriteLine("Processus '{0}' introuvable. Lance Dofus Retro d'abord.", processName);
                    Console.ForegroundColor = consoleColor;
                    Environment.Exit(1);
                }

                Console.WriteLine("[NoAnkama] {0} processus trouvé(s), hook de tous (Electron multi-process).", procs.Length);
                for (int i = 0; i < procs.Length; i++)
                {
                    try
                    {
                        var hook = new WinsockHook(processName.Replace(".exe", ""), i);
                        hook.RemoteIP = new IPEndPoint(IPAddress.Parse("127.0.0.1"), port);
                        hook.AllowReplace = true;
                        hook.RedirectAll = redirectAll;
                        if (!redirectAll && sourceIPs.Count > 0)
                            hook.SourceIPs = sourceIPs;

                        hook.OnHook += (sender, e) =>
                        {
                            Console.ForegroundColor = ConsoleColor.Green;
                            Console.WriteLine("[NoAnkama] Hook actif sur {0} (PID={1}) -> 127.0.0.1:{2}", e.Process.ProcessName, e.Process.Id, port);
                            Console.ForegroundColor = consoleColor;
                        };
                        hook.OnUnhook += (sender, e) =>
                        {
                            Console.ForegroundColor = ConsoleColor.Red;
                            Console.WriteLine("[NoAnkama] Unhook PID={0}", e.Process.Id);
                            Console.ForegroundColor = consoleColor;
                        };
                        hook.OnHookDetected += (sender, e) =>
                        {
                            Console.ForegroundColor = ConsoleColor.Cyan;
                            Console.WriteLine("[NoAnkama] Hook déjà actif PID={0}, remplacement...", e.Process.Id);
                            Console.ForegroundColor = consoleColor;
                        };

                        hook.Hook();
                        hooks.Add(hook);
                    }
                    catch (Exception ex)
                    {
                        Console.ForegroundColor = ConsoleColor.Yellow;
                        Console.WriteLine("[NoAnkama] Impossible de hooker PID={0}: {1}", procs[i].Id, ex.Message);
                        Console.ForegroundColor = consoleColor;
                    }
                }
                if (hooks.Count == 0)
                {
                    Console.ForegroundColor = ConsoleColor.Red;
                    Console.WriteLine("Aucun hook installé.");
                    Console.ForegroundColor = consoleColor;
                    Environment.Exit(1);
                }
                Console.WriteLine("Appuie sur Entrée pour arrêter...");
                Console.ReadLine();
                foreach (var h in hooks)
                    h.Unhook();
            }
            catch (Exception ex)
            {
                Console.ForegroundColor = ConsoleColor.Red;
                Console.WriteLine("Erreur: {0}", ex.Message);
                Console.WriteLine("Note: NoAnkama nécessite les droits PROCESS_VM_READ. Lancer en administrateur si nécessaire.");
                Console.ForegroundColor = consoleColor;
                Environment.Exit(1);
            }
        }
    }
}

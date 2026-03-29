using System;
using System.IO;

namespace NoAnkama
{
    // #region agent log
    internal static class DebugLog
    {
        public static void Log(string hypothesisId, string location, string message, string dataJson = "{}")
        {
            var path = Environment.GetEnvironmentVariable("DEBUG_LOG_PATH");
            if (string.IsNullOrEmpty(path)) return;
            try
            {
                var timestamp = (long)(DateTime.UtcNow - new DateTime(1970, 1, 1)).TotalMilliseconds;
                var esc = (Func<string, string>)(s => (s ?? "").Replace("\\", "\\\\").Replace("\"", "\\\"").Replace("\r", "").Replace("\n", " "));
                var line = "{\"sessionId\":\"2b5ce7\",\"hypothesisId\":\"" + esc(hypothesisId) + "\",\"location\":\"" + esc(location) + "\",\"message\":\"" + esc(message) + "\",\"data\":" + (string.IsNullOrEmpty(dataJson) ? "{}" : dataJson) + ",\"timestamp\":" + timestamp + "}\n";
                File.AppendAllText(path, line);
            }
            catch { }
        }
    }
    // #endregion
}

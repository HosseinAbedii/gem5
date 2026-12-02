using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Net;
using System.Reflection;
using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using System.Threading.Tasks;
using System.Web.Script.Serialization;

namespace Gem5Classroom {
    internal sealed class Notice {
        public string step { get; set; }
        public string title { get; set; }
        public string detail { get; set; }
        public int number { get; set; }
        public string instance { get; set; }
        public Notice() {}
        public Notice(string s, string t, string d) { step = s; title = t; detail = d; }
    }
    internal sealed class NextAction : Exception {
        public readonly string Action;
        public NextAction(string action, string message) : base(message) { Action = action; }
    }
    internal sealed class WindowsHost {
        public readonly bool ConnectionOnly = typeof(WindowsHost).Assembly.GetManifestResourceInfo("connect.only") != null;
        public readonly string Home;
        public readonly string Log;
        private readonly string wsl;
        private readonly Action<Notice> notify;
        private readonly object logLock = new object();
        private readonly bool interactive;
        private string userExe;
        private const string Ubuntu = "Ubuntu-24.04";

        public WindowsHost(Action<Notice> onNotice, bool ui) {
            interactive = ui;
            notify = onNotice;
            Home = Environment.GetEnvironmentVariable("GEM5_LAB_WINDOWS_HOME") ??
                Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Gem5-Classroom");
            Directory.CreateDirectory(Home);
            Log = Path.Combine(Home, "setup.log");
            string system = Environment.Is64BitOperatingSystem && !Environment.Is64BitProcess ? "Sysnative" : "System32";
            wsl = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Windows), system, "wsl.exe");
        }
        public void Record(string line) {
            lock (logLock) {
                for (int attempt = 0; attempt < 8; attempt++) {
                    try { File.AppendAllText(Log, DateTime.Now.ToString("s") + " " + line + Environment.NewLine, Encoding.UTF8); return; }
                    catch (IOException) { Thread.Sleep(20); }
                }
            }
        }
        private void Emit(string step, string title, string detail) {
            Record(title + " " + detail);
            notify(new Notice(step, title, detail));
        }
        // Quote an argv element according to the Windows process command-line rules.
        internal static string Quote(string input) {
            if (input.Length > 0 && !input.Any(c => char.IsWhiteSpace(c) || c == '"')) return input;
            StringBuilder output = new StringBuilder("\"");
            int slashes = 0;
            foreach (char c in input) {
                if (c == '\\') { slashes++; continue; }
                if (c == '"') { output.Append('\\', 2 * slashes + 1); output.Append('"'); }
                else { output.Append('\\', slashes); output.Append(c); }
                slashes = 0;
            }
            output.Append('\\', 2 * slashes); output.Append('"');
            return output.ToString();
        }
        private static string Args(IEnumerable<string> argv) { return string.Join(" ", argv.Select(Quote)); }
        private ProcessStartInfo Wsl(params string[] args) {
            return new ProcessStartInfo(wsl, Args(args)) { UseShellExecute = false, CreateNoWindow = true,
                RedirectStandardOutput = true, RedirectStandardError = true, WorkingDirectory = Home };
        }
        private static string Decode(byte[] bytes) {
            Encoding enc = bytes.Length > 1 && ((bytes[0] == 255 && bytes[1] == 254) || bytes[1] == 0)
                ? Encoding.Unicode : Encoding.UTF8;
            return enc.GetString(bytes).Trim('\uFEFF', '\0', '\r', '\n');
        }
        private string Capture(params string[] args) {
            if (!File.Exists(wsl)) return "";
            using (Process p = Process.Start(Wsl(args)))
            using (MemoryStream bytes = new MemoryStream()) {
                Task stdout = p.StandardOutput.BaseStream.CopyToAsync(bytes);
                Task<string> err = p.StandardError.ReadToEndAsync();
                if (!p.WaitForExit(25000)) { p.Kill(); p.WaitForExit(); throw new IOException(Language.T("پاسخ WSL نرسید. راه‌اندازی Ubuntu را بررسی کنید.")); }
                Task.WaitAll(stdout, err);
                if (p.ExitCode != 0) { Record(Decode(bytes.ToArray()) + " " + err.Result.Replace("\0", "")); return ""; }
                return Decode(bytes.ToArray());
            }
        }
        public string[] Distros() {
            return Capture("--list", "--quiet").Split(new[] {'\r', '\n'}, StringSplitOptions.RemoveEmptyEntries)
                .Select(s => s.Trim()).Where(s => s.Length > 0 && !s.StartsWith("docker-desktop", StringComparison.OrdinalIgnoreCase)
                && !s.StartsWith("rancher-desktop", StringComparison.OrdinalIgnoreCase) && !s.StartsWith("podman-machine", StringComparison.OrdinalIgnoreCase)).ToArray();
        }
        public string Previous() {
            string file = Path.Combine(Home, "distribution.txt");
            return File.Exists(file) ? File.ReadAllText(file).Trim() : "";
        }
        public string Preferred(string[] names) {
            string preferred = Environment.GetEnvironmentVariable("GEM5_WSL_DISTRO");
            return new[] { preferred, Previous(), Ubuntu, "Ubuntu" }.FirstOrDefault(n => names.Contains(n)) ??
                names.FirstOrDefault(n => n.StartsWith("Ubuntu", StringComparison.OrdinalIgnoreCase)) ?? names.FirstOrDefault();
        }
        private bool Wsl1(string distro) {
            string listing = Capture("--list", "--verbose");
            return Regex.IsMatch(listing, @"(?m)^\s*\*?\s*" + Regex.Escape(distro) + @"\s+[^\r\n]+?\s+1\s*$");
        }
        private static string Hash(string path) {
            using (SHA256 h = SHA256.Create()) using (Stream f = File.OpenRead(path))
                return BitConverter.ToString(h.ComputeHash(f)).Replace("-", "").ToLowerInvariant();
        }
        private static void SaveStream(Stream input, string target, string hash) {
            if (File.Exists(target) && Hash(target) == hash) return;
            string temp = target + "." + Guid.NewGuid().ToString("N") + ".tmp";
            try {
                using (FileStream f = File.Create(temp)) input.CopyTo(f);
                if (Hash(temp) != hash) throw new InvalidDataException(Language.T("اثر انگشت فایل نصب با بسته مطابقت ندارد."));
                try { if (File.Exists(target)) File.Replace(temp, target, null); else File.Move(temp, target); }
                catch (IOException) { if (!File.Exists(target) || Hash(target) != hash) throw; }
            } finally { if (File.Exists(temp)) File.Delete(temp); }
        }
        private string ExtractKit() {
            Assembly assembly = typeof(WindowsHost).Assembly;
            string exe = assembly.Location;
            string exeHash = Hash(exe);
            string release = Path.Combine(Home, "versions", exeHash.Substring(0, 20));
            Directory.CreateDirectory(release);
            userExe = Path.Combine(release, ConnectionOnly ? "Gem5-Lab-Connect.exe" : "Gem5-Lab-Setup.exe");
            if (interactive && !Path.GetFullPath(exe).Equals(Path.GetFullPath(userExe), StringComparison.OrdinalIgnoreCase))
                using (Stream f = File.OpenRead(exe)) SaveStream(f, userExe, exeHash);
            string sha;
            using (StreamReader f = new StreamReader(assembly.GetManifestResourceStream("kit.sha256"))) sha = f.ReadToEnd().Trim();
            using (Stream f = assembly.GetManifestResourceStream("kit.run"))
                SaveStream(f, Path.Combine(release, "Gem5-Lab-Linux.run"), sha);
            return release;
        }
        private void Shortcut() {
            if (!interactive || Environment.GetEnvironmentVariable("GEM5_LAB_WINDOWS_HOME") != null) return;
            try {
                Type type = Type.GetTypeFromProgID("WScript.Shell");
                dynamic shell = Activator.CreateInstance(type);
                string programs = Environment.GetFolderPath(Environment.SpecialFolder.Programs);
                dynamic link = shell.CreateShortcut(Path.Combine(programs, "gem5 Classroom.lnk"));
                link.TargetPath = userExe;
                link.WorkingDirectory = Path.GetDirectoryName(userExe);
                link.Description = Language.T("آزمایشگاه معماری کامپیوتر gem5");
                link.Save();
            } catch (Exception ex) { Record("Start menu: " + ex.Message); }
        }
        private int StreamWsl(string[] args, Action<string> line) {
            ProcessStartInfo start = Wsl(args);
            start.StandardOutputEncoding = Encoding.UTF8; start.StandardErrorEncoding = Encoding.UTF8;
            using (Process process = new Process { StartInfo = start }) {
                process.OutputDataReceived += (s, e) => { if (e.Data != null) { Record(e.Data); line(e.Data); } };
                process.ErrorDataReceived += (s, e) => { if (e.Data != null) Record(e.Data); };
                process.Start(); process.BeginOutputReadLine(); process.BeginErrorReadLine();
                process.WaitForExit(); return process.ExitCode;
            }
        }
        private void Dependencies(string distro, int code) {
            string[] packages = code == 41 ? new[] { "python3" } : code == 43 ?
                new[] { "libpython3.12t64", "libstdc++6", "zlib1g" } :
                new[] { "build-essential", "scons", "m4", "python3-dev", "zlib1g-dev" };
            string[] root = { "-d", distro, "-u", "root", "--exec", "env", "DEBIAN_FRONTEND=noninteractive", "apt-get", "-o", "DPkg::Lock::Timeout=120" };
            Action<string> progress = s => { if (s.Length > 0) notify(new Notice("install", Language.T("نصب پیش‌نیازهای Ubuntu"), s)); };
            if (StreamWsl(root.Concat(new[] { "update" }).ToArray(), progress) != 0 ||
                StreamWsl(root.Concat(new[] { "install", "-y" }).Concat(packages).ToArray(), progress) != 0)
                throw new IOException(Language.T("نصب پیش‌نیازهای Ubuntu انجام نشد. اتصال اینترنت و گزارش نصب را بررسی کنید."));
        }
        private static bool Reaches(string url, string instance) {
            if (!Regex.IsMatch(url ?? "", @"^http://(127\.0\.0\.1|localhost):[1-9][0-9]{0,4}/$") || string.IsNullOrEmpty(instance)) return false;
            try {
                HttpWebRequest req = (HttpWebRequest)WebRequest.Create(url + "api/health");
                req.Proxy = null; req.AllowAutoRedirect = false; req.Timeout = 1400; req.ReadWriteTimeout = 1400;
                using (WebResponse reply = req.GetResponse()) using (StreamReader r = new StreamReader(reply.GetResponseStream())) {
                    var data = new JavaScriptSerializer().Deserialize<Dictionary<string, object>>(r.ReadToEnd());
                    return (string)data["app"] == "gem5-classroom" && (string)data["instance"] == instance;
                }
            } catch (Exception) { return false; }
        }
        public string Run(string distro, bool retest, string enginePath = null) {
            Emit("prepare", Language.T("آماده‌سازی بستهٔ دانشجویی"), Language.T("فایل‌های نصب برای حساب کاربری شما آماده می‌شوند."));
            string release = ExtractKit();
            if (ConnectionOnly && string.IsNullOrEmpty(distro)) throw new NextAction("restart",
                Language.T("برای اتصال، توزیع WSL2 حاوی gem5 را آماده کنید یا فایل نصب کامل Gem5-Lab-Setup.exe را باز کنید."));
            if (!ConnectionOnly) Shortcut();
            if (string.IsNullOrEmpty(distro)) throw new NextAction("wsl", Language.T("برای اجرای gem5 در ویندوز، ویزارد Ubuntu 24.04 و WSL را نصب می‌کند."));
            if (Wsl1(distro)) throw new NextAction("convert", Language.T("توزیع انتخاب‌شده از WSL 1 استفاده می‌کند. تبدیل به WSL 2 ممکن است چند دقیقه طول بکشد."));
            string uid = Capture("-d", distro, "--exec", "id", "-u").Trim();
            string pendingUser = Path.Combine(Home, "new-distribution.txt");
            bool newRoot = uid == "0" && File.Exists(pendingUser) && File.ReadAllText(pendingUser).Trim() == distro;
            if (!Regex.IsMatch(uid, @"^[0-9]+$") || newRoot) throw new NextAction("account",
                Language.T("Ubuntu را باز کنید و ساخت حساب کاربری را کامل کنید. سپس به این پنجره برگردید و «ادامه» را بزنید."));
            if (uid != "0" && File.Exists(pendingUser) && File.ReadAllText(pendingUser).Trim() == distro)
                File.Delete(pendingUser);
            string launcherFolder = Path.GetDirectoryName(typeof(WindowsHost).Assembly.Location);
            string origin = Capture("-d", distro, "--exec", "wslpath", "-u", launcherFolder);
            var handled = new HashSet<int>();
            bool differentPort = false;
            while (true) {
                Notice ready = null, failure = null;
                var args = new List<string> { "-d", distro, "--cd", release, "--exec", "/usr/bin/env" };
                if (origin.StartsWith("/", StringComparison.Ordinal)) args.Add("GEM5_LAB_START_DIR=" + origin);
                args.AddRange(new[] { "/bin/sh", "./Gem5-Lab-Linux.run", "--windows-host", "--no-browser", "--events", "--lang", Language.Code });
                if (!string.IsNullOrWhiteSpace(enginePath)) { args.Add("--gem5"); args.Add(enginePath); }
                if (retest) args.Add("--retest");
                if (differentPort) args.Add("--new-port");
                int code = StreamWsl(args.ToArray(), line => {
                    if (!line.StartsWith("@gem5 ")) return;
                    Notice n = new JavaScriptSerializer().Deserialize<Notice>(line.Substring(6));
                    if (n.step == "ready") ready = n;
                    else { if (n.step == "error") failure = n; notify(n); }
                });
                if (code == 44) throw new NextAction("engine", Language.T("مسیر فایل اجرایی gem5 یا پوشهٔ ساخت آن را در توزیع انتخاب‌شده وارد کنید. اگر شبیه‌ساز نصب نیست، فایل نصب کامل را باز کنید."));
                if (code == 41 || code == 42 || code == 43) {
                    if (ConnectionOnly) throw new IOException(Language.T("پیش‌نیازهای محیط لینوکس آماده نیست. از نصب‌کنندهٔ کامل استفاده کنید."));
                    if (!handled.Add(code)) throw new IOException(Language.T("پیش‌نیاز با این توزیع سازگار نیست. Ubuntu 24.04 را انتخاب کنید."));
                    Dependencies(distro, code); continue;
                }
                if (code != 0 || ready == null) throw new IOException(failure != null ? failure.detail :
                    Language.T("راه‌انداز Ubuntu کامل نشد. گزارش نصب را باز کنید. کد ") + code);
                string[] urls = { ready.detail, ready.detail.Replace("127.0.0.1", "localhost") };
                for (int attempt = 0; attempt < 6; attempt++) {
                    foreach (string url in urls) if (Reaches(url, ready.instance)) {
                        byte[] name = Encoding.UTF8.GetBytes(distro);
                        using (Stream data = new MemoryStream(name)) using (SHA256 h = SHA256.Create())
                            SaveStream(data, Path.Combine(Home, "distribution.txt"),
                                BitConverter.ToString(h.ComputeHash(name)).Replace("-", "").ToLowerInvariant());
                        if (ConnectionOnly) Shortcut();
                        string localized = url + "?lang=" + Language.Code;
                        Emit("ready", Language.T("آزمایشگاه آماده است"), localized); return localized;
                    }
                    Thread.Sleep(350);
                }
                if (differentPort) throw new IOException(Language.T("اتصال مرورگر ویندوز به WSL برقرار نشد. تنظیم localhostForwarding در WSL و گزارش نصب را بررسی کنید."));
                differentPort = true; retest = false;
                Emit("launch", Language.T("بررسی یک درگاه دیگر برای مرورگر"), Language.T("رابط ویندوز هنوز به آزمایشگاه متصل نشده است."));
            }
        }
        private int SystemCommand(string file, string[] args, bool admin) {
            ProcessStartInfo start = new ProcessStartInfo(file, Args(args)) { UseShellExecute = true,
                WorkingDirectory = Environment.GetFolderPath(Environment.SpecialFolder.Windows),
                WindowStyle = admin ? ProcessWindowStyle.Hidden : ProcessWindowStyle.Normal };
            if (admin) start.Verb = "runas";
            using (Process p = Process.Start(start)) { if (!admin) return 0; p.WaitForExit(); return p.ExitCode; }
        }
        public void PrepareWindows(string action, string distro) {
            if (action == "account") { SystemCommand(wsl, new[] { "-d", distro }, false); return; }
            if (!File.Exists(wsl)) {
                string dism = Path.Combine(Path.GetDirectoryName(wsl), "dism.exe");
                foreach (string name in new[] { "Microsoft-Windows-Subsystem-Linux", "VirtualMachinePlatform" }) {
                    int result = SystemCommand(dism, new[] { "/online", "/enable-feature", "/featurename:" + name, "/all", "/norestart" }, true);
                    if (result != 0 && result != 3010) throw new IOException(Language.T("فعال‌سازی مؤلفهٔ ویندوز موفق نشد. کد ") + result);
                }
                throw new NextAction("restart", Language.T("مؤلفه‌های ویندوز فعال شدند. پس از راه‌اندازی مجدد ویندوز، همین نصب‌کننده را باز کنید."));
            }
            // Windows features are machine-wide. WSL distributions belong to the signed-in user.
            string restart = Language.T("پس از راه‌اندازی مجدد ویندوز، همین نصب‌کننده را باز کنید تا نصب ادامه پیدا کند.");
            if (action == "wsl" && string.IsNullOrWhiteSpace(Capture("--status"))) {
                int features = SystemCommand(wsl, new[] { "--install", "--no-distribution" }, true);
                if (features == 3010 || features == 1641 || (features == 0 && string.IsNullOrWhiteSpace(Capture("--status"))))
                    throw new NextAction("restart", restart);
                if (features != 0) throw new IOException(Language.T("ویندوز نتوانست مؤلفهٔ WSL را فعال کند. کد ") + features);
            }
            string[] args = action == "convert" ? new[] { "--set-version", distro, "2" } :
                                                  new[] { "--install", "-d", Ubuntu, "--no-launch" };
            if (action == "wsl") File.WriteAllText(Path.Combine(Home, "new-distribution.txt"), Ubuntu);
            int code = StreamWsl(args, line => {
                string text = line.Replace("\0", "").Trim();
                if (text.Length > 0) notify(new Notice("prepare", Language.T("آماده‌سازی Ubuntu برای این حساب"), text));
            });
            if (code == 3010 || code == 1641) throw new NextAction("restart", restart);
            if (code != 0) throw new IOException(Language.T("Windows نتوانست WSL یا Ubuntu را آماده کند. کد ") + code);
            if (action == "wsl" && !Distros().Contains(Ubuntu))
                throw new NextAction("restart", Language.T("Ubuntu 24.04 را از منوی Start باز کنید و ساخت حساب را کامل کنید. سپس ویزارد را دوباره اجرا کنید."));
        }
    }
}


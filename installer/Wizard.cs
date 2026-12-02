using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Threading.Tasks;
using System.Windows.Forms;

namespace Gem5Classroom {
    internal sealed class Wizard : Form {
        private readonly Color ink = Color.FromArgb(25, 45, 54), teal = Color.FromArgb(0, 100, 91);
        private readonly Label heading = new Label(), message = new Label(), detail = new Label();
        private readonly Label[] stages = new Label[4];
        private readonly ProgressBar progress = new ProgressBar();
        private readonly ComboBox distro = new ComboBox();
        private readonly Button primary = new Button(), retest = new Button(), copy = new Button(), log = new Button();
        private readonly LinkLabel link = new LinkLabel();
        private readonly WindowsHost host;
        private readonly bool openBrowser;
        private bool busy, initialized, forceTests;
        internal bool SwitchLanguage { get; private set; }
        private string pending = "", url = "", enginePath = "";

        private static Label TextLabel(string value, Font font, Color color) {
            return new Label { Text = value, Font = font, ForeColor = color, AutoSize = false, Dock = DockStyle.Fill,
                TextAlign = ContentAlignment.MiddleLeft, RightToLeft = Language.English ? RightToLeft.No : RightToLeft.Yes, UseMnemonic = false };
        }
        private void BodyLabel(Label label, float size, bool bold) {
            label.Font = new Font("Segoe UI", size, bold ? FontStyle.Bold : FontStyle.Regular);
            label.ForeColor = ink; label.Dock = DockStyle.Fill; label.TextAlign = ContentAlignment.MiddleLeft;
            label.RightToLeft = Language.English ? RightToLeft.No : RightToLeft.Yes; label.UseMnemonic = false;
        }
        private void ButtonStyle(Button button, string name, bool fill) {
            button.Text = name; button.AutoSize = true; button.MinimumSize = new Size(92, 40);
            button.Padding = new Padding(12, 0, 12, 0); button.FlatStyle = FlatStyle.Flat;
            button.FlatAppearance.BorderColor = teal; button.BackColor = fill ? teal : Color.White;
            button.ForeColor = fill ? Color.White : teal; button.Font = new Font("Segoe UI", 10, FontStyle.Bold);
            button.Cursor = Cursors.Hand; button.Margin = new Padding(6, 4, 0, 4);
        }
        public Wizard(bool autoOpen, bool force) {
            openBrowser = autoOpen; forceTests = force;
            Text = Language.T("راه‌انداز آزمایشگاه gem5"); StartPosition = FormStartPosition.CenterScreen;
            Font = new Font("Segoe UI", 10); AutoScaleMode = AutoScaleMode.Dpi; BackColor = Color.White;
            ClientSize = new Size(820, 500); MinimumSize = new Size(760, 500);
            var layout = new TableLayoutPanel { Dock = DockStyle.Fill, ColumnCount = 2, RowCount = 1 };
            layout.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 71)); layout.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 29));
            Controls.Add(layout);
            var side = new TableLayoutPanel { Dock = DockStyle.Fill, BackColor = Color.FromArgb(20, 52, 60), Padding = new Padding(16, 25, 16, 22), RowCount = 7 };
            layout.Controls.Add(side, 1, 0);
            foreach (int n in new[] { 70, 38, 48, 48, 48, 48 }) side.RowStyles.Add(new RowStyle(SizeType.Absolute, n));
            side.RowStyles.Add(new RowStyle(SizeType.Percent, 100));
            side.Controls.Add(TextLabel("gem5", new Font("Segoe UI", 30, FontStyle.Bold), Color.White), 0, 0);
            side.Controls.Add(TextLabel(Language.T("آزمایشگاه معماری کامپیوتر"), Font, Color.FromArgb(184, 218, 210)), 0, 1);
            string[] names = { Language.T("۱   آماده‌سازی محیط"), Language.T("۲   پیدا کردن یا نصب gem5"), Language.T("۳   آزمایش صحت اجرا"), Language.T("۴   ورود به آزمایشگاه") };
            for (int i = 0; i < names.Length; i++) {
                stages[i] = TextLabel(names[i], new Font("Segoe UI", 11), Color.FromArgb(189, 210, 210));
                side.Controls.Add(stages[i], 0, i + 2);
            }
            var languageButton = new Button();
            ButtonStyle(languageButton, Language.English ? "فا" : "en", false);
            languageButton.AccessibleName = Language.English ? "Switch to Persian" : "تغییر زبان به انگلیسی";
            languageButton.Anchor = AnchorStyles.Bottom | AnchorStyles.Left;
            languageButton.Click += (sender, e) => {
                if (busy) return;
                SwitchLanguage = true; Language.English = !Language.English; Close();
            };
            side.Controls.Add(languageButton, 0, 6);
            var body = new TableLayoutPanel { Dock = DockStyle.Fill, Padding = new Padding(24, 20, 24, 16), ColumnCount = 1, RowCount = 9 };
            layout.Controls.Add(body, 0, 0);
            foreach (int n in new[] { 69, 45, 50, 37, 23 }) body.RowStyles.Add(new RowStyle(SizeType.Absolute, n));
            body.RowStyles.Add(new RowStyle(SizeType.Percent, 100));
            foreach (int n in new[] { 38, 56, 32 }) body.RowStyles.Add(new RowStyle(SizeType.Absolute, n));
            BodyLabel(heading, 21, true); heading.Text = Language.T("راه‌اندازی آزمایشگاه"); body.Controls.Add(heading, 0, 0);
            BodyLabel(message, 12, true); message.Text = Language.T("بررسی محیط ویندوز"); body.Controls.Add(message, 0, 1);
            var platform = new FlowLayoutPanel { Dock = DockStyle.Fill, FlowDirection = Language.English ? FlowDirection.LeftToRight : FlowDirection.RightToLeft, WrapContents = false };
            var system = TextLabel(Language.T("توزیع WSL"), Font, ink); system.Dock = DockStyle.None; system.Size = new Size(90, 34);
            distro.DropDownStyle = ComboBoxStyle.DropDownList; distro.Width = 205; distro.Margin = new Padding(6, 6, 0, 0);
            platform.Controls.Add(system); platform.Controls.Add(distro); body.Controls.Add(platform, 0, 2);
            progress.Dock = DockStyle.Bottom; progress.Height = 8; progress.Maximum = 6; body.Controls.Add(progress, 0, 3);
            body.Controls.Add(new Panel(), 0, 4);
            BodyLabel(detail, 11, false); detail.TextAlign = ContentAlignment.TopLeft; body.Controls.Add(detail, 0, 5);
            link.Dock = DockStyle.Fill; link.TextAlign = ContentAlignment.MiddleRight; link.RightToLeft = RightToLeft.No;
            link.Font = new Font("Consolas", 13, FontStyle.Bold); link.LinkColor = teal; link.Click += (s, e) => Open();
            body.Controls.Add(link, 0, 6);
            var actions = new FlowLayoutPanel { FlowDirection = Language.English ? FlowDirection.LeftToRight : FlowDirection.RightToLeft, WrapContents = false, Dock = DockStyle.Fill };
            ButtonStyle(primary, Language.T("نصب و بررسی"), true); ButtonStyle(copy, Language.T("کپی لینک"), false); ButtonStyle(retest, Language.T("تکرار تست‌ها"), false);
            actions.Controls.Add(primary); actions.Controls.Add(copy); actions.Controls.Add(retest); body.Controls.Add(actions, 0, 7);
            log.Text = Language.T("مشاهدهٔ گزارش نصب"); log.UseVisualStyleBackColor = true; log.FlatStyle = FlatStyle.Flat;
            log.FlatAppearance.BorderSize = 0; log.AutoSize = true; log.Anchor = AnchorStyles.Left;
            log.ForeColor = teal; log.Cursor = Cursors.Hand; body.Controls.Add(log, 0, 8);
            copy.Visible = retest.Visible = false; primary.Enabled = false;
            host = new WindowsHost(Post, true);
            log.Click += (s, e) => { if (File.Exists(host.Log)) Process.Start("notepad.exe", WindowsHost.Quote(host.Log)); };
            copy.Click += (s, e) => { try { Clipboard.SetText(url); detail.Text = Language.T("لینک آزمایشگاه کپی شد."); } catch (Exception ex) { detail.Text = ex.Message; } };
            primary.Click += async (s, e) => { if (url.Length > 0) Open(); else await StartWork(); };
            retest.Click += async (s, e) => { forceTests = true; await StartWork(); };
            distro.SelectedIndexChanged += (s, e) => { if (initialized && !busy) ResetReady(); };
            Shown += async (s, e) => {
                try {
                    await LoadDistros();
                    Welcome();
                    if ((host.Previous().Length > 0 && Selected == host.Previous()) || forceTests) await StartWork();
                } catch (Exception ex) { Failed(ex); }
            };
            FormClosing += (s, e) => {
                if (busy && e.CloseReason == CloseReason.UserClosing &&
                    MessageBox.Show(this, Language.T("راه‌اندازی هنوز در حال اجراست. می‌خواهید پنجره را ببندید؟"), Text,
                        MessageBoxButtons.YesNo, MessageBoxIcon.Question, MessageBoxDefaultButton.Button2,
                        Language.English ? (MessageBoxOptions)0 : MessageBoxOptions.RightAlign | MessageBoxOptions.RtlReading) != DialogResult.Yes) e.Cancel = true;
            };
        }
        private string Selected { get { return distro.SelectedItem as string; } }
        private async Task LoadDistros() {
            initialized = false;
            string[] names = await Task.Run(() => host.Distros());
            distro.Items.Clear(); distro.Items.AddRange(names); distro.SelectedItem = host.Preferred(names);
            distro.Enabled = names.Length > 1; initialized = true;
        }
        private void Highlight(int index) {
            for (int i = 0; i < stages.Length; i++)
                stages[i].ForeColor = i <= index ? Color.White : Color.FromArgb(163, 191, 193);
        }
        private void Welcome() {
            message.Text = Language.T("آمادهٔ راه‌اندازی"); heading.Text = Language.T("راه‌اندازی آزمایشگاه");
            detail.Text = host.ConnectionOnly ? Language.T("آزمایشگاه به gem5 موجود در توزیع انتخابی وصل می‌شود. پس از سه اجرای آزمایشی، لینک مرورگر آماده است.") :
                Language.T("راه‌انداز ابتدا gem5 را پیدا یا نصب می‌کند. پس از تأیید سه شبیه‌سازی، آزمایشگاه در مرورگر شما باز می‌شود.");
            primary.Enabled = true; primary.Text = host.ConnectionOnly ? Language.T("اتصال و بررسی") : Language.T("نصب و بررسی"); Highlight(0);
        }
        private void ResetReady() {
            url = ""; pending = ""; enginePath = ""; link.Text = ""; copy.Visible = retest.Visible = false;
            progress.Value = 0; Welcome();
        }
        private void Post(Notice n) {
            if (IsDisposed || !IsHandleCreated) return;
            try { BeginInvoke((Action)(() => Display(n))); } catch (InvalidOperationException) {}
        }
        private void Display(Notice n) {
            int stage = n.step == "prepare" || n.step == "wait" ? 0 : n.step == "detect" || n.step == "install" ? 1 :
                n.step == "launch" || n.step == "ready" ? 3 : 2;
            Highlight(stage);
            int point = n.step == "ready" ? 6 : stage == 3 || n.step == "checked" ? 5 :
                stage == 2 ? Math.Max(2, n.number + 1) : stage;
            progress.Value = Math.Min(6, point);
            message.Text = n.title;
            if (n.step != "ready") detail.Text = n.detail;
        }
        private void Open() {
            if (url.Length == 0) return;
            try { Process.Start(new ProcessStartInfo(url) { UseShellExecute = true }); }
            catch (Exception) { detail.Text = Language.T("لینک زیر را کپی کنید و در مرورگر باز کنید."); }
        }
        private void Failed(Exception ex) {
            heading.Text = Language.T("ادامهٔ راه‌اندازی"); message.Text = Language.T("راه‌اندازی کامل نشد"); detail.Text = ex.Message;
            primary.Enabled = true; primary.Text = Language.T("تلاش دوباره"); host.Record(ex.ToString());
        }
        private bool ChooseEngine() {
            using (var dialog = new Form { Text = Language.T("مسیر نصب gem5"), StartPosition = FormStartPosition.CenterParent,
                    FormBorderStyle = FormBorderStyle.FixedDialog, MaximizeBox = false, MinimizeBox = false,
                    ClientSize = new Size(540, 148), Font = Font, AutoScaleMode = AutoScaleMode.Dpi }) {
                var label = new Label { Text = Language.T("مسیر کامل gem5.opt یا پوشهٔ ساخت در لینوکس"), RightToLeft = Language.English ? RightToLeft.No : RightToLeft.Yes,
                    TextAlign = ContentAlignment.MiddleLeft, Bounds = new Rectangle(16, 10, 508, 30) };
                var input = new TextBox { Text = enginePath, Bounds = new Rectangle(16, 48, 508, 32) };
                var ok = new Button { Text = Language.T("اتصال"), DialogResult = DialogResult.OK, Bounds = new Rectangle(422, 94, 102, 36) };
                var cancel = new Button { Text = Language.T("بازگشت"), DialogResult = DialogResult.Cancel, Bounds = new Rectangle(308, 94, 102, 36) };
                dialog.Controls.AddRange(new Control[] { label, input, ok, cancel }); dialog.AcceptButton = ok; dialog.CancelButton = cancel;
                if (dialog.ShowDialog(this) != DialogResult.OK || string.IsNullOrWhiteSpace(input.Text)) return false;
                enginePath = input.Text.Trim(); return true;
            }
        }
        private async Task StartWork() {
            if (busy) return;
            busy = true; primary.Enabled = false; distro.Enabled = false; retest.Visible = copy.Visible = false; link.Text = ""; url = "";
            try {
                string chosen = Selected;
                if (pending == "engine") {
                    if (!ChooseEngine()) return;
                    pending = "";
                }
                if (pending == "wsl" || pending == "convert" || pending == "account") {
                    string action = pending; pending = "";
                    message.Text = action == "account" ? Language.T("ساخت حساب Ubuntu") : Language.T("آماده‌سازی WSL");
                    detail.Text = action == "account" ? Language.T("در پنجرهٔ Ubuntu نام کاربری و گذرواژه را انتخاب کنید.") : Language.T("در صورت نمایش، درخواست مجوز ویندوز را تأیید کنید.");
                    await Task.Run(() => host.PrepareWindows(action, chosen));
                    if (action == "account") { primary.Text = Language.T("ادامه"); return; }
                    await LoadDistros(); chosen = Selected; distro.Enabled = false;
                } else if (pending == "restart") { pending = ""; await LoadDistros(); chosen = Selected; distro.Enabled = false; }
                bool verifyAgain = forceTests; forceTests = false;
                heading.Text = Language.T("راه‌اندازی آزمایشگاه");
                url = await Task.Run(() => host.Run(chosen, verifyAgain, enginePath));
                heading.Text = Language.T("آزمایشگاه آماده است"); message.Text = Language.T("هر سه تست سلامت تأیید شد");
                detail.Text = Language.T("برای ورود از دکمهٔ زیر استفاده کنید. همین نشانی روی این رایانه در مرورگر باز می‌شود.");
                link.Text = url; primary.Text = Language.T("باز کردن آزمایشگاه"); copy.Visible = retest.Visible = true;
                progress.Value = 6; Highlight(3); if (openBrowser) Open();
            } catch (NextAction ex) {
                pending = ex.Action; message.Text = pending == "engine" ? Language.T("اتصال به gem5 موجود") : Language.T("آماده‌سازی ویندوز و Ubuntu"); detail.Text = ex.Message;
                primary.Text = pending == "wsl" ? Language.T("نصب WSL و Ubuntu") : pending == "convert" ? Language.T("تبدیل به WSL 2") :
                    pending == "account" ? Language.T("باز کردن Ubuntu") : pending == "engine" ? Language.T("معرفی مسیر gem5") : Language.T("بررسی دوباره");
            } catch (Exception ex) { Failed(ex); }
            finally { busy = false; primary.Enabled = true; distro.Enabled = distro.Items.Count > 1; }
        }
    }

    internal static class Program {
        [STAThread] private static int Main(string[] args) {
            Language.Select(args);
            if (args.Contains("--headless")) {
                WindowsHost host = null;
                try {
                    host = new WindowsHost(n => {}, false);
                    host.Run(host.Preferred(host.Distros()), args.Contains("--retest")); return 0;
                } catch (Exception ex) { if (host != null) host.Record(ex.ToString()); return 1; }
            }
            Application.EnableVisualStyles(); Application.SetCompatibleTextRenderingDefault(false);
            while (true) {
                using (var wizard = new Wizard(!args.Contains("--no-browser"), args.Contains("--retest"))) {
                    Application.Run(wizard);
                    if (!wizard.SwitchLanguage) return 0;
                }
            }
        }
    }
}


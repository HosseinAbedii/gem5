using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Reflection;
using System.Text;
using System.Web.Script.Serialization;

namespace Gem5Classroom {
    internal static class Language {
        internal static bool English;
        private static readonly Lazy<Dictionary<string, string>> Messages =
            new Lazy<Dictionary<string, string>>(() => {
                using (var stream = Assembly.GetExecutingAssembly().GetManifestResourceStream("en.json"))
                using (var reader = new StreamReader(stream, Encoding.UTF8)) {
                    return new JavaScriptSerializer().Deserialize<Dictionary<string, string>>(reader.ReadToEnd());
                }
            });
        internal static void Select(string[] args) {
            var code = Environment.GetEnvironmentVariable("GEM5_LAB_LANG");
            int index = Array.IndexOf(args, "--lang");
            if (index >= 0 && index + 1 < args.Length) code = args[index + 1];
            if (code != "en" && code != "fa") code = CultureInfo.CurrentUICulture.TwoLetterISOLanguageName;
            English = code != "fa";
        }
        internal static string Code { get { return English ? "en" : "fa"; } }
        internal static string T(string source) {
            string value;
            return English && Messages.Value.TryGetValue(source, out value) ? value : source;
        }
    }
}

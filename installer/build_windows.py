"""Build the two Windows launchers with the .NET Framework compiler, on Windows or WSL."""
import hashlib
import os
import subprocess
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output"


def win_path(path):
    if os.name == "nt":
        return str(path.resolve())
    return subprocess.check_output(["wslpath", "-w", str(path.resolve())], text=True).strip()


def build():
    windows = Path(os.environ["WINDIR"]) if os.name == "nt" else Path("/mnt/c/Windows")
    choices = (windows / "Microsoft.NET" / folder / "v4.0.30319/csc.exe" for folder in ("Framework64", "Framework"))
    compiler = next((p for p in choices if p.exists()), None)
    if compiler is None:
        raise SystemExit("The Windows .NET Framework C# compiler was not found")
    for run_name, exe_name, connect in (("Gem5-Lab-Linux.run", "Gem5-Lab-Setup.exe", False),
                                         ("Gem5-Lab-Connect.run", "Gem5-Lab-Connect.exe", True)):
        run = OUT / run_name
        with tempfile.TemporaryDirectory(dir=OUT) as tmp:
            stage = Path(tmp)
            checksum = stage/"kit.sha256"
            checksum.write_text(hashlib.sha256(run.read_bytes()).hexdigest(), encoding="ascii")
            executable = stage/exe_name
            args = [str(compiler), "/nologo", "/target:winexe", "/platform:anycpu", "/optimize+", "/codepage:65001",
                    "/r:System.Windows.Forms.dll", "/r:System.Drawing.dll", "/r:System.Web.Extensions.dll",
                    "/r:Microsoft.CSharp.dll", "/out:"+win_path(executable), "/resource:"+win_path(run)+",kit.run",
                    "/resource:"+win_path(checksum)+",kit.sha256",
                    "/resource:"+win_path(ROOT/"student_lab/assets/i18n/en.json")+",en.json"]
            if connect:
                marker = stage/"connect.only"
                marker.write_text("connect", encoding="ascii")
                args.append("/resource:"+win_path(marker)+",connect.only")
            args += [win_path(ROOT/"installer"/name) for name in ("Language.cs", "WindowsHost.cs", "Wizard.cs")]
            subprocess.run(args, check=True)
            executable.replace(OUT/exe_name)
            print(OUT/exe_name, flush=True)


if __name__ == "__main__":
    build()


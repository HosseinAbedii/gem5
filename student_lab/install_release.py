"""Install the classroom payload into a versioned per-user directory."""
import fcntl
import hashlib
import os
import shutil
import stat
import sys
import tempfile
from pathlib import Path
from zipfile import ZipFile


def data_home():
    custom = os.environ.get("GEM5_LAB_HOME")
    return (Path(custom) if custom else Path(os.environ.get("XDG_DATA_HOME") or Path.home()/".local/share")/"gem5-classroom").expanduser().resolve()


def file_digest(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def install(kit):
    base = data_home() / "releases"
    base.mkdir(parents=True, exist_ok=True)
    release = base / file_digest(kit)
    with (base / ".extract.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if not release.is_dir():
            with tempfile.TemporaryDirectory(prefix=".install-", dir=base) as tmp:
                stage = Path(tmp) / "app"
                stage.mkdir()
                with ZipFile(kit) as archive:
                    for member in archive.infolist():
                        root, sep, relative = member.filename.partition("/")
                        if root != "gem5-student-lab" or not sep or not relative:
                            raise ValueError("Invalid package structure / ساختار بسته معتبر نیست")
                        destination = (stage / relative).resolve()
                        if not destination.is_relative_to(stage) or stat.S_ISLNK(member.external_attr >> 16):
                            raise ValueError("Invalid package path / مسیر داخل بسته معتبر نیست")
                        if member.is_dir():
                            destination.mkdir(parents=True, exist_ok=True)
                            continue
                        destination.parent.mkdir(parents=True, exist_ok=True)
                        with archive.open(member) as src, destination.open("xb") as dst:
                            shutil.copyfileobj(src, dst, 1024 * 1024)
                        if relative == "start-lab.sh" or relative.startswith("bin/"):
                            destination.chmod(0o755)
                if not (stage/"setup_lab.py").is_file() or not (stage/"kit.json").is_file():
                    raise ValueError("Incomplete installation package / بستهٔ نصب ناقص است")
                stage.rename(release)
    return release


if __name__ == "__main__":
    kit = Path(sys.argv[1]).resolve()
    app = install(kit)
    os.execv(sys.executable, [sys.executable, "-B", str(app/"setup_lab.py"), *sys.argv[2:]])


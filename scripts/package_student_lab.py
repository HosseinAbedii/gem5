"""Build the offline student handout from the lab and the shared course code."""
import argparse
import gzip
import json
import platform
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / "student_lab"
sys.path.insert(0, str(LAB))
from catalog import LESSONS
from engine_setup import REVISION, VERSION
from install_release import file_digest
from runner import discover


def write_engine(archive, prefix, work, binary):
    source = work / "source.tar.gz"
    subprocess.run(["git", "-C", str(ROOT/"gem5"), "archive", "--format=tar.gz", "-o", str(source), REVISION],
                   check=True)
    record = dict(version=VERSION, revision=REVISION, upstream="https://github.com/gem5/gem5",
                  source=dict(file=source.name, sha256=file_digest(source)), binaries={})
    archive.write(source, prefix+"engine/"+source.name, compress_type=ZIP_STORED)
    if binary:
        info = discover(binary)
        if not info["ready"] or info["version"] != VERSION:
            raise ValueError("The bundled native engine must be the pinned release built with RISC-V support")
        stripped = work/"gem5.opt"
        subprocess.run(["strip", "--strip-unneeded", "-o", str(stripped), str(binary)], check=True)
        machine = platform.machine().lower()
        packed = work/(machine+".gz")
        with stripped.open("rb") as src, packed.open("wb") as file, gzip.GzipFile(
                filename="", fileobj=file, mode="wb", compresslevel=6, mtime=0) as dst:
            shutil.copyfileobj(src, dst, 1024*1024)
        record["binaries"][machine] = dict(file=packed.name, sha256=file_digest(packed),
                                           binary_sha256=file_digest(stripped))
        archive.write(packed, prefix+"engine/"+packed.name, compress_type=ZIP_STORED)
    archive.writestr(prefix+"engine/manifest.json", json.dumps(record, indent=2)+"\n")


def package(target, binary=None, full=False):
    shared = {
        "course/cache_validation.py": ROOT/"configs/basic/cache_validation.py",
        "course/run_phase05_dram_energy.py": ROOT/"scripts/run_phase05_dram_energy.py",
        "workloads/memory_roi_bench.c": ROOT/"benchmarks/source/memory_roi_bench.c",
        "workloads/memory_bench.c": ROOT/"benchmarks/source/memory_bench.c",
        "workloads/phase04_multicore_bench.c": ROOT/"benchmarks/source/phase04_multicore_bench.c",
        "course/phase04_multicore.py": ROOT/"configs/basic/phase04_multicore.py",
        "course/verify_phase04_run.py": ROOT/"scripts/verify_phase04_run.py",
        "workloads/hello.c": ROOT/"gem5/tests/test-progs/hello/src/hello.c",
        "workloads/m5op.S": ROOT/"gem5/util/m5/src/abi/riscv/m5op.S",
        "workloads/include/gem5/m5ops.h": ROOT/"gem5/include/gem5/m5ops.h",
        "workloads/include/gem5/asm/generic/m5ops.h": ROOT/"gem5/include/gem5/asm/generic/m5ops.h",
        "workloads/include/gem5/hypercall_ids.h": ROOT/"gem5/include/gem5/hypercall_ids.h",
        "licenses/gem5-LICENSE": ROOT/"gem5/LICENSE",
    }
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=target.parent, suffix=".zip", delete=False) as tmp:
        stage = Path(tmp.name)
    prefix = "gem5-student-lab/"
    try:
        with tempfile.TemporaryDirectory(dir=target.parent) as tmpdir, ZipFile(stage, "w", ZIP_DEFLATED, compresslevel=8) as z:
            profile = "full" if full else "connect"
            z.writestr(prefix+"kit.json", json.dumps({"profile": profile}, indent=2)+"\n")
            if full:
                write_engine(z, prefix, Path(tmpdir), binary)
            script = (LAB/"start-lab.sh").read_text()
            z.writestr(prefix+"start-lab.sh", script.replace("kit_profile=full", "kit_profile="+profile))
            files = [*LAB.glob("*.py"), LAB/"README.md", LAB/"README.en.md", LAB/"start-lab.cmd"]
            for folder in ("assets", "bin", "web", "workloads", "examples"):
                files += [p for p in (LAB/folder).rglob("*") if p.is_file()]
            for p in sorted(files):
                z.write(p, prefix+p.relative_to(LAB).as_posix())
            for name, p in shared.items():
                z.write(p, prefix+name)
            for key, model in LESSONS.items():
                z.writestr(prefix+f"examples/{key}.json",
                           json.dumps(model["template"], ensure_ascii=False, indent=2)+"\n")
            example = {**LESSONS["commit"]["template"], "sweep":{
                "commit_width":[4,8,16], "pattern":["sequential","strided","random"]}}
            z.writestr(prefix+"examples/commit-three-patterns.json", json.dumps(example, indent=2)+"\n")
        with ZipFile(stage) as z:
            if z.testzip():
                raise ValueError("ZIP integrity check failed")
        stage.chmod(0o644)
        stage.replace(target)
    finally:
        stage.unlink(missing_ok=True)
    print(target)


def make_launcher(target, launcher, full):
    profile = "full" if full else "connect"
    with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as handle:
        stage = Path(handle.name)
        try:
            header = (LAB/"start-lab.sh").read_text().replace("kit_profile=full", "kit_profile="+profile)
            handle.write(header.rstrip().encode() + b"\n")
            with target.open("rb") as payload:
                shutil.copyfileobj(payload, handle)
        except BaseException:
            stage.unlink(missing_ok=True)
            raise
    stage.chmod(0o755)
    stage.replace(launcher)
    print(launcher)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT/"output/gem5-student-lab.zip")
    parser.add_argument("--native", type=Path, default=ROOT/"gem5/build/RISCV/gem5.opt",
                        help="Native simulator to embed alongside the pinned gem5 source")
    args = parser.parse_args()
    target = args.out.resolve()
    package(target)
    make_launcher(target, target.with_name("Gem5-Lab-Connect.run"), False)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        full_zip = Path(tmp)/"full.zip"
        package(full_zip, args.native.resolve() if args.native.is_file() else None, True)
        make_launcher(full_zip, target.with_name("Gem5-Lab-Linux.run"), True)


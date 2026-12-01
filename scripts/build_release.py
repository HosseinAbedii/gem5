"""Build the classroom release assets from a local Git tag on Windows with Ubuntu/WSL."""
import argparse
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def git(folder, *args):
    return subprocess.check_output(["git", "-C", folder, *args], text=True).strip()


def checkout(source, commit, target):
    # Fetch from the local object database, leaving active experiments and builds alone.
    subprocess.run(["git", "init", "--quiet", target], check=True)
    git(target, "fetch", "--quiet", "--no-tags", "--depth=1", str(source), commit)
    git(target, "checkout", "--quiet", "--detach", "FETCH_HEAD")


def package_results(output):
    root = ROOT / "results"
    prefixes = ("hello-", "cache-validation-", "phase02_", "phase03_", "phase04_", "phase05_")
    folders = sorted(p for p in root.iterdir() if p.is_dir() and p.name.startswith(prefixes))
    if not folders:
        raise SystemExit("No course experiment results found under results/")
    with tarfile.open(output / "gem5-experiment-results.tar.gz", "w:gz", compresslevel=6) as archive:
        for folder in folders:
            archive.add(folder, arcname=folder.relative_to(ROOT))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tag", help="Existing Git tag, for example v0.1.0")
    parser.add_argument("--native", type=Path, help="Native RISC-V-capable gem5 executable to bundle")
    parser.add_argument("--with-results", action="store_true", help="Also archive the local course measurements")
    args = parser.parse_args()
    ref = "refs/tags/" + args.tag
    git(ROOT, "check-ref-format", ref)
    commit = git(ROOT, "rev-parse", "--verify", ref + "^{commit}")
    upstream = git(ROOT, "rev-parse", commit + ":gem5")
    if not (ROOT / "gem5/.git").exists():
        parser.error("Initialize the engine with git submodule update --init gem5")
    if args.native and not args.native.is_file():
        parser.error(f"Missing native gem5 executable: {args.native}")
    native = (args.native or ROOT / "gem5/build/RISCV/gem5.opt").resolve()
    target = ROOT / "output/releases" / args.tag
    if target.exists():
        parser.exit(1, f"Release directory already exists: {target}\n")
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".release-", dir=target.parent) as tmp:
        snapshot = Path(tmp) / "course"
        checkout(ROOT, commit, snapshot)
        checkout(ROOT / "gem5", upstream, snapshot / "gem5")
        output = snapshot / "output"
        subprocess.run([sys.executable, "-B", snapshot / "scripts/package_student_lab.py",
                        "--native", native], check=True)
        subprocess.run([sys.executable, "-B", snapshot / "installer/build_windows.py"], check=True)
        git(snapshot, "archive", "--format=zip", "--prefix=gem5-stdlib-examples/",
            "--add-file=" + str(snapshot / "docs/gem5-stdlib/README.md"),
            "--output=" + str(output / "gem5-stdlib-examples.zip"), "HEAD",
            "configs/basic", "benchmarks/source", "scripts/build_benchmark.sh",
            "scripts/run_cache_validation.sh", "scripts/run_hello.sh")
        if args.with_results:
            package_results(output)
        files = sorted(p.name for p in output.iterdir() if p.is_file())
        with (output / "SHA256SUMS").open("xb") as sums:
            subprocess.run(["sha256sum", "--", *files], cwd=output, stdout=sums, check=True)
        subprocess.run(["sha256sum", "--check", "--strict", "SHA256SUMS"], cwd=output, check=True)
        output.rename(target)
    print(f"{args.tag} ({commit}) · gem5 {upstream}\n{target}", flush=True)


if __name__ == "__main__":
    main()

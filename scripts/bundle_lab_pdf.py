"""Maintainer tool to refresh the pure-Python vector PDF runtime in the kit.

Inputs are unpacked distributions of ReportLab 4.4.9, arabic-reshaper 3.1.0,
and python-bidi 0.6.12. All included third-party source and licenses remain
readable inside the ZIP. Students do not run this tool.
"""
import argparse
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


def build(roots, dest):
    with ZipFile(dest, "w", ZIP_DEFLATED) as out:
        for name, metadata in (("reportlab", "reportlab"), ("arabic_reshaper", "arabic_reshaper"),
                               ("bidi", "python_bidi")):
            root = next(p for p in roots if (p / name).is_dir())
            for path in sorted((root / name).rglob("*.py")):
                entry = path.relative_to(root).as_posix()
                if name == "reportlab" and entry.split("/")[1] not in (
                    "lib", "pdfbase", "pdfgen", "__init__.py", "rl_config.py", "rl_settings.py"):
                    continue
                data = path.read_bytes()
                if entry == "reportlab/lib/utils.py":
                    # The kit draws text and vectors only. Defer the raster-only
                    # dependency so the same distribution runs on x86 and ARM.
                    old = b"from PIL import Image"
                    assert data.count(old) == 1
                    data = data.replace(old, b"try:\n    from PIL import Image\nexcept ImportError:\n    Image = None")
                if entry == "bidi/__init__.py":
                    data = data.replace(b"from .wrapper import get_base_level, get_display",
                                        b"from .algorithm import get_base_level, get_display")
                out.writestr(entry, data)
            info = next(root.glob(metadata + "-*.dist-info"))
            for path in sorted(info.rglob("*")):
                if path.is_file() and (path.name == "METADATA" or any(
                    term in path.as_posix().lower() for term in ("license", "copying"))):
                    out.write(path, path.relative_to(root).as_posix())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("roots", type=Path, nargs="+")
    args = parser.parse_args()
    build(args.roots, Path(__file__).resolve().parents[1] / "student_lab/assets/pdf-runtime.zip")

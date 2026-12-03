"""Make original photos safe to commit to the public repo: no metadata (GPS!), sane size.

    python -m bazar.prepare [--check] [PATH ...]

Without PATHs it processes every photo under items/*/photos/. Without --check it rewrites
problematic photos in place (EXIF rotation applied, metadata removed, long edge capped at
MAX_EDGE). With --check it only reports them and exits 1. The pre-commit hook and the
test suite use --check.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from PIL import Image

from .model import PHOTO_EXTS
from .photos import clean_image

MAX_EDGE = 2400
QUALITY = 90
FORMATS = {".jpg": "JPEG", ".jpeg": "JPEG", ".png": "PNG", ".webp": "WEBP"}


def photo_files(root: Path) -> list[Path]:
    """All photos under <root>/items/*/photos/, examples included."""
    return sorted(
        p for p in (root / "items").glob("*/photos/*")
        if p.is_file() and p.suffix.lower() in PHOTO_EXTS
    )


def problems(path: Path) -> list[str]:
    with Image.open(path) as im:
        found = []
        if len(im.getexif()):
            found.append("EXIF metadata (may include GPS location)")
        if any(k in im.info for k in ("xmp", "XML:com.adobe.xmp")):
            found.append("XMP metadata")
        if "comment" in im.info:
            found.append("embedded comment")
        if max(im.size) > MAX_EDGE:
            found.append(f"larger than {MAX_EDGE} px")
        return found


def clean(path: Path) -> None:
    im = clean_image(path)
    im.thumbnail((MAX_EDGE, MAX_EDGE), Image.Resampling.LANCZOS)
    fmt = FORMATS[path.suffix.lower()]
    options = {"quality": QUALITY} if fmt in ("JPEG", "WEBP") else {}
    tmp = path.with_name(f".{path.name}.tmp")
    im.save(tmp, fmt, **options)
    os.replace(tmp, path)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Strip metadata from item photos before committing.")
    parser.add_argument("--check", action="store_true", help="only report problems, exit 1 if any")
    parser.add_argument("paths", nargs="*", type=Path, help="photos to process (default: all items)")
    args = parser.parse_args(argv)
    paths = [p for p in args.paths if p.suffix.lower() in PHOTO_EXTS] or (
        [] if args.paths else photo_files(Path("."))
    )

    bad = {p: found for p in paths if (found := problems(p))}
    if args.check:
        for p, found in bad.items():
            print(f"  {p}: {', '.join(found)}", file=sys.stderr)
        if bad:
            print("These photos are not safe to publish. Run 'make photos' to clean them.", file=sys.stderr)
        return 1 if bad else 0
    for p, found in bad.items():
        clean(p)
        print(f"cleaned {p} ({', '.join(found)})")
    return 0


if __name__ == "__main__":
    sys.exit(main())

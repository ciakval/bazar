"""Build the static site.

    python -m bazar.build [--root .] [--out public] [--cache .cache/photos] [--examples]
"""
from __future__ import annotations

import argparse
import hashlib
import shutil
import sys
from pathlib import Path

from .model import ValidationError, load_items, load_site
from .photos import process_photo
from .render import make_env, render_site

REPO_ROOT = Path(__file__).resolve().parent.parent
TEMPLATES_DIR = REPO_ROOT / "templates"
STATIC_DIR = REPO_ROOT / "static"


def copy_static(src_dir: Path, out_dir: Path) -> dict[str, str]:
    """Copy static files under content-hashed names. Returns {"style.css": "style.<hash>.css"}."""
    assets: dict[str, str] = {}
    for f in sorted(p for p in src_dir.rglob("*") if p.is_file()):
        rel = f.relative_to(src_dir)
        digest = hashlib.sha256(f.read_bytes()).hexdigest()[:10]
        hashed = rel.with_name(f"{rel.stem}.{digest}{rel.suffix}")
        (out_dir / hashed).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(f, out_dir / hashed)
        assets[rel.as_posix()] = hashed.as_posix()
    return assets


def build(root: Path, out_dir: Path, cache_dir: Path, include_examples: bool = False) -> None:
    root, out_dir = root.resolve(), out_dir.resolve()
    if out_dir == root or out_dir in root.parents or (out_dir / "site.yaml").exists():
        raise ValueError(f"refusing to use {out_dir} as output: it would delete the content")

    site = load_site(root / "site.yaml")
    items = load_items(root / "items", site, include_examples=include_examples)

    if out_dir.exists():
        shutil.rmtree(out_dir)
    photos_out = out_dir / "photos"
    photos_out.mkdir(parents=True)
    for item in items:
        item.photos = [process_photo(p, cache_dir) for p in item.photo_paths]
        for photo in item.photos:
            for variant in (*photo.variants, photo.og):
                shutil.copy2(cache_dir / variant.name, photos_out / variant.name)

    assets = copy_static(STATIC_DIR, out_dir / "static")
    render_site(site, items, make_env(TEMPLATES_DIR, assets), out_dir)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build Honzův bazar into a static site.")
    parser.add_argument("--root", type=Path, default=Path("."), help="content root (site.yaml, items/)")
    parser.add_argument("--out", type=Path, default=Path("public"), help="output directory (wiped)")
    parser.add_argument("--cache", type=Path, default=Path(".cache/photos"), help="photo cache")
    parser.add_argument("--examples", action="store_true", help="also build items/_* examples (preview only)")
    args = parser.parse_args(argv)
    try:
        build(args.root, args.out, args.cache, include_examples=args.examples)
    except ValidationError as exc:
        print("Build failed, fix these problems:", file=sys.stderr)
        for error in exc.errors:
            print(f"  {error}", file=sys.stderr)
        return 1
    print(f"Built {args.out}/")
    return 0


if __name__ == "__main__":
    sys.exit(main())

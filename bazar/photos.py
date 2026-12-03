"""Turn original photos into metadata-free, resized WebP files plus one JPEG for link previews.

Outputs go to a cache directory and are named <sha256-of-original[:12]>-<width>.webp and
<hash>-og.jpg. A <hash>.json manifest lets an unchanged photo skip processing on the next build.
"""
from __future__ import annotations

import hashlib
import io
import json
from dataclasses import asdict, dataclass
from pathlib import Path

from PIL import Image, ImageCms, ImageOps

WIDTHS = (400, 1000, 1800)
OG_WIDTH = 1200
WEBP_QUALITY = 80
JPEG_QUALITY = 85


@dataclass(frozen=True)
class Variant:
    name: str  # file name inside the cache / public photos directory
    width: int
    height: int


@dataclass(frozen=True)
class ProcessedPhoto:
    variants: tuple[Variant, ...]  # WebP, ascending width
    og: Variant  # JPEG for Open Graph previews

    @property
    def smallest(self) -> Variant:
        return self.variants[0]

    @property
    def largest(self) -> Variant:
        return self.variants[-1]


def target_widths(original_width: int) -> list[int]:
    """The WIDTHS, capped at the original width (never upscale), without duplicates."""
    return sorted({min(w, original_width) for w in WIDTHS})


def _clean_image(src: Path) -> Image.Image:
    """Open, apply EXIF orientation, convert to sRGB RGB, and return a copy with no metadata."""
    with Image.open(src) as im:
        im.load()
        im = ImageOps.exif_transpose(im)
    icc = im.info.get("icc_profile")
    if icc:
        try:
            im = ImageCms.profileToProfile(
                im,
                ImageCms.ImageCmsProfile(io.BytesIO(icc)),
                ImageCms.createProfile("sRGB"),
                outputMode="RGB",
            )
        except (ImageCms.PyCMSError, OSError, ValueError):
            pass  # broken profile: fall back to a plain conversion below
    if im.mode in ("RGBA", "LA", "PA") or (im.mode == "P" and "transparency" in im.info):
        rgba = im.convert("RGBA")
        im = Image.new("RGB", rgba.size, (255, 255, 255))
        im.paste(rgba, mask=rgba.getchannel("A"))
    elif im.mode != "RGB":
        im = im.convert("RGB")
    clean = Image.new("RGB", im.size)  # brand-new image: no info, EXIF, XMP or ICC is carried over
    clean.paste(im)
    return clean


def _resize(im: Image.Image, width: int) -> Image.Image:
    if width >= im.width:
        return im
    height = round(im.height * width / im.width)
    return im.resize((width, height), Image.Resampling.LANCZOS)


def _load_manifest(manifest: Path, cache_dir: Path) -> ProcessedPhoto | None:
    if not manifest.exists():
        return None
    data = json.loads(manifest.read_text(encoding="utf-8"))
    photo = ProcessedPhoto(
        variants=tuple(Variant(**v) for v in data["variants"]), og=Variant(**data["og"])
    )
    if all((cache_dir / v.name).exists() for v in (*photo.variants, photo.og)):
        return photo
    return None


def process_photo(src: Path, cache_dir: Path) -> ProcessedPhoto:
    cache_dir.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256(src.read_bytes()).hexdigest()[:12]
    manifest = cache_dir / f"{digest}.json"
    cached = _load_manifest(manifest, cache_dir)
    if cached is not None:
        return cached

    im = _clean_image(src)
    variants = []
    for width in target_widths(im.width):
        resized = _resize(im, width)
        name = f"{digest}-{resized.width}.webp"
        resized.save(cache_dir / name, "WEBP", quality=WEBP_QUALITY, method=4)
        variants.append(Variant(name, resized.width, resized.height))

    og_image = _resize(im, OG_WIDTH)
    og = Variant(f"{digest}-og.jpg", og_image.width, og_image.height)
    og_image.save(cache_dir / og.name, "JPEG", quality=JPEG_QUALITY, optimize=True, progressive=True)

    photo = ProcessedPhoto(tuple(variants), og)
    manifest.write_text(json.dumps(asdict(photo)), encoding="utf-8")
    return photo

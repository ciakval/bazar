from __future__ import annotations

import datetime as dt
from pathlib import Path

import pytest
import yaml
from PIL import ExifTags, Image

SITE = {
    "title": "Testovací bazar",
    "intro": "Prodávám věci, které už nepotřebuju.",
    "seller_name": "Test Prodejce",
    "email": "test+bazar@example.com",
    "phone": "+420 777 000 111",
    "whatsapp": "420777000111",
    "default_pickup": "Brno",
    "terms": "Pouze osobní vyzvednutí v Brně. Při koupi více věcí slevím.",
    "hide_sold_by_default": True,
    "base_url": "https://bazar.example.cz",
    "categories": {"nabytek": "Nábytek", "elektronika": "Elektronika", "sport": "Sport"},
}


def item_data(**overrides) -> dict:
    """A valid item.yaml mapping. Pass key=None to remove a key."""
    data = {
        "title": "Kolo",
        "category": "sport",
        "status": "available",
        "price": 3500,
        "condition": "dobrý",
        "description": "Popis věci.",
        "added": dt.date(2026, 12, 1),
    }
    data.update(overrides)
    return {k: v for k, v in data.items() if v is not None}


def make_photo(path: Path, size=(1600, 1200), color=(120, 140, 120)) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", size, color).save(path, "JPEG")
    return path


def jpeg_with_gps_and_rotation(path):
    """300x200 pixels stored, EXIF orientation 6 (display rotated 90° → 200x300), with GPS."""
    im = Image.new("RGB", (300, 200), (200, 30, 30))
    exif = Image.Exif()
    exif[ExifTags.Base.Orientation] = 6
    exif[ExifTags.Base.Make] = "TestPhone"
    gps = exif.get_ifd(ExifTags.IFD.GPSInfo)
    gps[ExifTags.GPS.GPSLatitudeRef] = "N"
    gps[ExifTags.GPS.GPSLatitude] = (50.0, 4.0, 30.0)
    im.save(path, "JPEG", exif=exif)
    with Image.open(path) as check:  # the fixture must really carry GPS, or the test proves nothing
        assert check.getexif().get_ifd(ExifTags.IFD.GPSInfo)
    return path


class Content:
    """A content root (site.yaml + items/) inside tmp_path."""

    def __init__(self, root: Path):
        self.root = root
        self.items = root / "items"
        self.items.mkdir(parents=True)
        self.write_site()

    def write_site(self, **overrides) -> None:
        data = {k: v for k, v in {**SITE, **overrides}.items() if v is not None}
        (self.root / "site.yaml").write_text(
            yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8"
        )

    def add_item(self, folder: str, photos: int = 1, **overrides) -> Path:
        d = self.items / folder
        d.mkdir(parents=True)
        (d / "item.yaml").write_text(
            yaml.safe_dump(item_data(**overrides), allow_unicode=True), encoding="utf-8"
        )
        for n in range(photos):
            make_photo(d / "photos" / f"{n + 1:02d}.jpg", color=(40 * n % 255, 120, 140))
        return d


@pytest.fixture
def content(tmp_path) -> Content:
    return Content(tmp_path / "content")

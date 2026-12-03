import os

from PIL import ExifTags, Image

from bazar.photos import OG_WIDTH, process_photo, target_widths
from tests.conftest import make_photo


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


def outputs(photo):
    return [*photo.variants, photo.og]


def test_target_widths():
    assert target_widths(3000) == [400, 1000, 1800]
    assert target_widths(800) == [400, 800]
    assert target_widths(300) == [300]


def test_variants_and_og(tmp_path):
    src = make_photo(tmp_path / "a.jpg", size=(2000, 1500))
    photo = process_photo(src, tmp_path / "cache")
    assert [v.width for v in photo.variants] == [400, 1000, 1800]
    assert [v.height for v in photo.variants] == [300, 750, 1350]
    assert photo.smallest.width == 400 and photo.largest.width == 1800
    for v in photo.variants:
        with Image.open(tmp_path / "cache" / v.name) as im:
            assert im.format == "WEBP" and im.size == (v.width, v.height)
    assert photo.og.width == OG_WIDTH
    with Image.open(tmp_path / "cache" / photo.og.name) as im:
        assert im.format == "JPEG"


def test_never_upscaled(tmp_path):
    src = make_photo(tmp_path / "a.jpg", size=(500, 400))
    photo = process_photo(src, tmp_path / "cache")
    assert [v.width for v in photo.variants] == [400, 500]
    assert photo.og.width == 500


def test_metadata_stripped_and_rotation_applied(tmp_path):
    src = jpeg_with_gps_and_rotation(tmp_path / "gps.jpg")
    photo = process_photo(src, tmp_path / "cache")
    for v in outputs(photo):
        path = tmp_path / "cache" / v.name
        with Image.open(path) as im:
            assert im.size == (200, 300), "EXIF orientation must be applied to the pixels"
            assert len(im.getexif()) == 0
            assert "exif" not in im.info and "icc_profile" not in im.info and "xmp" not in im.info
        assert b"TestPhone" not in path.read_bytes()


def test_png_with_alpha(tmp_path):
    src = tmp_path / "a.png"
    Image.new("RGBA", (600, 400), (0, 0, 0, 0)).save(src)
    photo = process_photo(src, tmp_path / "cache")
    with Image.open(tmp_path / "cache" / photo.og.name) as im:
        assert im.mode == "RGB"


def test_cache_reused(tmp_path):
    src = make_photo(tmp_path / "a.jpg", size=(1200, 900))
    first = process_photo(src, tmp_path / "cache")
    mtimes = {v.name: os.stat(tmp_path / "cache" / v.name).st_mtime_ns for v in outputs(first)}
    second = process_photo(src, tmp_path / "cache")
    assert second == first
    assert {v.name: os.stat(tmp_path / "cache" / v.name).st_mtime_ns for v in outputs(second)} == mtimes


def test_names_depend_on_content(tmp_path):
    a = process_photo(make_photo(tmp_path / "a.jpg", color=(1, 2, 3)), tmp_path / "cache")
    b = process_photo(make_photo(tmp_path / "b.jpg", color=(200, 2, 3)), tmp_path / "cache")
    assert a.smallest.name != b.smallest.name

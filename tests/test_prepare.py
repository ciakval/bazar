import os

from PIL import Image

from bazar.build import REPO_ROOT
from bazar.prepare import MAX_EDGE, main, photo_files, problems
from tests.conftest import jpeg_with_gps_and_rotation, make_photo


def test_problems_flags_gps_exif(tmp_path):
    src = jpeg_with_gps_and_rotation(tmp_path / "gps.jpg")
    assert any("EXIF" in p for p in problems(src))


def test_problems_flags_oversized(tmp_path):
    src = make_photo(tmp_path / "big.jpg", size=(4000, 3000))
    assert any(str(MAX_EDGE) in p for p in problems(src))


def test_clean_photo_has_no_problems(tmp_path):
    assert problems(make_photo(tmp_path / "ok.jpg", size=(800, 600))) == []


def test_main_cleans_metadata_and_keeps_orientation(tmp_path, capsys):
    src = jpeg_with_gps_and_rotation(tmp_path / "gps.jpg")
    assert main([str(src)]) == 0
    with Image.open(src) as im:
        assert im.format == "JPEG"
        assert im.size == (200, 300), "rotation must be baked into the pixels"
        assert len(im.getexif()) == 0
    assert b"TestPhone" not in src.read_bytes()
    assert "gps.jpg" in capsys.readouterr().out


def test_main_downscales_oversized(tmp_path):
    src = make_photo(tmp_path / "big.jpg", size=(4000, 3000))
    main([str(src)])
    with Image.open(src) as im:
        assert im.size == (MAX_EDGE, 1800)


def test_main_leaves_clean_photos_alone(tmp_path):
    src = make_photo(tmp_path / "ok.jpg", size=(800, 600))
    before = os.stat(src).st_mtime_ns
    main([str(src)])
    assert os.stat(src).st_mtime_ns == before


def test_check_mode_reports_and_does_not_modify(tmp_path, capsys):
    src = jpeg_with_gps_and_rotation(tmp_path / "gps.jpg")
    data = src.read_bytes()
    assert main(["--check", str(src)]) == 1
    assert src.read_bytes() == data
    out = capsys.readouterr()
    assert "gps.jpg" in out.err and "make photos" in out.err
    main([str(src)])
    assert main(["--check", str(src)]) == 0


def test_png_and_webp_keep_their_format(tmp_path):
    for name, fmt in [("a.png", "PNG"), ("b.webp", "WEBP")]:
        path = tmp_path / name
        Image.new("RGB", (3000, 2000), (10, 20, 30)).save(path, fmt)
        main([str(path)])
        with Image.open(path) as im:
            assert im.format == fmt and im.size == (MAX_EDGE, 1600)


def test_photo_files_finds_all_item_photos(content):
    content.add_item("2026-12-kolo", photos=2)
    content.add_item("_priklad-x", photos=1)
    (content.items / "2026-12-kolo" / "photos" / "notes.txt").write_text("x")
    names = sorted(p.name for p in photo_files(content.root))
    assert names == ["01.jpg", "01.jpg", "02.jpg"]


def test_repo_photos_are_safe_to_publish():
    """The repo is public: every committed photo must be free of metadata (GPS!). CI gate."""
    bad = {str(p.relative_to(REPO_ROOT)): problems(p) for p in photo_files(REPO_ROOT)}
    assert {k: v for k, v in bad.items() if v} == {}

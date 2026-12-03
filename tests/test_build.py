import datetime as dt
import html
import re
import shutil
from pathlib import Path

import pytest

from bazar.build import REPO_ROOT, build, main

NBSP = "\u00a0"


@pytest.fixture
def built(content, tmp_path) -> Path:
    content.add_item("2026-11-stara-lampa", title="Stará lampa", category="nabytek",
                     price="zdarma", added=dt.date(2026, 11, 1))
    content.add_item("2026-12-kolo", title="Kolo", photos=3, price_new=9000, quantity=2)
    content.add_item("2026-12-monitor", title="Monitor", category="elektronika",
                     status="reserved", price="dohodou")
    content.add_item("2026-12-stul", title="Stůl", category="nabytek", status="sold", price=800)
    out = tmp_path / "public"
    build(content.root, out, tmp_path / "cache")
    return out


def raw(out: Path, rel: str) -> str:
    return (out / rel).read_text(encoding="utf-8")


def page(out: Path, rel: str) -> str:
    """Page text with HTML entities decoded (the e-mail address is entity-encoded)."""
    return html.unescape(raw(out, rel))


def test_pages_exist(built):
    for rel in ["index.html", "kolo/index.html", "stara-lampa/index.html", "monitor/index.html",
                "stul/index.html", "404.html"]:
        assert (built / rel).is_file(), rel
    assert len(list((built / "static").glob("style.*.css"))) == 1
    assert len(list((built / "static").glob("app.*.js"))) == 1


def test_index_order(built):
    assert re.findall(r'data-slug="([^"]+)"', raw(built, "index.html")) == [
        "kolo", "stara-lampa", "monitor", "stul"]


def test_price_formats(built):
    index = page(built, "index.html")
    assert f"3{NBSP}500{NBSP}Kč" in index
    assert "Zdarma" in index
    assert "Cena dohodou" in index
    assert "Prodáno" in index
    assert f"800{NBSP}Kč" not in index  # sold items show "Prodáno" instead of the price


def test_contact_links(built):
    p = page(built, "kolo/index.html")
    assert "https://wa.me/420777000111?text=Dobr%C3%BD%20den" in p
    assert "mailto:test+bazar@example.com?subject=Z%C3%A1jem%20o%3A%20Kolo" in p
    assert "test+bazar@example.com" not in raw(built, "kolo/index.html")  # obfuscated in the HTML
    assert "tel:+420777000111" in p
    assert "sticky-bar" in p


def test_no_whatsapp_or_phone_when_empty(content, tmp_path):
    content.write_site(whatsapp="", phone="")
    content.add_item("2026-12-kolo")
    build(content.root, tmp_path / "out", tmp_path / "cache")
    p = page(tmp_path / "out", "kolo/index.html")
    assert "wa.me" not in p and "tel:" not in p
    assert "mailto:" in p


def test_sold_page_has_no_contact(built):
    p = page(built, "stul/index.html")
    assert "wa.me" not in p and "mailto:" not in p and "sticky-bar" not in p
    assert "Prodáno" in p


def test_reserved_page_offers_backup(built):
    p = page(built, "monitor/index.html")
    assert "náhradník" in p
    assert "wa.me" in p


def test_item_facts(built):
    p = page(built, "kolo/index.html")
    assert f"nové stálo 9{NBSP}000{NBSP}Kč" in p
    assert "2 ks" in p
    assert f"1.{NBSP}prosince 2026" in p
    assert 'alt="Kolo, foto 3"' in p
    assert "Popis věci." in p


def test_open_graph(built):
    p = page(built, "kolo/index.html")
    assert '<meta property="og:title" content="Kolo">' in p
    assert '<meta property="og:url" content="https://bazar.example.cz/kolo/">' in p
    m = re.search(r'<meta property="og:image" content="https://bazar\.example\.cz/photos/([0-9a-f]{12}-og\.jpg)">', p)
    assert m and (built / "photos" / m.group(1)).is_file()
    assert '<link rel="canonical" href="https://bazar.example.cz/kolo/">' in p


def test_related_section(built):
    p = raw(built, "kolo/index.html")
    related = p[p.index('class="related"'):]
    assert set(re.findall(r'data-slug="([^"]+)"', related)) == {"stara-lampa", "monitor"}


def test_all_referenced_photos_exist(built):
    text = "".join(raw(built, rel) for rel in ["index.html", "kolo/index.html", "monitor/index.html"])
    names = set(re.findall(r"/photos/([0-9a-f]{12}-(?:\d+\.webp|og\.jpg))", text))
    assert names
    for name in names:
        assert (built / "photos" / name).is_file(), name


def test_chips_shown_with_three_categories(built):
    assert 'class="chips"' in raw(built, "index.html")


def test_chips_hidden_with_fewer_categories(content, tmp_path):
    content.add_item("2026-12-kolo")
    build(content.root, tmp_path / "out", tmp_path / "cache")
    assert 'class="chips"' not in raw(tmp_path / "out", "index.html")


def test_empty_site(content, tmp_path):
    build(content.root, tmp_path / "out", tmp_path / "cache")
    assert "Momentálně tu nic není" in page(tmp_path / "out", "index.html")


def test_version_comment(content, tmp_path, monkeypatch):
    monkeypatch.setenv("VERSION", "v1.2.3")
    monkeypatch.setenv("BUILD_ID", "abc123")
    build(content.root, tmp_path / "out", tmp_path / "cache")
    assert "v1.2.3 (abc123)" in raw(tmp_path / "out", "index.html")


def test_rebuild_removes_stale_pages(content, tmp_path):
    d = content.add_item("2026-12-kolo")
    out = tmp_path / "out"
    build(content.root, out, tmp_path / "cache")
    shutil.rmtree(d)
    build(content.root, out, tmp_path / "cache")
    assert not (out / "kolo").exists()


def test_refuses_to_wipe_content_root(content, tmp_path):
    with pytest.raises(ValueError):
        build(content.root, content.root, tmp_path / "cache")


def test_main_reports_errors(content, tmp_path, capsys):
    content.add_item("2026-12-kolo", status="sol")
    rc = main(["--root", str(content.root), "--out", str(tmp_path / "o"), "--cache", str(tmp_path / "c")])
    assert rc == 1
    err = capsys.readouterr().err
    assert "Build failed" in err and "items/2026-12-kolo/item.yaml: 'status'" in err


def test_examples_flag(tmp_path):
    rc = main(["--root", str(REPO_ROOT), "--examples", "--out", str(tmp_path / "o"), "--cache", str(tmp_path / "c")])
    assert rc == 0
    assert (tmp_path / "o" / "priklad-kolo" / "index.html").is_file()


def test_real_content_builds(tmp_path):
    """The repo's own site.yaml and items/ must always build. CI runs this before deploying."""
    assert main(["--root", str(REPO_ROOT), "--out", str(tmp_path / "o"), "--cache", str(tmp_path / "c")]) == 0


def test_terms_on_index_and_every_item_page(built):
    terms = "Pouze osobní vyzvednutí v Brně. Při koupi více věcí slevím."
    for rel in ["index.html", "kolo/index.html", "monitor/index.html", "stul/index.html"]:
        assert terms in page(built, rel), rel
    assert "Osobní vyzvednutí" in page(built, "kolo/index.html")

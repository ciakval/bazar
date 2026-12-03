import datetime as dt
import html
from types import SimpleNamespace
from urllib.parse import unquote

from bazar.render import (
    czech_date,
    format_kc,
    item_url,
    mailto_link,
    markdown,
    obfuscate,
    photo_count,
    price_kind,
    price_label,
    related_items,
    tel_link,
    whatsapp_link,
)

NBSP = "\u00a0"
SITE = SimpleNamespace(base_url="https://bazar.example.cz/", email="test+bazar@example.com", whatsapp="420777000111")
ITEM = SimpleNamespace(slug="kolo", title='Kolo "Author" & spol.')


def test_format_kc():
    assert format_kc(450) == f"450{NBSP}Kč"
    assert format_kc(3500) == f"3{NBSP}500{NBSP}Kč"
    assert format_kc(1250000) == f"1{NBSP}250{NBSP}000{NBSP}Kč"


def test_price_label_and_kind():
    assert price_label(3500) == f"3{NBSP}500{NBSP}Kč"
    assert price_label("zdarma") == "Zdarma"
    assert price_label("dohodou") == "Cena dohodou"
    assert [price_kind(p) for p in (3500, "zdarma", "dohodou")] == ["kc", "free", "deal"]


def test_czech_date():
    assert czech_date(dt.date(2026, 12, 3)) == f"3.{NBSP}prosince 2026"
    assert czech_date(dt.date(2027, 1, 15)) == f"15.{NBSP}ledna 2027"


def test_photo_count():
    assert [photo_count(n) for n in (1, 2, 4, 5, 12)] == [
        f"1{NBSP}fotka", f"2{NBSP}fotky", f"4{NBSP}fotky", f"5{NBSP}fotek", f"12{NBSP}fotek"
    ]


def test_item_url():
    assert item_url(SITE, ITEM) == "https://bazar.example.cz/kolo/"


def test_whatsapp_link():
    link = whatsapp_link(SITE, ITEM)
    prefix = "https://wa.me/420777000111?text="
    assert link.startswith(prefix)
    assert " " not in link and "&" not in link[len(prefix):]
    assert unquote(link[len(prefix):]) == 'Dobrý den, mám zájem o: Kolo "Author" & spol. (https://bazar.example.cz/kolo/)'


def test_mailto_link():
    link = mailto_link(SITE, ITEM)
    prefix = "mailto:test+bazar@example.com?subject="
    assert link.startswith(prefix)
    assert unquote(link[len(prefix):]) == 'Zájem o: Kolo "Author" & spol.'


def test_tel_link():
    assert tel_link("+420 777 000 111") == "tel:+420777000111"


def test_obfuscate():
    out = str(obfuscate("a+b@c.cz"))
    assert "@" not in out and "a+b" not in out
    assert html.unescape(out) == "a+b@c.cz"


def test_markdown_renders_and_escapes_raw_html():
    out = str(markdown("**tučně** a <title>"))
    assert "<strong>tučně</strong>" in out
    assert "&lt;title&gt;" in out


def test_related_items():
    def it(slug, category, status="available"):
        return SimpleNamespace(slug=slug, category=category, status=status)

    current = it("kolo", "sport")
    items = [current, it("lampa", "nabytek"), it("helma", "sport"), it("stul", "nabytek", "sold"),
             it("tv", "elektronika", "reserved"), it("lyze", "sport"), it("zidle", "nabytek")]
    assert [i.slug for i in related_items(items, current)] == ["helma", "lyze", "lampa", "tv"]

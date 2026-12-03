"""Formatting helpers, link builders and HTML rendering."""
from __future__ import annotations

import datetime as dt
import os
from pathlib import Path
from urllib.parse import quote

from jinja2 import Environment, FileSystemLoader, StrictUndefined, select_autoescape
from markdown_it import MarkdownIt
from markupsafe import Markup

NBSP = "\u00a0"
MONTHS = (
    "ledna", "února", "března", "dubna", "května", "června",
    "července", "srpna", "září", "října", "listopadu", "prosince",
)
# CommonMark with raw HTML disabled: "<title>" in a description shows up as text.
_md = MarkdownIt("commonmark", {"html": False})


def format_kc(amount: int) -> str:
    return f"{amount:,}".replace(",", NBSP) + f"{NBSP}Kč"


def price_label(price: int | str) -> str:
    if price == "zdarma":
        return "Zdarma"
    if price == "dohodou":
        return "Cena dohodou"
    return format_kc(price)


def price_kind(price: int | str) -> str:
    """CSS modifier for the price sticker."""
    if price == "zdarma":
        return "free"
    if price == "dohodou":
        return "deal"
    return "kc"


def czech_date(d: dt.date) -> str:
    return f"{d.day}.{NBSP}{MONTHS[d.month - 1]} {d.year}"


def photo_count(n: int) -> str:
    word = "fotka" if n == 1 else "fotky" if 2 <= n <= 4 else "fotek"
    return f"{n}{NBSP}{word}"


def markdown(text: str) -> Markup:
    return Markup(_md.render(text))


def obfuscate(text: str) -> Markup:
    """Encode every character as an HTML entity. Browsers decode it, naive harvesters don't."""
    return Markup("".join(f"&#{ord(c)};" for c in text))


def item_url(site, item) -> str:
    return f"{site.base_url.rstrip('/')}/{item.slug}/"


def whatsapp_link(site, item) -> str:
    message = f"Dobrý den, mám zájem o: {item.title} ({item_url(site, item)})"
    return f"https://wa.me/{site.whatsapp}?text={quote(message, safe='')}"


def mailto_link(site, item) -> str:
    return f"mailto:{site.email}?subject={quote('Zájem o: ' + item.title, safe='')}"


def tel_link(phone: str) -> str:
    return "tel:" + "".join(c for c in phone if c.isdigit() or c == "+")


def related_items(items, current, limit: int = 4):
    """Non-sold items other than `current`, same category first, keeping the given order."""
    pool = [i for i in items if i.status != "sold" and i.slug != current.slug]
    same = [i for i in pool if i.category == current.category]
    other = [i for i in pool if i.category != current.category]
    return (same + other)[:limit]


def make_env(templates_dir: Path, assets: dict[str, str]) -> Environment:
    """`assets` maps a static file name (e.g. "style.css") to its hashed name."""
    env = Environment(
        loader=FileSystemLoader(templates_dir),
        autoescape=select_autoescape(["html"]),
        undefined=StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
    )
    env.filters.update(
        price_label=price_label,
        price_kind=price_kind,
        czech_date=czech_date,
        photo_count=photo_count,
        markdown=markdown,
        obfuscate=obfuscate,
        tel_link=tel_link,
    )
    env.globals.update(
        item_url=item_url,
        whatsapp_link=whatsapp_link,
        mailto_link=mailto_link,
        related_items=related_items,
        asset=lambda name: f"/static/{assets[name]}",
        version=os.environ.get("VERSION", "dev"),
        build_id=os.environ.get("BUILD_ID", "unknown"),
    )
    return env


def render_site(site, items, env: Environment, out_dir: Path) -> None:
    used = [key for key in site.categories if any(i.category == key for i in items)]
    categories = [
        (key, site.categories[key], sum(1 for i in items if i.category == key)) for key in used
    ]
    base_url = site.base_url.rstrip("/")

    def write(rel: str, template: str, **ctx) -> None:
        path = out_dir / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        html = env.get_template(template).render(site=site, items=items, base_url=base_url, **ctx)
        path.write_text(html, encoding="utf-8")

    write("index.html", "index.html", categories=categories, show_chips=len(used) >= 3)
    for item in items:
        write(f"{item.slug}/index.html", "item.html", item=item, url=item_url(site, item))
    write("404.html", "404.html")

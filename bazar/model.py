"""Load and validate site.yaml and items/*/item.yaml."""
from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

STATUSES = ("available", "reserved", "sold")
PRICE_WORDS = ("zdarma", "dohodou")
PHOTO_EXTS = (".jpg", ".jpeg", ".png", ".webp")
SLUG_PATTERN = r"[a-z0-9]+(?:-[a-z0-9]+)*"
FOLDER_RE = re.compile(rf"^\d{{4}}-\d{{2}}-(?P<slug>{SLUG_PATTERN})$")
EXAMPLE_RE = re.compile(rf"^_(?P<slug>{SLUG_PATTERN})$")
# Used as URL paths or as filter tokens in the index page's URL hash.
RESERVED_SLUGS = {"photos", "static"}
RESERVED_CATEGORIES = {"prodane", "bez-prodanych"}

SITE_FIELDS: dict[str, type] = {
    "title": str,
    "intro": str,
    "seller_name": str,
    "email": str,
    "phone": str,
    "whatsapp": str,
    "default_pickup": str,
    "terms": str,
    "hide_sold_by_default": bool,
    "base_url": str,
    "categories": dict,
}
ITEM_REQUIRED = ("title", "category", "status", "price", "condition", "description", "added")
ITEM_OPTIONAL = ("price_new", "quantity", "pickup")


class ValidationError(Exception):
    """Content is invalid. `errors` holds one human-readable line per problem."""

    def __init__(self, errors: list[str]):
        self.errors = errors
        super().__init__("\n".join(errors))


@dataclass(frozen=True)
class Site:
    title: str
    intro: str
    seller_name: str
    email: str
    phone: str
    whatsapp: str
    default_pickup: str
    terms: str
    hide_sold_by_default: bool
    base_url: str
    categories: dict[str, str]


def _read_yaml(path: Path, label: str, errors: list[str]) -> Any:
    try:
        return yaml.safe_load(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        errors.append(f"{label}: file not found")
    except yaml.YAMLError as exc:
        errors.append(f"{label}: invalid YAML: {exc}")
    return None


def load_site(path: Path) -> Site:
    label = path.name
    errors: list[str] = []
    data = _read_yaml(path, label, errors)
    if errors:
        raise ValidationError(errors)
    if not isinstance(data, dict):
        raise ValidationError([f"{label}: expected a mapping of keys"])

    for key in sorted(set(data) - set(SITE_FIELDS)):
        errors.append(f"{label}: unknown key {key!r}")
    for key, typ in SITE_FIELDS.items():
        if key not in data:
            errors.append(f"{label}: missing key {key!r}")
        elif not isinstance(data[key], typ):
            errors.append(f"{label}: {key!r} must be {typ.__name__}")
    if errors:
        raise ValidationError(errors)

    if not data["categories"]:
        errors.append(f"{label}: 'categories' must not be empty")
    for key, name in data["categories"].items():
        if (
            not isinstance(key, str)
            or not re.fullmatch(SLUG_PATTERN, key)
            or key in RESERVED_CATEGORIES
            or not isinstance(name, str)
        ):
            errors.append(
                f"{label}: category {key!r} needs a lowercase key (not "
                f"{', '.join(sorted(RESERVED_CATEGORIES))}) and a text name"
            )
    if data["whatsapp"] and not data["whatsapp"].isdigit():
        errors.append(f"{label}: 'whatsapp' must contain digits only, e.g. 420777123456")
    if errors:
        raise ValidationError(errors)
    return Site(**data)


@dataclass
class Item:
    slug: str
    folder: Path
    title: str
    category: str
    status: str
    price: int | str
    condition: str
    description: str
    added: dt.date
    photo_paths: list[Path]
    price_new: int | None = None
    quantity: int = 1
    pickup: str = ""
    # Filled in by the build with bazar.photos.ProcessedPhoto objects, same order as photo_paths.
    photos: list[Any] = field(default_factory=list)


def _is_text(v: Any) -> bool:
    return isinstance(v, str) and v.strip() != ""


def _is_pos_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool) and v > 0


def _item_label(items_dir: Path, folder: Path) -> str:
    return f"{items_dir.name}/{folder.name}/item.yaml"


def _load_item(folder: Path, items_dir: Path, site: Site, errors: list[str]) -> Item | None:
    label = _item_label(items_dir, folder)
    before = len(errors)

    match = (EXAMPLE_RE if folder.name.startswith("_") else FOLDER_RE).match(folder.name)
    if not match:
        errors.append(
            f"{label}: folder name must look like YYYY-MM-some-slug "
            "(lowercase letters, digits and dashes)"
        )
    elif match["slug"] in RESERVED_SLUGS:
        errors.append(f"{label}: slug {match['slug']!r} is reserved, pick another folder name")

    data = _read_yaml(folder / "item.yaml", label, errors)
    if len(errors) > before and data is None:
        return None
    if not isinstance(data, dict):
        errors.append(f"{label}: expected a mapping of keys")
        return None

    for key in sorted(set(data) - set(ITEM_REQUIRED) - set(ITEM_OPTIONAL)):
        errors.append(f"{label}: unknown key {key!r}")
    for key in ITEM_REQUIRED:
        if key not in data:
            errors.append(f"{label}: missing key {key!r}")

    def check(key: str, ok, message: str) -> None:
        if key in data and not ok(data[key]):
            errors.append(f"{label}: {key!r} {message}")

    check("title", _is_text, "must be non-empty text")
    check("condition", _is_text, "must be non-empty text")
    check("description", _is_text, "must be non-empty text")
    check("pickup", _is_text, "must be non-empty text")
    check(
        "category",
        lambda v: isinstance(v, str) and v in site.categories,
        f"must be one of: {', '.join(site.categories)}",
    )
    check("status", lambda v: v in STATUSES, f"must be one of: {', '.join(STATUSES)}")
    check(
        "price",
        lambda v: _is_pos_int(v) or (isinstance(v, str) and v in PRICE_WORDS),
        "must be a whole number of Kč, 'zdarma' or 'dohodou'",
    )
    check("price_new", _is_pos_int, "must be a whole number of Kč")
    check("quantity", _is_pos_int, "must be a whole number ≥ 1")
    check(
        "added",
        lambda v: isinstance(v, dt.date) and not isinstance(v, dt.datetime),
        "must be a date like 2026-12-03",
    )

    photo_dir = folder / "photos"
    photo_paths = sorted(
        p for p in photo_dir.glob("*") if p.is_file() and p.suffix.lower() in PHOTO_EXTS
    ) if photo_dir.is_dir() else []
    if not photo_paths:
        errors.append(f"{label}: no photos in {folder.name}/photos/ (jpg, png or webp)")

    if len(errors) > before:
        return None
    return Item(
        slug=match["slug"],
        folder=folder,
        title=data["title"].strip(),
        category=data["category"],
        status=data["status"],
        price=data["price"],
        condition=data["condition"].strip(),
        description=data["description"],
        added=data["added"],
        photo_paths=photo_paths,
        price_new=data.get("price_new"),
        quantity=data.get("quantity", 1),
        pickup=data.get("pickup", site.default_pickup).strip(),
    )


def sort_items(items: list[Item]) -> list[Item]:
    """Available, then reserved, then sold. Newest first within each group."""
    return sorted(items, key=lambda i: (STATUSES.index(i.status), -i.added.toordinal(), i.slug))


def load_items(items_dir: Path, site: Site, include_examples: bool = False) -> list[Item]:
    errors: list[str] = []
    items: list[Item] = []
    seen: dict[str, str] = {}
    folders = sorted(
        p
        for p in items_dir.iterdir()
        if p.is_dir()
        and not p.name.startswith(".")
        and (include_examples or not p.name.startswith("_"))
    )
    for folder in folders:
        item = _load_item(folder, items_dir, site, errors)
        if item is None:
            continue
        if item.slug in seen:
            errors.append(
                f"{_item_label(items_dir, folder)}: slug {item.slug!r} is already used by {seen[item.slug]}"
            )
            continue
        seen[item.slug] = folder.name
        items.append(item)
    if errors:
        raise ValidationError(errors)
    return sort_items(items)

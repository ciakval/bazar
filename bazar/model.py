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

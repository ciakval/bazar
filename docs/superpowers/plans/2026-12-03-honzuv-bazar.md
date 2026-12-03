# Honzův bazar Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a static Czech garage-sale site (`https://bazar.remesh.cz`) from YAML and photo folders in git, and deploy it to Bombur.

**Architecture:** A small Python package `bazar` loads and validates `site.yaml` and `items/*/item.yaml` (`model.py`), turns original photos into metadata-free WebP and JPEG files (`photos.py`), and renders Jinja2 templates into `public/` (`render.py`). `build.py` orchestrates the steps and provides the CLI. A two-stage Docker image runs the build and serves `public/` with Caddy on port 8080. GitHub Actions tests, builds and pushes the image to GHCR, and deploys it through `ciakval/bombur-deploy`.

**Tech Stack:** Python 3.13, uv, Jinja2, PyYAML, Pillow, markdown-it-py, pytest, plain CSS and JS, Caddy 2 (alpine), Docker Compose, GitHub Actions.

**Spec:** `docs/superpowers/specs/2026-12-03-honzuv-bazar-design.md`. Read it first.

---

## File structure

```
pyproject.toml, uv.lock, .python-version   project + pinned deps (Python 3.13)
Makefile                                   build / serve / demo / test / clean
bazar/__init__.py                          empty package marker
bazar/model.py                             Site/Item dataclasses, YAML loading, validation, sorting
bazar/photos.py                            photo cleaning (EXIF/GPS/ICC strip), resizing, cache
bazar/render.py                            formatting filters, link builders, related items, Jinja env, page rendering
bazar/build.py                             orchestration + CLI (python -m bazar.build)
templates/base.html, index.html, item.html, 404.html
templates/_card.html, _contact.html, _seller.html   partials
static/style.css, static/app.js
tests/conftest.py                          fixture content builder (site.yaml, items, photos)
tests/test_model.py, test_photos.py, test_render.py, test_build.py, test_css.py
Dockerfile, Caddyfile, .dockerignore, compose.yaml, .env.example
.github/workflows/deploy.yml
CLAUDE.md, DEPLOYMENT.md
```

Already in the repo, so leave these as they are: `site.yaml`, `items/README.md`, `items/_priklad-kolo/`, `items/_priklad-monitor/`, `.gitignore` (has `.superpowers/`), `share/` (untracked; leave it alone).

---

### Task 1: Project skeleton

**Files:**
- Create: `pyproject.toml`, `.python-version`, `Makefile`, `bazar/__init__.py`, `tests/__init__.py`, `tests/test_smoke.py`
- Modify: `.gitignore`

- [ ] **Step 1: Create a branch**

```bash
cd /home/ciakval/GIT/bazar
git switch -c implement-site
```

- [ ] **Step 2: Write `pyproject.toml`**

```toml
[project]
name = "bazar"
version = "0.1.0"
description = "Honzův bazar: static garage-sale site generator"
requires-python = ">=3.13"
dependencies = [
    "jinja2>=3.1.6",
    "markdown-it-py>=4.0",
    "pillow>=12.0",
    "pyyaml>=6.0.2",
]

[dependency-groups]
dev = ["pytest>=9.0"]

[tool.pytest.ini_options]
testpaths = ["tests"]

[tool.uv]
package = false
```

- [ ] **Step 3: Write `.python-version`**

```
3.13
```

- [ ] **Step 4: Write `Makefile`** (recipe lines must start with a TAB)

```makefile
.PHONY: build demo serve test clean

build:
	uv run python -m bazar.build

demo:
	uv run python -m bazar.build --examples

serve:
	uv run python -m http.server 8000 --directory public

test:
	uv run pytest

clean:
	rm -rf public .cache
```

- [ ] **Step 5: Extend `.gitignore`** so it contains exactly:

```
.superpowers/
public/
.cache/
.venv/
__pycache__/
.pytest_cache/
.env
```

- [ ] **Step 6: Create empty `bazar/__init__.py` and `tests/__init__.py`, plus a smoke test `tests/test_smoke.py`**

```python
import bazar


def test_package_imports():
    assert bazar is not None
```

- [ ] **Step 7: Lock, sync and run**

Run: `uv lock && uv sync && uv run pytest -q`
Expected: uv downloads Python 3.13 if needed, creates `uv.lock`, and pytest prints `1 passed`.

- [ ] **Step 8: Commit**

```bash
git add pyproject.toml uv.lock .python-version Makefile .gitignore bazar/__init__.py tests/__init__.py tests/test_smoke.py
git commit -m "Add Python project skeleton"
```

---

### Task 2: Test fixtures and site loading

**Files:**
- Create: `tests/conftest.py`, `bazar/model.py`, `tests/test_model.py`

- [ ] **Step 1: Write `tests/conftest.py`.** It builds a throw-away content root: `site.yaml`, `items/`, and real JPEG photos.

```python
from __future__ import annotations

import datetime as dt
from pathlib import Path

import pytest
import yaml
from PIL import Image

SITE = {
    "title": "Testovací bazar",
    "intro": "Prodávám věci, které už nepotřebuju.",
    "seller_name": "Test Prodejce",
    "email": "test+bazar@example.com",
    "phone": "+420 777 000 111",
    "whatsapp": "420777000111",
    "default_pickup": "Praha",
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
            yaml.safe_dump(data, allow_unicode=True), encoding="utf-8"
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
```

- [ ] **Step 2: Write the failing site tests in `tests/test_model.py`**

```python
import pytest

from bazar.model import ValidationError, load_site


def site_errors(content) -> list[str]:
    with pytest.raises(ValidationError) as exc:
        load_site(content.root / "site.yaml")
    return exc.value.errors


class TestSite:
    def test_valid_site_loads(self, content):
        site = load_site(content.root / "site.yaml")
        assert site.title == "Testovací bazar"
        assert site.categories == {"nabytek": "Nábytek", "elektronika": "Elektronika", "sport": "Sport"}
        assert site.hide_sold_by_default is True

    def test_phone_and_whatsapp_may_be_empty(self, content):
        content.write_site(phone="", whatsapp="")
        site = load_site(content.root / "site.yaml")
        assert site.phone == "" and site.whatsapp == ""

    def test_missing_key(self, content):
        content.write_site(email=None)
        assert "site.yaml: missing key 'email'" in site_errors(content)

    def test_unknown_key(self, content):
        content.write_site(colour="red")
        assert "site.yaml: unknown key 'colour'" in site_errors(content)

    def test_wrong_type(self, content):
        content.write_site(hide_sold_by_default="yes")
        assert "site.yaml: 'hide_sold_by_default' must be bool" in site_errors(content)

    def test_whatsapp_digits_only(self, content):
        content.write_site(whatsapp="+420 777")
        assert any("'whatsapp' must contain digits only" in e for e in site_errors(content))

    def test_reserved_category_key(self, content):
        content.write_site(categories={"prodane": "Prodané"})
        assert any("category 'prodane'" in e for e in site_errors(content))

    def test_invalid_yaml(self, content):
        (content.root / "site.yaml").write_text("title: [unclosed", encoding="utf-8")
        assert any(e.startswith("site.yaml: invalid YAML") for e in site_errors(content))
```

- [ ] **Step 3: Run the tests to verify they fail**

Run: `uv run pytest tests/test_model.py -q`
Expected: FAIL with `ModuleNotFoundError: No module named 'bazar.model'`.

- [ ] **Step 4: Write `bazar/model.py`**, containing the site part and the shared helpers. Task 3 adds items.

```python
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
```

- [ ] **Step 5: Run the tests to verify they pass**

Run: `uv run pytest tests/test_model.py -q`
Expected: `8 passed`.

- [ ] **Step 6: Commit**

```bash
git add tests/conftest.py tests/test_model.py bazar/model.py
git commit -m "Load and validate site.yaml"
```

---

### Task 3: Item loading, validation and sorting

**Files:**
- Modify: `bazar/model.py` (append)
- Modify: `tests/test_model.py` (append)

- [ ] **Step 1: Append the failing item tests to `tests/test_model.py`**

```python
import datetime as dt

from bazar.model import load_items


def load(content, **kwargs):
    site = load_site(content.root / "site.yaml")
    return load_items(content.items, site, **kwargs)


def item_errors(content) -> list[str]:
    with pytest.raises(ValidationError) as exc:
        load(content)
    return exc.value.errors


class TestItems:
    def test_valid_item(self, content):
        content.add_item("2026-12-kolo-author", photos=3, price_new=9000)
        [item] = load(content)
        assert item.slug == "kolo-author"
        assert item.title == "Kolo"
        assert item.price == 3500 and item.price_new == 9000
        assert item.added == dt.date(2026, 12, 1)
        assert [p.name for p in item.photo_paths] == ["01.jpg", "02.jpg", "03.jpg"]

    def test_defaults(self, content):
        content.add_item("2026-12-kolo")
        [item] = load(content)
        assert item.quantity == 1
        assert item.pickup == "Praha"
        assert item.price_new is None

    def test_price_words(self, content):
        content.add_item("2026-12-a", price="zdarma")
        content.add_item("2026-12-b", price="dohodou")
        assert {i.price for i in load(content)} == {"zdarma", "dohodou"}

    def test_underscore_folders_skipped(self, content):
        content.add_item("_priklad-kolo", title="Example")
        assert load(content) == []

    def test_examples_included_on_request(self, content):
        content.add_item("_priklad-kolo", title="Example")
        [item] = load(content, include_examples=True)
        assert item.slug == "priklad-kolo"

    def test_no_items_is_fine(self, content):
        assert load(content) == []

    @pytest.mark.parametrize(
        "overrides, expected",
        [
            ({"title": None}, "missing key 'title'"),
            ({"colour": "red"}, "unknown key 'colour'"),
            ({"status": "sol"}, "'status' must be one of: available, reserved, sold"),
            ({"price": -5}, "'price' must be a whole number of Kč, 'zdarma' or 'dohodou'"),
            ({"price": "levně"}, "'price' must be a whole number of Kč"),
            ({"price": True}, "'price' must be a whole number of Kč"),
            ({"price": 99.5}, "'price' must be a whole number of Kč"),
            ({"category": "auta"}, "'category' must be one of: nabytek, elektronika, sport"),
            ({"category": ["sport"]}, "'category' must be one of"),
            ({"added": "3. 12. 2026"}, "'added' must be a date like 2026-12-03"),
            ({"quantity": 0}, "'quantity' must be a whole number ≥ 1"),
            ({"price_new": "hodně"}, "'price_new' must be a whole number of Kč"),
            ({"title": "  "}, "'title' must be non-empty text"),
            ({"pickup": ""}, "'pickup' must be non-empty text"),
        ],
    )
    def test_invalid_item(self, content, overrides, expected):
        content.add_item("2026-12-kolo", **overrides)
        errors = item_errors(content)
        assert any(expected in e for e in errors), errors
        assert all(e.startswith("items/2026-12-kolo/item.yaml: ") for e in errors), errors

    def test_no_photos(self, content):
        content.add_item("2026-12-kolo", photos=0)
        assert any("no photos in 2026-12-kolo/photos/" in e for e in item_errors(content))

    @pytest.mark.parametrize("folder", ["kolo-bez-data", "2026-12-Kolo", "2026-12-kolo_author", "2026-1-kolo"])
    def test_bad_folder_name(self, content, folder):
        content.add_item(folder)
        assert any("folder name must look like YYYY-MM-some-slug" in e for e in item_errors(content))

    def test_duplicate_slug(self, content):
        content.add_item("2026-11-kolo")
        content.add_item("2026-12-kolo")
        assert "items/2026-12-kolo/item.yaml: slug 'kolo' is already used by 2026-11-kolo" in item_errors(content)

    def test_reserved_slug(self, content):
        content.add_item("2026-12-photos")
        assert any("slug 'photos' is reserved" in e for e in item_errors(content))

    def test_invalid_yaml(self, content):
        d = content.add_item("2026-12-kolo")
        (d / "item.yaml").write_text("title: [unclosed", encoding="utf-8")
        assert any("items/2026-12-kolo/item.yaml: invalid YAML" in e for e in item_errors(content))

    def test_all_errors_collected(self, content):
        content.add_item("2026-12-a", status="sol")
        content.add_item("2026-12-b", category="auta")
        errors = item_errors(content)
        assert any(e.startswith("items/2026-12-a/") for e in errors)
        assert any(e.startswith("items/2026-12-b/") for e in errors)

    def test_sort_order(self, content):
        content.add_item("2026-11-stara", added=dt.date(2026, 11, 1))
        content.add_item("2026-12-nova", added=dt.date(2026, 12, 2))
        content.add_item("2026-12-rezervovana", status="reserved", added=dt.date(2026, 12, 3))
        content.add_item("2026-12-prodana", status="sold", added=dt.date(2026, 12, 4))
        assert [i.slug for i in load(content)] == ["nova", "stara", "rezervovana", "prodana"]
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `uv run pytest tests/test_model.py -q`
Expected: FAIL with `ImportError: cannot import name 'load_items'`.

- [ ] **Step 3: Append the item code to `bazar/model.py`**

```python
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
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `uv run pytest tests/test_model.py -q`
Expected: all pass (`41 passed` or similar, with no failures).

- [ ] **Step 5: Check that the repo's example items validate**

Run: `uv run python -c "from pathlib import Path; from bazar.model import *; s=load_site(Path('site.yaml')); print([i.slug for i in load_items(Path('items'), s, include_examples=True)])"`
Expected: `['priklad-kolo', 'priklad-monitor']`.

- [ ] **Step 6: Commit**

```bash
git add bazar/model.py tests/test_model.py
git commit -m "Load, validate and sort items"
```

---

### Task 4: Photo pipeline

**Files:**
- Create: `bazar/photos.py`, `tests/test_photos.py`

- [ ] **Step 1: Write the failing tests in `tests/test_photos.py`**

```python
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
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `uv run pytest tests/test_photos.py -q`
Expected: FAIL with `ModuleNotFoundError: No module named 'bazar.photos'`.

- [ ] **Step 3: Write `bazar/photos.py`**

```python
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
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `uv run pytest tests/test_photos.py -q`
Expected: `7 passed`. If `jpeg_with_gps_and_rotation`'s own assert fails, Pillow did not write the GPS IFD. In that case build the EXIF with `exif[ExifTags.IFD.GPSInfo] = {1: "N", 2: (50.0, 4.0, 30.0)}` instead and re-run. Don't remove the assert.

- [ ] **Step 5: Commit**

```bash
git add bazar/photos.py tests/test_photos.py
git commit -m "Photo pipeline: orientation, metadata stripping, WebP variants, OG JPEG"
```

---

### Task 5: Formatting and link helpers

**Files:**
- Create: `bazar/render.py` (helpers only; Task 6 adds rendering)
- Create: `tests/test_render.py`

- [ ] **Step 1: Write the failing tests in `tests/test_render.py`**

```python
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

NBSP = " "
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
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `uv run pytest tests/test_render.py -q`
Expected: FAIL with `ModuleNotFoundError: No module named 'bazar.render'`.

- [ ] **Step 3: Write `bazar/render.py`**

```python
"""Formatting helpers, link builders and HTML rendering."""
from __future__ import annotations

import datetime as dt
from urllib.parse import quote

from markdown_it import MarkdownIt
from markupsafe import Markup

NBSP = " "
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
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `uv run pytest tests/test_render.py -q`
Expected: `11 passed`.

- [ ] **Step 5: Commit**

```bash
git add bazar/render.py tests/test_render.py
git commit -m "Add formatting and link helpers"
```

---

### Task 6: Templates, page rendering and the build CLI

**Files:**
- Modify: `bazar/render.py` (append `make_env`, `render_site`)
- Create: `bazar/build.py`, `templates/base.html`, `templates/index.html`, `templates/item.html`, `templates/404.html`, `templates/_card.html`, `templates/_contact.html`, `templates/_seller.html`
- Create: `static/style.css`, `static/app.js` as empty placeholders. Task 7 fills them, and the build needs them to exist now.
- Create: `tests/test_build.py`

- [ ] **Step 1: Write the failing tests in `tests/test_build.py`**

```python
import datetime as dt
import html
import re
import shutil
from pathlib import Path

import pytest

from bazar.build import REPO_ROOT, build, main

NBSP = " "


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
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `uv run pytest tests/test_build.py -q`
Expected: FAIL with `ModuleNotFoundError: No module named 'bazar.build'`.

- [ ] **Step 3: Append rendering to `bazar/render.py`.** Add these imports at the top of the file, below the existing imports:

```python
import os
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined, select_autoescape
```

Then append at the end of the file:

```python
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
```

- [ ] **Step 4: Write `bazar/build.py`**

```python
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
```

- [ ] **Step 5: Create `static/style.css` and `static/app.js` as empty files**

Run: `mkdir -p static templates && touch static/style.css static/app.js`

- [ ] **Step 6: Write `templates/base.html`**

```html
<!DOCTYPE html>
<html lang="cs" class="no-js">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{% block title %}{{ site.title }}{% endblock %}</title>
<meta name="description" content="{% block description %}{{ site.intro|truncate(160) }}{% endblock %}">
{% block meta %}{% endblock %}
<link rel="stylesheet" href="{{ asset('style.css') }}">
<script>document.documentElement.className = "js";</script>
<script src="{{ asset('app.js') }}" defer></script>
</head>
<body class="{% block body_class %}{% endblock %}">
{% block body %}{% endblock %}
<footer class="site-footer">
  <p>{{ site.title }}. Věci jsou použité a bez záruky.</p>
</footer>
<!-- {{ site.title }} {{ version }} ({{ build_id }}) -->
</body>
</html>
```

- [ ] **Step 7: Write `templates/_card.html`**

```html
{% set cover = item.photos[0] %}
<li class="card status-{{ item.status }}" data-slug="{{ item.slug }}" data-category="{{ item.category }}" data-status="{{ item.status }}">
  <a href="/{{ item.slug }}/">
    <div class="card-photo">
      <img src="/photos/{{ cover.smallest.name }}"
           srcset="{% for v in cover.variants[:2] %}/photos/{{ v.name }} {{ v.width }}w{% if not loop.last %}, {% endif %}{% endfor %}"
           sizes="(min-width: 60rem) 25vw, 50vw"
           width="{{ cover.smallest.width }}" height="{{ cover.smallest.height }}"
           alt="{{ item.title }}" loading="lazy">
      <span class="photo-count">{{ item.photos|length|photo_count }}</span>
      {% if item.status == "sold" %}
      <span class="sticker sticker-sold">Prodáno</span>
      {% else %}
      <span class="sticker sticker-{{ item.price|price_kind }}">{{ item.price|price_label }}</span>
      {% endif %}
      {% if item.status == "reserved" %}<span class="tape">Rezervováno</span>{% endif %}
    </div>
    <h2 class="card-title">{{ item.title }}</h2>
    <p class="card-condition">{{ item.condition }}</p>
  </a>
</li>
```

- [ ] **Step 8: Write `templates/index.html`**

```html
{% extends "base.html" %}
{% block meta %}
<link rel="canonical" href="{{ base_url }}/">
<meta property="og:type" content="website">
<meta property="og:title" content="{{ site.title }}">
<meta property="og:description" content="{{ site.intro|truncate(160) }}">
<meta property="og:url" content="{{ base_url }}/">
<meta property="og:locale" content="cs_CZ">
{% if items %}
<meta property="og:image" content="{{ base_url }}/photos/{{ items[0].photos[0].og.name }}">
{% endif %}
{% endblock %}
{% block body_class %}page-index{% endblock %}
{% block body %}
<header class="site-header">
  <h1>{{ site.title }}</h1>
  <div class="intro">{{ site.intro|markdown }}</div>
</header>
<main>
  {% if show_chips %}
  <nav class="chips" aria-label="Kategorie">
    <button type="button" class="chip" data-filter="" aria-pressed="true">Vše <span class="count">{{ items|length }}</span></button>
    {% for key, name, count in categories %}
    <button type="button" class="chip" data-filter="{{ key }}" aria-pressed="false">{{ name }} <span class="count">{{ count }}</span></button>
    {% endfor %}
  </nav>
  {% endif %}
  {% if items %}
  <ul class="grid">
    {% for item in items %}{% include "_card.html" %}{% endfor %}
  </ul>
  <p class="empty" hidden>V této kategorii teď nic není. <button type="button" class="link" data-action="show-all">Zobrazit vše</button></p>
  <p class="sold-toggle" hidden data-hide-default="{{ 'true' if site.hide_sold_by_default else 'false' }}"><span class="sold-text"></span> <button type="button" class="link" data-action="toggle-sold"></button></p>
  {% else %}
  <p class="empty-site">Momentálně tu nic není. Zkuste se podívat později.</p>
  {% endif %}
</main>
{% endblock %}
```

- [ ] **Step 9: Write `templates/_contact.html`.** It is included only for items that are not sold.

```html
<section class="contact">
  {% if item.status == "reserved" %}
  <p>Věc je rezervovaná, ale rezervace občas sejdou. Napište, pokud chcete být náhradník.</p>
  {% endif %}
  <div class="buttons">
    {% if site.whatsapp %}
    <a class="btn btn-primary" href="{{ whatsapp_link(site, item) }}" rel="noopener">{{ "Napsat jako náhradník (WhatsApp)" if item.status == "reserved" else "Napsat na WhatsApp" }}</a>
    {% endif %}
    <a class="btn {{ 'btn-secondary' if site.whatsapp else 'btn-primary' }}" href="{{ mailto_link(site, item)|obfuscate }}">{{ "Napsat jako náhradník (e-mail)" if item.status == "reserved" else "Napsat e-mail" }}</a>
  </div>
</section>
```

- [ ] **Step 10: Write `templates/_seller.html`**

```html
<section class="seller">
  <p>Prodává {{ site.seller_name }}.{% if site.whatsapp %} Nejradši se domlouvám přes WhatsApp.{% endif %}</p>
  <p>E-mail: <span class="email">{{ site.email|obfuscate }}</span> <button type="button" class="link copy" hidden>Kopírovat</button></p>
  {% if site.phone %}
  <p>Telefon: <a href="{{ site.phone|tel_link }}">{{ site.phone }}</a></p>
  {% endif %}
</section>
```

- [ ] **Step 11: Write `templates/item.html`**

```html
{% extends "base.html" %}
{% block title %}{{ item.title }} – {{ site.title }}{% endblock %}
{% block description %}{{ item.price|price_label }}, {{ item.condition }}{% endblock %}
{% block meta %}
<link rel="canonical" href="{{ url }}">
<meta property="og:type" content="website">
<meta property="og:title" content="{{ item.title }}">
<meta property="og:description" content="{{ 'Prodáno' if item.status == 'sold' else item.price|price_label }}, {{ item.condition }}">
<meta property="og:url" content="{{ url }}">
<meta property="og:locale" content="cs_CZ">
<meta property="og:image" content="{{ base_url }}/photos/{{ item.photos[0].og.name }}">
<meta property="og:image:width" content="{{ item.photos[0].og.width }}">
<meta property="og:image:height" content="{{ item.photos[0].og.height }}">
<meta name="twitter:card" content="summary_large_image">
{% endblock %}
{% block body_class %}page-item status-{{ item.status }}{% endblock %}
{% block body %}
<main class="item">
  <div class="gallery">
    <div class="gallery-track" tabindex="0" aria-label="Fotky: {{ item.photos|length|photo_count }}">
      {% for photo in item.photos %}
      <a class="gallery-slide" href="/photos/{{ photo.largest.name }}">
        <img src="/photos/{{ photo.variants[1].name if photo.variants|length > 1 else photo.smallest.name }}"
             srcset="{% for v in photo.variants %}/photos/{{ v.name }} {{ v.width }}w{% if not loop.last %}, {% endif %}{% endfor %}"
             sizes="(min-width: 60rem) 60rem, 100vw"
             width="{{ photo.largest.width }}" height="{{ photo.largest.height }}"
             alt="{{ item.title }}, foto {{ loop.index }}"{% if not loop.first %} loading="lazy"{% endif %}>
      </a>
      {% endfor %}
    </div>
    {% if item.photos|length > 1 %}
    <div class="gallery-controls">
      <button type="button" class="gallery-prev" aria-label="Předchozí fotka">‹</button>
      <p class="gallery-counter"><span class="gallery-current">1</span> / {{ item.photos|length }}</p>
      <button type="button" class="gallery-next" aria-label="Další fotka">›</button>
    </div>
    {% endif %}
  </div>
  <div class="item-body">
    <a class="back" href="/">Zpět na nabídku</a>
    <h1>{{ item.title }}</h1>
    {% if item.status == "sold" %}
    <p class="status status-sold">Prodáno</p>
    {% else %}
    <p class="price">{{ item.price|price_label }}</p>
    {% if item.price_new %}<p class="price-new">nové stálo {{ item.price_new|price_label }}</p>{% endif %}
    {% if item.status == "reserved" %}<p class="status status-reserved">Rezervováno</p>{% endif %}
    {% endif %}
    <dl class="facts">
      <dt>Stav</dt><dd>{{ item.condition }}</dd>
      {% if item.quantity > 1 %}<dt>Počet</dt><dd>{{ item.quantity }} ks</dd>{% endif %}
      <dt>Vyzvednutí</dt><dd>{{ item.pickup }}</dd>
      <dt>Přidáno</dt><dd>{{ item.added|czech_date }}</dd>
    </dl>
    <div class="description">{{ item.description|markdown }}</div>
    {% if item.status != "sold" %}{% include "_contact.html" %}{% endif %}
    {% include "_seller.html" %}
    {% set others = related_items(items, item) %}
    {% if others %}
    <section class="related">
      <h2>Další věci</h2>
      <ul class="grid grid-small">
        {% for item in others %}{% include "_card.html" %}{% endfor %}
      </ul>
    </section>
    {% endif %}
  </div>
</main>
{% if item.status != "sold" %}
<div class="sticky-bar">
  <span class="sticky-price">{{ item.price|price_label }}</span>
  <a class="btn {{ 'btn-secondary' if site.whatsapp else 'btn-primary' }}" href="{{ mailto_link(site, item)|obfuscate }}">E-mail</a>
  {% if site.whatsapp %}<a class="btn btn-primary" href="{{ whatsapp_link(site, item) }}" rel="noopener">WhatsApp</a>{% endif %}
</div>
{% endif %}
{% endblock %}
```

- [ ] **Step 12: Write `templates/404.html`**

```html
{% extends "base.html" %}
{% block title %}Stránka nenalezena – {{ site.title }}{% endblock %}
{% block body_class %}page-404{% endblock %}
{% block body %}
<main class="notfound">
  <h1>Tahle stránka tu není</h1>
  <p>Věc už možná zmizela z nabídky. <a href="/">Zpět na nabídku</a></p>
</main>
{% endblock %}
```

- [ ] **Step 13: Run all tests**

Run: `uv run pytest -q`
Expected: all pass. Typical problems:
- `StrictUndefined` errors mean a template uses a name that isn't in the context. Pass it from `render_site`; don't loosen `StrictUndefined`.
- If `test_related_section` picks up the main card, check that the related `<section>` comes after the item body.

- [ ] **Step 14: Build the examples and look at the HTML**

Run: `make demo && ls public public/priklad-kolo && grep -c 'data-slug' public/index.html`
Expected: `index.html`, `404.html`, `photos/`, `static/`, `priklad-kolo/`, `priklad-monitor/`; the count is `2`.

- [ ] **Step 15: Commit**

```bash
git add bazar templates static tests/test_build.py
git commit -m "Render index, item and 404 pages; add build CLI"
```

---

### Task 7: Styles and behaviour

**Files:**
- Modify: `static/style.css`, `static/app.js`
- Create: `tests/test_css.py`

- [ ] **Step 1: Write the failing contrast test `tests/test_css.py`**

```python
import re

from bazar.build import STATIC_DIR


def css_vars() -> dict[str, str]:
    css = (STATIC_DIR / "style.css").read_text(encoding="utf-8")
    root = re.search(r":root\s*{([^}]*)}", css).group(1)
    return dict(re.findall(r"--([\w-]+):\s*(#[0-9A-Fa-f]{6})", root))


def luminance(hex_color: str) -> float:
    def channel(c: int) -> float:
        c = c / 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = (int(hex_color[i:i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b)


def contrast(a: str, b: str) -> float:
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def test_text_colour_pairs_meet_wcag_aa():
    v = css_vars()
    pairs = [("ink", "paper"), ("muted", "paper"), ("paper", "ink"),
             ("ink", "sticker-kc"), ("ink", "sticker-free"), ("ink", "sticker-deal"),
             ("ink", "sticker-sold"), ("ink", "tape")]
    for fg, bg in pairs:
        assert contrast(v[fg], v[bg]) >= 4.5, f"{fg} on {bg}: {contrast(v[fg], v[bg]):.2f}"
```

- [ ] **Step 2: Run it to verify it fails**

Run: `uv run pytest tests/test_css.py -q`
Expected: FAIL with `AttributeError: 'NoneType' object has no attribute 'group'`, because the CSS file is empty.

- [ ] **Step 3: Write `static/style.css`**

```css
/* Honzův bazar: flea-market price stickers. The sticker is the only loud element. */
:root {
  --paper: #FAFAF7;
  --ink: #1F2933;
  --muted: #5F6873;
  --line: #E3E3DE;
  --sticker-kc: #FF8A2B;
  --sticker-free: #34C26E;
  --sticker-deal: #7FA8FF;
  --sticker-sold: #C9CDD2;
  --tape: #FFD43B;
  --focus: #2563EB;
}

*, *::before, *::after { box-sizing: border-box; }
html { -webkit-text-size-adjust: 100%; }
body {
  margin: 0;
  background: var(--paper);
  color: var(--ink);
  font: 1rem/1.55 system-ui, -apple-system, "Segoe UI", Roboto, "Noto Sans", sans-serif;
}
img { display: block; max-width: 100%; height: auto; }
a { color: inherit; }
:focus-visible { outline: 3px solid var(--focus); outline-offset: 2px; }
[hidden] { display: none !important; }

.site-header, main, .site-footer { max-width: 72rem; margin: 0 auto; padding: 0 1rem; }

/* Header */
.site-header { padding-top: 1.75rem; }
.site-header h1 {
  margin: 0;
  font-size: clamp(2rem, 7vw, 3.25rem);
  font-weight: 800;
  line-height: 1.05;
  letter-spacing: -0.025em;
}
.intro { max-width: 40rem; color: var(--muted); }
.intro p { margin: 0.5rem 0 0; }

/* Category chips (JS only) */
.chips { display: flex; gap: 0.4rem; overflow-x: auto; padding: 1rem 0 0.5rem; scrollbar-width: none; }
.no-js .chips { display: none; }
.chip {
  font: inherit;
  font-size: 0.875rem;
  white-space: nowrap;
  padding: 0.2rem 0.8rem;
  border: 1.5px solid var(--ink);
  border-radius: 999px;
  background: transparent;
  color: var(--ink);
  cursor: pointer;
}
.chip[aria-pressed="true"] { background: var(--ink); color: var(--paper); }
.chip .count { margin-left: 0.15rem; opacity: 0.7; }

/* Card grid */
.grid {
  list-style: none;
  margin: 0;
  padding: 1rem 0 1.5rem;
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 1.75rem 0.9rem;
}
@media (min-width: 40rem) { .grid { grid-template-columns: repeat(3, minmax(0, 1fr)); } }
@media (min-width: 60rem) { .grid { grid-template-columns: repeat(4, minmax(0, 1fr)); } }
.card a { display: block; text-decoration: none; }
.card-photo { position: relative; }
.card-photo img {
  width: 100%;
  aspect-ratio: 4 / 3;
  object-fit: cover;
  border-radius: 6px;
  background: var(--line);
}
.photo-count {
  position: absolute;
  left: 0.4rem;
  bottom: 0.4rem;
  padding: 0 0.4rem;
  border-radius: 4px;
  background: rgb(0 0 0 / 0.62);
  color: #fff;
  font-size: 0.75rem;
}
.sticker {
  position: absolute;
  top: -0.7rem;
  right: -0.45rem;
  width: 4.3rem;
  height: 4.3rem;
  display: grid;
  place-items: center;
  padding: 0.35rem;
  border-radius: 50%;
  color: var(--ink);
  font-weight: 800;
  font-size: 0.8rem;
  line-height: 1.05;
  text-align: center;
  transform: rotate(-8deg);
  box-shadow: 0 1px 0 rgb(0 0 0 / 0.18);
}
.sticker-kc { background: var(--sticker-kc); }
.sticker-free { background: var(--sticker-free); }
.sticker-deal { background: var(--sticker-deal); }
.sticker-sold { background: var(--sticker-sold); }
.tape {
  position: absolute;
  left: -0.3rem;
  top: 42%;
  padding: 0.1rem 0.7rem;
  background: var(--tape);
  color: var(--ink);
  font-size: 0.8rem;
  font-weight: 700;
  transform: rotate(-3deg);
}
.card-title { margin: 0.55rem 0 0; font-size: 1rem; line-height: 1.25; }
.card-condition { margin: 0.1rem 0 0; color: var(--muted); font-size: 0.85rem; }
.card.status-sold .card-photo img { filter: grayscale(1); opacity: 0.55; }
.card.status-sold .card-title { color: var(--muted); }

/* Index notices */
button.link {
  font: inherit;
  padding: 0;
  border: 0;
  background: none;
  color: var(--ink);
  text-decoration: underline;
  cursor: pointer;
}
.sold-toggle, .empty, .empty-site {
  margin: 0 0 2rem;
  padding: 0.75rem 1rem;
  border: 1.5px dashed var(--line);
  border-radius: 6px;
  color: var(--muted);
  text-align: center;
}

/* Item page */
.page-item main { max-width: 60rem; padding: 0; }
.gallery-track {
  display: flex;
  overflow-x: auto;
  scroll-snap-type: x mandatory;
  scrollbar-width: none;
  background: #EDEDE8;
}
.gallery-track::-webkit-scrollbar { display: none; }
.gallery-slide { flex: 0 0 100%; display: grid; place-items: center; scroll-snap-align: start; }
.gallery-slide img { width: auto; max-height: 75vh; object-fit: contain; }
.gallery-controls { display: flex; align-items: center; justify-content: center; gap: 1rem; padding: 0.4rem 0; }
.gallery-controls button {
  width: 2.5rem;
  height: 2.5rem;
  border: 1.5px solid var(--ink);
  border-radius: 50%;
  background: var(--paper);
  color: var(--ink);
  font: inherit;
  font-size: 1.5rem;
  line-height: 1;
  cursor: pointer;
}
.no-js .gallery-controls button { display: none; }
.gallery-counter { min-width: 4rem; margin: 0; color: var(--muted); font-size: 0.875rem; text-align: center; }
.item-body { max-width: 40rem; padding: 0.5rem 1rem 6rem; }
.back { color: var(--muted); font-size: 0.9rem; }
.item-body h1 {
  margin: 0.5rem 0 0.25rem;
  font-size: clamp(1.5rem, 5vw, 2.2rem);
  line-height: 1.15;
  letter-spacing: -0.01em;
}
.price { margin: 0; font-size: 1.6rem; font-weight: 800; }
.price-new { margin: 0; color: var(--muted); font-size: 0.9rem; }
.status { display: inline-block; margin: 0.5rem 0 0; padding: 0.15rem 0.6rem; border-radius: 4px; font-weight: 700; }
.status-reserved { background: var(--tape); }
.status-sold { background: var(--sticker-sold); }
.facts { display: grid; grid-template-columns: auto 1fr; gap: 0.2rem 1rem; margin: 1rem 0; }
.facts dt { color: var(--muted); }
.facts dd { margin: 0; }
.description { max-width: 65ch; }
.contact, .seller { margin-top: 1.25rem; padding-top: 1rem; border-top: 1px solid var(--line); }
.contact p { margin: 0 0 0.75rem; }
.seller { color: var(--muted); font-size: 0.95rem; }
.seller p { margin: 0.25rem 0; }
.buttons { display: flex; flex-wrap: wrap; gap: 0.5rem; }
.btn {
  display: inline-block;
  padding: 0.6rem 1rem;
  border: 1.5px solid var(--ink);
  border-radius: 8px;
  font-weight: 600;
  text-decoration: none;
}
.btn-primary { background: var(--ink); color: var(--paper); }
.btn-secondary { background: var(--paper); color: var(--ink); }
.related { margin-top: 2rem; }
.related h2 { margin: 0; font-size: 1.1rem; }
.grid-small { grid-template-columns: repeat(2, minmax(0, 1fr)); }
.sticky-bar {
  position: fixed;
  left: 0;
  right: 0;
  bottom: 0;
  display: flex;
  align-items: center;
  gap: 0.5rem;
  padding: 0.6rem 1rem calc(0.6rem + env(safe-area-inset-bottom));
  border-top: 1px solid var(--line);
  background: #fff;
}
.sticky-price { margin-right: auto; font-weight: 800; }
.sticky-bar .btn { padding: 0.45rem 0.8rem; }
@media (min-width: 60rem) {
  .sticky-bar { display: none; }
  .item-body { padding-bottom: 2rem; }
}

/* Footer, 404 */
.site-footer { padding-bottom: 2rem; color: var(--muted); font-size: 0.85rem; }
.page-item .site-footer { padding-bottom: 6rem; }
.notfound { padding-top: 3rem; }

@media (prefers-reduced-motion: reduce) {
  * { scroll-behavior: auto !important; }
}
```

- [ ] **Step 4: Run the contrast test**

Run: `uv run pytest tests/test_css.py -q`
Expected: `1 passed`.

- [ ] **Step 5: Write `static/app.js`**

```js
// Progressive enhancement only: every page works without this file.
(function () {
  "use strict";

  function initIndex() {
    if (!document.body.classList.contains("page-index")) return;
    const grid = document.querySelector(".grid");
    if (!grid) return;
    const cards = Array.from(grid.querySelectorAll(".card"));
    const chips = Array.from(document.querySelectorAll(".chip"));
    const soldLine = document.querySelector(".sold-toggle");
    const empty = document.querySelector(".empty");
    const hideDefault = soldLine.dataset.hideDefault === "true";
    const soldCount = cards.filter((c) => c.dataset.status === "sold").length;

    // URL hash: "#sport", "#sport,prodane" (show sold), "#bez-prodanych" (hide sold)
    function readHash() {
      const state = { category: "", showSold: !hideDefault };
      location.hash.replace(/^#/, "").split(",").filter(Boolean).forEach((token) => {
        if (token === "prodane") state.showSold = true;
        else if (token === "bez-prodanych") state.showSold = false;
        else state.category = decodeURIComponent(token);
      });
      return state;
    }

    function writeHash() {
      const tokens = [];
      if (state.category) tokens.push(state.category);
      if (state.showSold === hideDefault) tokens.push(state.showSold ? "prodane" : "bez-prodanych");
      const hash = tokens.join(",");
      history.replaceState(null, "", hash ? "#" + hash : location.pathname + location.search);
    }

    const visibleFor = (category) =>
      cards.filter((c) =>
        (!category || c.dataset.category === category) &&
        (state.showSold || c.dataset.status !== "sold"));

    function render() {
      const visible = new Set(visibleFor(state.category));
      cards.forEach((c) => { c.hidden = !visible.has(c); });
      chips.forEach((chip) => {
        const key = chip.dataset.filter;
        const count = visibleFor(key).length;
        chip.querySelector(".count").textContent = count;
        chip.setAttribute("aria-pressed", String(key === state.category));
        chip.hidden = Boolean(key) && count === 0 && key !== state.category;
      });
      empty.hidden = visible.size > 0;
      soldLine.hidden = soldCount === 0;
      soldLine.querySelector(".sold-text").textContent = state.showSold
        ? "Zobrazují se i prodané věci (" + soldCount + ")."
        : "Prodané věci (" + soldCount + ") jsou skryté.";
      soldLine.querySelector("button").textContent = state.showSold ? "Skrýt" : "Zobrazit";
    }

    let state = readHash();
    chips.forEach((chip) => chip.addEventListener("click", () => {
      state.category = chip.dataset.filter;
      writeHash();
      render();
    }));
    soldLine.querySelector("button").addEventListener("click", () => {
      state.showSold = !state.showSold;
      writeHash();
      render();
    });
    empty.querySelector("button").addEventListener("click", () => {
      state = { category: "", showSold: true };
      writeHash();
      render();
    });
    window.addEventListener("hashchange", () => { state = readHash(); render(); });
    render();
  }

  function initGallery() {
    const gallery = document.querySelector(".gallery");
    if (!gallery) return;
    const track = gallery.querySelector(".gallery-track");
    const slides = track.querySelectorAll(".gallery-slide");
    const current = gallery.querySelector(".gallery-current");
    if (slides.length < 2) return;
    const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const index = () => Math.round(track.scrollLeft / track.clientWidth);
    const go = (i) => {
      const target = Math.max(0, Math.min(slides.length - 1, i));
      track.scrollTo({ left: target * track.clientWidth, behavior: reduceMotion ? "auto" : "smooth" });
    };
    gallery.querySelector(".gallery-prev").addEventListener("click", () => go(index() - 1));
    gallery.querySelector(".gallery-next").addEventListener("click", () => go(index() + 1));
    track.addEventListener("keydown", (e) => {
      if (e.key === "ArrowLeft") { e.preventDefault(); go(index() - 1); }
      if (e.key === "ArrowRight") { e.preventDefault(); go(index() + 1); }
    });
    track.addEventListener("scroll", () => { current.textContent = index() + 1; }, { passive: true });
  }

  function initCopy() {
    if (!navigator.clipboard) return;
    document.querySelectorAll("button.copy").forEach((button) => {
      const email = button.parentElement.querySelector(".email");
      button.hidden = false;
      button.addEventListener("click", () => {
        navigator.clipboard.writeText(email.textContent.trim()).then(() => {
          button.textContent = "Zkopírováno";
          setTimeout(() => { button.textContent = "Kopírovat"; }, 2000);
        });
      });
    });
  }

  initIndex();
  initGallery();
  initCopy();
})();
```

- [ ] **Step 6: Run the whole suite**

Run: `uv run pytest -q`
Expected: all pass.

- [ ] **Step 7: Check it visually.** Build the examples, serve them and screenshot at phone and desktop widths.

Run: `make demo && (uv run python -m http.server 8000 --directory public &) && sleep 1`

With the Playwright MCP tools (load them with `ToolSearch select:mcp__plugin_playwright_playwright__browser_navigate,mcp__plugin_playwright_playwright__browser_resize,mcp__plugin_playwright_playwright__browser_take_screenshot,mcp__plugin_playwright_playwright__browser_click,mcp__plugin_playwright_playwright__browser_console_messages`):
1. Resize to 390×844 and open `http://localhost:8000/`. Take a screenshot. Check the chip row is hidden (only 2 categories), there are two cards with stickers, and the monitor shows the "Rezervováno" tape and a green "Zdarma" sticker.
2. Open `http://localhost:8000/priklad-kolo/`. Screenshot. Check: gallery with "1 / 3"; clicking › advances the counter; sticky bar at the bottom; "nové stálo 9 000 Kč"; the seller block; "Další věci" showing the monitor.
3. Open `http://localhost:8000/priklad-monitor/`. Check the backup-buyer wording and "Počet 2 ks".
4. Resize to 1280×800 and repeat step 1. Check for a 4-column grid and no sticky bar on the item page.
5. `browser_console_messages` shows no errors.

Fix any visual defect in CSS or templates and re-run `uv run pytest -q`. Then stop the server with `pkill -f "http.server 8000"`.

- [ ] **Step 8: Commit**

```bash
git add static tests/test_css.py
git commit -m "Add styles (price stickers) and progressive-enhancement JS"
```

---

### Task 8: Container (Dockerfile, Caddy, Compose)

**Files:**
- Create: `Dockerfile`, `Caddyfile`, `.dockerignore`, `compose.yaml`, `.env.example`

- [ ] **Step 1: Write `.dockerignore`**

```
.git
.github
.env
.venv/
.cache/
public/
.pytest_cache/
__pycache__/
.superpowers/
share/
docs/
tests/
```

- [ ] **Step 2: Write `Caddyfile`.** This is the container's own Caddy. It is not the Bombur reverse proxy.

```
{
	admin off
	auto_https off
	persist_config off
}

:8080 {
	root * /srv
	encode zstd gzip

	header {
		X-Content-Type-Options nosniff
		Referrer-Policy strict-origin-when-cross-origin
		X-Frame-Options DENY
		Permissions-Policy "camera=(), microphone=(), geolocation=()"
		-Server
	}

	@hashed path /photos/* /static/*
	header @hashed Cache-Control "public, max-age=31536000, immutable"
	@pages not path /photos/* /static/*
	header @pages Cache-Control "public, max-age=300"

	file_server

	handle_errors {
		rewrite * /404.html
		file_server
	}
}
```

- [ ] **Step 3: Write `Dockerfile`**

```dockerfile
# Stage 1: build the static site (validation + photo processing + HTML)
FROM python:3.13-slim AS build
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv
ENV UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    PATH="/app/.venv/bin:$PATH"
WORKDIR /app
COPY pyproject.toml uv.lock .python-version ./
RUN uv sync --frozen --no-dev
COPY . .
ARG VERSION=dev
ARG BUILD_ID=unknown
RUN VERSION="$VERSION" BUILD_ID="$BUILD_ID" python -m bazar.build --out /app/public

# Stage 2: serve it
FROM caddy:2-alpine
ARG VERSION=dev
ARG BUILD_ID=unknown
ENV VERSION=${VERSION} \
    BUILD_ID=${BUILD_ID} \
    XDG_CONFIG_HOME=/tmp/caddy-config \
    XDG_DATA_HOME=/tmp/caddy-data
COPY Caddyfile /etc/caddy/Caddyfile
COPY --from=build /app/public /srv
USER 65534:65534
EXPOSE 8080
```

- [ ] **Step 4: Write `compose.yaml`.** It is adapted from the bombur-infra template. The site has no data, volumes or secrets.

```yaml
services:
  web:
    image: ghcr.io/${GITHUB_REPOSITORY:-ciakval/bazar}:${IMAGE_TAG:-latest}
    # Caddy on Bombur reaches the site by this name over the "proxy" network; must be unique.
    container_name: ${CONTAINER_NAME:-bazar-web}
    restart: unless-stopped
    env_file: .env
    read_only: true
    tmpfs:
      - /tmp
    # No "ports:" — Bombur's Caddy proxies to bazar-web:8080 over the proxy network.
    networks:
      - default
      - proxy

networks:
  proxy:
    external: true
```

- [ ] **Step 5: Write `.env.example`**

```
# Copy to .env in the deploy directory on Bombur (/home/deploy/DOCKER/bazar/.env), chmod 600.
# The site is static: it has no secrets and no app settings.

# --- Managed by CI (overwritten on every deploy) ---
GITHUB_REPOSITORY=ciakval/bazar
IMAGE_TAG=latest
CONTAINER_NAME=bazar-web
DEPLOY_ENV=production
```

- [ ] **Step 6: Build the image and smoke-test it**

```bash
docker build --build-arg VERSION=test --build-arg BUILD_ID=local -t bazar:test .
docker run -d --rm --name bazar-smoke --read-only --tmpfs /tmp -p 127.0.0.1:18080:8080 bazar:test
sleep 1
curl -sI http://127.0.0.1:18080/ | head -5
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:18080/neexistuje/
curl -s http://127.0.0.1:18080/ | grep -o 'test (local)'
docker stop bazar-smoke
```

Expected:
- `HTTP/1.1 200 OK` with `Cache-Control: public, max-age=300` and no `Server` header.
- `404` for the missing page.
- `test (local)` printed.

The local `-p` is only for this smoke test. `compose.yaml` keeps no `ports:`.

- [ ] **Step 7: Check the compose file**

Run: `cp .env.example .env && docker compose config >/dev/null && echo OK; rm .env`
Expected: `OK`. If it complains that the external network `proxy` doesn't exist, that is fine, because the network only exists on Bombur. `config` normally doesn't check that.

- [ ] **Step 8: Commit**

```bash
git add Dockerfile Caddyfile .dockerignore compose.yaml .env.example
git commit -m "Add container: build stage + Caddy static server"
```

---

### Task 9: CI/CD workflow

**Files:**
- Create: `.github/workflows/deploy.yml`

- [ ] **Step 1: Write `.github/workflows/deploy.yml`.** It is the bombur-infra template plus a test job.

```yaml
name: Build and Deploy

on:
  push:
    branches: [main]
    tags: ['v*']
  pull_request:
  workflow_dispatch:

# One deploy at a time per ref; a newer push supersedes a queued one.
concurrency:
  group: deploy-${{ github.ref }}
  cancel-in-progress: false

jobs:
  test:
    name: Test
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@v6
      - uses: astral-sh/setup-uv@v6
      - run: uv sync --frozen
      - run: uv run pytest -q   # includes test_real_content_builds: the real items must validate

  build-and-push:
    name: Build & Push
    needs: test
    if: github.event_name != 'pull_request'
    runs-on: ubuntu-latest
    permissions:
      contents: read
      packages: write
    outputs:
      image_tag: ${{ steps.git_info.outputs.sha }}
    steps:
      - uses: actions/checkout@v6
        with:
          fetch-depth: 0  # for git describe

      - name: Version info
        id: git_info
        run: |
          echo "version=$(git describe --tags --abbrev=7 --always)" >> "$GITHUB_OUTPUT"
          echo "sha=$(git rev-parse HEAD)" >> "$GITHUB_OUTPUT"

      - uses: docker/setup-buildx-action@v3

      - uses: docker/login-action@v4
        with:
          registry: ghcr.io
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}

      - id: meta
        uses: docker/metadata-action@v6
        with:
          images: ghcr.io/${{ github.repository }}
          tags: |
            type=raw,value=${{ steps.git_info.outputs.sha }}
            type=raw,value=latest,enable=${{ github.ref_type == 'branch' }}
            type=semver,pattern={{version}}
            type=semver,pattern={{major}}.{{minor}}

      - uses: docker/build-push-action@v7
        with:
          context: .
          push: true
          tags: ${{ steps.meta.outputs.tags }}
          labels: ${{ steps.meta.outputs.labels }}
          cache-from: type=gha
          cache-to: type=gha,mode=max
          build-args: |
            VERSION=${{ steps.git_info.outputs.version }}
            BUILD_ID=${{ steps.git_info.outputs.sha }}

  # Restricted deploy via ciakval/bombur-deploy: the `production` environment secret
  # DEPLOY_SSH_KEY (set by bombur-onboard) only allows "deploy <sha>" for this app.
  deploy-production:
    name: Deploy to Production
    needs: build-and-push
    if: github.ref == 'refs/heads/main'
    permissions:
      contents: read
      packages: read
    uses: ciakval/bombur-deploy/.github/workflows/deploy.yml@v1
    with:
      image_tag: ${{ needs.build-and-push.outputs.image_tag }}
      url: https://bazar.remesh.cz
    secrets: inherit
```

- [ ] **Step 2: Check the YAML parses**

Run: `uv run python -c "import yaml,sys; yaml.safe_load(open('.github/workflows/deploy.yml')); print('OK')"`
Expected: `OK`.

- [ ] **Step 3: Commit**

```bash
git add .github/workflows/deploy.yml
git commit -m "Add CI: test, build image, deploy to Bombur"
```

---

### Task 10: CLAUDE.md and DEPLOYMENT.md

**Files:**
- Create: `CLAUDE.md`, `DEPLOYMENT.md`

- [ ] **Step 1: Write `CLAUDE.md`**

````markdown
# Honzův bazar

A static Czech garage-sale site, built from `site.yaml` and `items/` into `public/`. It is deployed to https://bazar.remesh.cz on Bombur (see `DEPLOYMENT.md`). The design spec is in `docs/superpowers/specs/2026-12-03-honzuv-bazar-design.md`.

## Commands

- `make test`: run all tests, including a build of the real content
- `make build`: build `public/` from the real items
- `make demo`: build the `_priklad-*` example items as well (preview only, never deployed)
- `make serve`: serve `public/` at http://localhost:8000

**Every content or code change must pass `make test` before committing.** A push to `main` deploys.

## Content workflows

All site text is Czech. Item fields are listed in `items/_priklad-kolo/item.yaml`. The validator in `bazar/model.py` is the source of truth, and it reports every error with its file.

### Add an item (from photos and a short description from Honza)
1. Choose a slug: short, lowercase ASCII, dashes, e.g. `kolo-author`. Create `items/<YYYY-MM>-<slug>/`, using the current year and month.
2. Copy the photos into `photos/` as `01.jpg`, `02.jpg` and so on, in the order Honza wants. The first one is the cover.
3. Write `item.yaml`, using an example item as the template. Set `added` to today. Pick `category` from `site.yaml`. If Honza didn't give a price, ask him: never invent prices, conditions or specs.
4. Run `make test`. Optionally run `make build && make serve` and look at the page.
5. Commit: `Přidat: <title>`.

### Reserve, sell, change the price
Edit `status` (`available` | `reserved` | `sold`) or `price` in that item's `item.yaml`. Then run `make test` and commit (`Rezervováno: <title>`, `Prodáno: <title>`, `Cena: <title>`). Keep sold items: the site greys them out and hides them by default.

### Remove an item for good
Delete its folder, run `make test`, and commit.

## Rules

- **Photos in git keep their original metadata, including GPS location.** The build strips it from the published files only. That is why the GitHub repo must stay **private**.
- Never put contact details other than those in `site.yaml` into pages. Phone and WhatsApp are optional there: an empty value hides them.
- Raw HTML in descriptions is escaped on purpose. Use Markdown.
- Folders starting with `_` are examples and are never published.

## Code map

- `bazar/model.py`: loading and validation of site.yaml and items, plus sort order
- `bazar/photos.py`: orientation, metadata stripping, WebP widths 400/1000/1800, OG JPEG, cache in `.cache/photos`
- `bazar/render.py`: Czech formatting (prices, dates), WhatsApp/mailto links, Jinja environment
- `bazar/build.py`: orchestration and CLI (`python -m bazar.build --help`)
- `templates/`, `static/`: HTML, CSS (the "price sticker" design) and JS (progressive enhancement only)
````

- [ ] **Step 2: Write `DEPLOYMENT.md`**

````markdown
# Deployment

| | |
|---|---|
| URL | https://bazar.remesh.cz (covered by the `*.remesh.cz` wildcard DNS record) |
| Server | Bombur (SSH access: see the private bombur-infra notes) |
| Deploy dir | `/home/deploy/DOCKER/bazar` (`compose.yaml` + `.env`, from `bombur-onboard`) |
| Container | `bazar-web`, Caddy static server on port 8080, on the `proxy` network |
| Image | `ghcr.io/ciakval/bazar:<git sha>` |
| `.env` | only the CI-managed keys from `.env.example`; there are no secrets |

Content is baked into the image, so nothing persists on the server. Rolling back the image also rolls back the content.

## How a deploy happens

Pushing to `main` runs GitHub Actions: the tests (including a build of the real items), then the Docker build, a push to GHCR, and `bombur-deploy bazar <sha>` over the restricted SSH key.

## One-time setup

1. Create a **private** GitHub repo `ciakval/bazar` and push: `git remote add origin git@github.com:ciakval/bazar.git && git push -u origin main`.
2. Protect `main` (Settings → Branches: block force pushes and deletion).
3. From the repo root: `~/GIT/bombur-deploy/bin/bombur-onboard bazar 8080`
4. Re-run the workflow, or push, and check: `curl -I https://bazar.remesh.cz`

## Operations

```sh
ssh <admin>@bombur   # port and user: see the private bombur-infra notes
sudo -u deploy sh -c 'cd /home/deploy/DOCKER/bazar && docker compose ps'      # or: logs -f / restart
sudo journalctl -t bombur-deploy                                              # deploy history
# Rollback: re-run an older successful Actions run, or
sudo -u deploy sh -c 'cd /home/deploy/DOCKER/bazar && sed -i "s/^IMAGE_TAG=.*/IMAGE_TAG=<older sha>/" .env && docker compose up -d'
```

Changing `compose.yaml` means re-running `bombur-onboard bazar 8080`.
````

- [ ] **Step 3: Run the full suite one last time and commit**

Run: `uv run pytest -q`
Expected: all pass.

```bash
git add CLAUDE.md DEPLOYMENT.md
git commit -m "Add CLAUDE.md content workflows and DEPLOYMENT.md"
```

---

### Task 11: Hand-off to Honza

Nothing to code here. Present this checklist to the user and do none of it silently, because these steps touch GitHub settings and the shared server:

- [ ] Review the branch `implement-site` and merge it into `main`, or use superpowers:finishing-a-development-branch.
- [ ] Fill in `phone` and `whatsapp` in `site.yaml`, or leave them empty to hide them. Also review the intro text.
- [ ] Replace the example content with real items under `items/YYYY-MM-<slug>/`.
- [ ] Create the **private** repo `ciakval/bazar`, push, and protect `main`.
- [ ] Run `~/GIT/bombur-deploy/bin/bombur-onboard bazar 8080`.
- [ ] After the first green Actions run: `curl -I https://bazar.remesh.cz` returns 200. Then paste an item link into WhatsApp and check the preview card.

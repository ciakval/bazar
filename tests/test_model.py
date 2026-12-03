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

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

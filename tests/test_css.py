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


def test_status_label_styles_are_scoped():
    """`status-*` classes are also on <body> and cards: label colours must target `.status` only."""
    css = (STATIC_DIR / "style.css").read_text(encoding="utf-8")
    assert not re.search(r"(^|[\s,}])\.status-(reserved|sold)\s*[{,]", css, re.M)

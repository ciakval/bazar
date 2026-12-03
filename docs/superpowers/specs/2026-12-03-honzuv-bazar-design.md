# Honzův bazar — design

**Date:** 2026-12-03
**Status:** approved in brainstorming, awaiting spec review
**URL:** https://bazar.remesh.cz (served from Bombur)

## Purpose

A personal website where Honza sells or gives away a handful of things (10–20 at a time). Each item has photos, a description, its condition and a price, which may be in Kč, "zdarma" or "dohodou". Visitors contact the seller by WhatsApp, e-mail or phone. There is no cart, no checkout and no user accounts.

Most visitors arrive through a link to a single item shared in chat or on social media. The **detail page is therefore the main landing page** and must work on its own.

Inspiration: https://bazar.liborb.cz. This design keeps its pre-filled contact buttons and standard condition wording, and adds per-item pages, statuses and filtering.

## Decisions

| Topic | Decision |
|---|---|
| Content management | Files in git. Updates happen mostly through Claude Code sessions. |
| Generator | Custom Python build script, producing a static site |
| Language | Czech only |
| Contact | WhatsApp (primary), e-mail `ciakval+bazar@gmail.com` (secondary), phone as text with a `tel:` link |
| Statuses | `available`, `reserved`, `sold`. Sold items stay on the site and are hidden by default behind a visible "show" line. |
| Prices | A number (Kč), `zdarma` or `dohodou` |
| Layout | Card grid index plus one detail page per item |
| Pickup and discounts | **Personal pickup in Brno only**, no shipping or delivery. Discounts for buying several items or for charitable use (kids' clubs etc.). Both are stated in `site.yaml` `terms`, which shows on the index and **on every item page**. |
| Hosting | Static files in a Caddy container on Bombur, deployed by the standard bombur-deploy pipeline |

## Content model

```
site.yaml
items/
  2026-12-kolo-author/
    item.yaml
    photos/01.jpg 02.jpg …
```

- **Folder name:** `YYYY-MM-<slug>`. The URL is `/<slug>/`, with the date prefix removed. The prefix only keeps folders in chronological order. Slugs must be unique and use only lowercase ASCII letters, digits and dashes. The validator enforces both.
- **Skipped folders:** folders whose name starts with `_` are ignored by the build. The examples `items/_priklad-kolo` and `items/_priklad-monitor` are templates to copy, and fixtures for tests.
- **Photos:** any JPEG, PNG or WebP in `photos/`, sorted by filename. The first one is the cover photo. At least one photo is required.

### `site.yaml`

```yaml
title: Honzův bazar
intro: |              # Markdown, shown on the index and (short form) on detail pages
  …
seller_name: Honza Remeš
email: ciakval+bazar@gmail.com
phone: "+420…"        # optional ("" = not shown); text + tel: link
whatsapp: "420…"      # optional ("" = no WhatsApp button); digits only, for wa.me links
terms: |              # Markdown, shown under the intro and on every item page
  **Pouze osobní vyzvednutí v Brně** … slevy při koupi více věcí / pro dobrou věc …
default_pickup: Brno
hide_sold_by_default: true
base_url: https://bazar.remesh.cz
categories:           # key: display name; order = chip order
  nabytek: Nábytek
  elektronika: Elektronika
  sport: Sport
  ostatni: Ostatní
```

The real phone and WhatsApp numbers are filled in by Honza and never invented. Both are optional: when empty, the phone line or the WhatsApp button is left out, and e-mail remains the only contact.

### `item.yaml`

| Key | Required | Type | Notes |
|---|---|---|---|
| `title` | yes | string | |
| `category` | yes | string | must be a key in `site.yaml` `categories` |
| `status` | yes | `available` \| `reserved` \| `sold` | |
| `price` | yes | positive integer \| `zdarma` \| `dohodou` | integer = Kč |
| `price_new` | no | positive integer | shown as "nové stálo X Kč" (cost X Kč new) |
| `condition` | yes | string | shown as "Stav: …" |
| `description` | yes | Markdown string | |
| `quantity` | no | positive integer, default 1 | shown only when > 1 ("3 ks") |
| `pickup` | no | string | falls back to `default_pickup` |
| `added` | yes | date `YYYY-MM-DD` | sort order and the "Přidáno" line |

Any key not listed here makes validation fail.

## Pages and UI

### Index `/`

- Header: the site title and the intro text (who is selling, pickup, no warranty).
- **Category chips:** "Vše" plus each category that has visible items, with counts. The chip row is hidden when fewer than 3 categories are in use.
- **Card grid:** 2 columns on mobile, more on wider screens. Each card shows:
  - the cover photo cropped to 4:3, with a photo count ("5 fotek") on the photo
  - a **price sticker**: a round, slightly rotated dot overlapping the photo's corner. Orange shows Kč, green "zdarma", blue "cena dohodou".
  - the title and the condition
  - reserved items: a yellow "Rezervováno" tape strip across the photo
  - sold items: a greyed-out card with a grey "Prodáno" sticker in place of the price
- **Sort order:** available, then reserved, then sold. Newest `added` first within each group.
- **Sold items** are hidden when `hide_sold_by_default` is true. A visible line, "Prodané věci (N) jsou skryté. Zobrazit", toggles them, and the line appears only when N > 0.
- **Filter state** lives in the URL hash, e.g. `#sport` or `#sport,prodane`.
- **Empty state:** if a filter matches nothing, a sentence says so and offers to show all items.
- **Without JavaScript,** all items are shown, sold ones included, and the chips are hidden.

### Detail page `/<slug>/`

- **Gallery:** horizontal swipe using CSS scroll-snap, with a "1 / 5" counter. Arrow buttons and keyboard arrows work on desktop, and clicking a photo opens the full-size image. Photos are not cropped. Alt text is `<title>, foto N`.
- "Zpět na nabídku" link back to the index.
- Title, price (with `price_new` if set), and status as text, not only colour.
- A definition list: Stav, Počet (only when quantity > 1), Vyzvednutí, Přidáno. Dates are absolute ("3. prosince 2026").
- The description, rendered from Markdown.
- **Seller block:** "Prodává Honza Remeš.", the e-mail as text with a "kopírovat" (copy) button, and the phone as text with a `tel:` link and the note that WhatsApp is preferred.
- **Contact buttons:**
  - WhatsApp is the primary button. It links to `https://wa.me/<whatsapp>?text=<urlencoded "Dobrý den, mám zájem o: <title> (<url>)">`.
  - E-mail is secondary. It links to `mailto:<email>?subject=<urlencoded "Zájem o: <title>">`.
  - Reserved items keep both buttons, labelled for a backup buyer: "Napsat jako náhradník" ("write as a backup buyer").
  - Sold items show no buttons, only the text "Prodáno".
- **Sticky bottom bar on mobile:** price, E-mail, WhatsApp. It is hidden for sold items.
- **"Další věci":** up to 4 other non-sold items, preferring the same category.
- **Open Graph and Twitter card tags:** title, "price · condition" as the description, a 1200 px JPEG cover image and the canonical URL.

### Visual direction: flea-market price stickers

- The one bold element is the round price sticker. Everything else stays quiet.
- Palette:
  - paper `#FAFAF7`, ink `#1F2933`, muted `#6B7480`, line `#E3E3DE`
  - stickers, with dark ink text: Kč `#FF8A2B`, zdarma `#34C26E`, dohodou `#7FA8FF`, sold `#C9CDD2`. These are lighter than the mockup, because white text on the mockup colours fails AA.
  - reserved tape `#FFD43B`
  - Every text and background pair must meet WCAG AA, so adjust the sticker shades if needed.
- Type: the system font stack by default. Optionally, one self-hosted display face with Czech diacritics for the title and the stickers. No external requests of any kind.
- Avoid card frames with shadows, ALL-CAPS labels, decorative arrows and entrance animations. Keyboard focus must be visible and `prefers-reduced-motion` respected.
- Copy: sentence case and plain verbs ("Napsat e-mail", "Zavolat", "Zobrazit").
- Reference mockup: `.superpowers/brainstorm/*/content/ux-review.html`. This is git-ignored brainstorming output, so the spec text above is authoritative.

### Out of scope (YAGNI)

Search, pagination, sitemap, RSS, analytics, cookies, a contact form, an English version and an admin UI.

## Build

- The `bazar` package (`python -m bazar.build`) runs on Python 3.13. Dependencies are Jinja2, PyYAML, Pillow and markdown-it-py, managed with uv (`pyproject.toml` plus `uv.lock`). `--examples` builds the `_priklad-*` items, for previews only.
- Pipeline: load and validate `site.yaml` and all items, then process photos, then render the templates into `public/`, then copy the static assets.
- **Validation** collects every error before stopping, e.g. `items/2026-12-kolo/item.yaml: unknown status "sol"`, and exits non-zero. Invalid content never produces output.
- **Photos:** open the file, apply the EXIF orientation, **convert to sRGB and drop all metadata (EXIF, GPS, XMP, ICC profiles)** and resize. Each photo is written as WebP at widths 400, 1000 and 1800 (never upscaled), and the cover also as a 1200 px JPEG for Open Graph. Output filenames include a content hash, so caching is safe and unchanged photos are skipped on rebuild. The cache lives in `.cache/`, which is git-ignored.
- Templates are in `templates/` (`base`, `index`, `item`) and CSS and JS in `static/`. JS is plain and small: filtering, gallery buttons and keys, the copy button. Everything works without it except those enhancements.
- `Makefile`: `make build`, `make serve` (local preview at `localhost:8000`), `make test`.

## Deployment (Bombur)

- **Dockerfile, two stages.**
  - Stage 1: `python:3.13-slim` installs the requirements and runs `build.py`.
  - Stage 2: `caddy:alpine` serves `/srv` from `public/` on port **8080** as a non-root user, using a small `Caddyfile`.
  - The Caddyfile sets long `Cache-Control` headers for hashed photos, assets and a short cache for HTML. It also enables gzip/zstd, a custom 404 page and basic security headers.
  - `VERSION` and `BUILD_ID` build args are shown in an HTML comment.
- **`compose.yaml`** comes from the bombur-infra template. The container is `bazar-web`, on the `proxy` network, with no `ports:`, no volumes and no secrets. `.env.example` has only `IMAGE_TAG` and `CONTAINER_NAME`.
- **`.github/workflows/deploy.yml`** has three steps. A test job runs pytest and validates `build.py`. Then the image is built and pushed to `ghcr.io/ciakval/bazar:<sha>`. Then the reusable `ciakval/bombur-deploy` workflow deploys it on pushes to `main`.
- **`DEPLOYMENT.md`** covers the domain, deploy directory, logs and rollback. Rollback restores old content too, because content is baked into the image.
- **Manual steps for Honza:** create the GitHub repo `ciakval/bazar`, protect `main` and run `~/GIT/bombur-deploy/bin/bombur-onboard bazar 8080`. DNS is already covered by the `*.remesh.cz` wildcard.

## Testing (pytest)

- **Validator:** valid fixtures pass. Each kind of invalid fixture produces the expected message: missing required key, unknown key, bad status, bad price, unknown category, no photos, duplicate slug, bad date.
- **Photos:** a fixture JPEG with fake GPS and EXIF orientation comes out rotated correctly, with **no EXIF or GPS** in any output. Output widths are correct and nothing is upscaled.
- **Rendering:** a fixture site builds, and the tests check:
  - the sort order
  - price formatting ("3 500 Kč" with a non-breaking space, "zdarma", "Cena dohodou")
  - correctly encoded `wa.me` and `mailto:` links
  - Open Graph tags
  - no contact buttons on sold items, and backup-buyer labels on reserved items
  - the "Další věci" selection excludes sold items and the current item

## Claude Code workflow (`CLAUDE.md`)

Documents how to:
- add an item from photos and a short description
- change status, price or text
- remove an item for good

It covers the `item.yaml` schema and folder naming, and that every change must pass `make build` and `make test` before committing.

## Photo safety (public repo)

The GitHub repo is **public** (GitHub Free has no environments or branch protection for private repos), so original photos must be clean *before* they reach git history:

- `make photos` (`python -m bazar.prepare`) rewrites item photos in place when they have EXIF, XMP or comments, or a long edge over 2400 px. It applies the EXIF orientation first, so photos don't end up rotated, and keeps the file format.
- `python -m bazar.prepare --check [paths]` reports such photos and exits 1. `.githooks/pre-commit` runs it on staged photos (enabled by `make setup`, i.e. `git config core.hooksPath .githooks`), and the test `test_repo_photos_are_safe_to_publish` runs it on all photos in CI.

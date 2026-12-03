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

- **Pickup is personal, in Brno only.** Never write about shipping or delivery. `site.yaml` `terms` (shown on every page) also offers discounts for buying several items or for charitable use, so don't repeat that in item descriptions.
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

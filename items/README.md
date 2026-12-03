# Items

One folder per item: `items/YYYY-MM-<slug>/` with `item.yaml` and `photos/`.

- The URL is `/<slug>/`. The date prefix only keeps folders in order. The slug must be unique, in lowercase ASCII with dashes, e.g. `2026-12-kolo-author` becomes `/kolo-author/`.
- Photos go in `photos/` as JPEG, PNG or WebP at any size. They're sorted by filename, and the first one is the cover. Name them `01.jpg`, `02.jpg`, and so on.
- Folders whose name starts with `_` are skipped by the build. The two `_priklad-*` folders are templates to copy.
- The full field reference is in `docs/superpowers/specs/2026-12-03-honzuv-bazar-design.md` under "Content model".

To add an item, copy an example and rename the folder:

    cp -r items/_priklad-kolo items/2026-12-moje-vec

Then edit `item.yaml` and replace the photos.

Photos straight from a phone usually contain the **GPS location** where they were taken. The build removes it from the published site, but the originals committed here keep it. That is why this repo stays private.

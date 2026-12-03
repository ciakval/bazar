.PHONY: setup photos build demo serve test clean

setup:
	git config core.hooksPath .githooks
	uv sync

photos:
	uv run python -m bazar.prepare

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

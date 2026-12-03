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

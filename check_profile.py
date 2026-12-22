"""Validate the profile README and its local animated SVG assets.

Run from the repository root: python3 check_profile.py
The checks are offline and use only Python's standard library.
"""

from __future__ import annotations

import math
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree

SVG_NS = "{http://www.w3.org/2000/svg}"
ANIMATION_TAGS = {f"{SVG_NS}{kind}" for kind in ("animate", "animateTransform", "animateMotion", "set")}
THEMES = {"dark", "light"}


class Pictures(HTMLParser):
    """Collect HTML picture tags and their immediate source/img attributes."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.pictures: list[list] = []
        self.current: list | None = None

    def handle_starttag(self, tag: str, attrs: list) -> None:
        if tag == "picture":
            self.current = []
        elif tag in {"source", "img"} and self.current is not None:
            self.current.append((tag, dict(attrs)))

    def handle_endtag(self, tag: str) -> None:
        if tag == "picture" and self.current is not None:
            self.pictures.append(self.current)
            self.current = None


def local_asset(root: Path, value: str) -> Path | None:
    """Resolve local image URLs; ignore ordinary external URLs."""
    url = urlsplit(value)
    if url.scheme or url.netloc:
        return None
    if not url.path or url.path.startswith("/"):
        raise ValueError(f"Image URL must be repository-relative: {value}")
    target = (root / unquote(url.path)).resolve()
    if not target.is_relative_to(root.resolve()):
        raise ValueError(f"Image URL escapes the repository: {value}")
    return target


def validate_svg(file: Path) -> tuple[list[str], tuple[float, float, float, float] | None]:
    errors: list[str] = []
    name = file.name
    try:
        svg = ElementTree.parse(file).getroot()
    except (ElementTree.ParseError, OSError) as exc:
        return [f"{name}: invalid or missing XML ({exc})"], None

    if svg.tag != f"{SVG_NS}svg":
        errors.append(f"{name}: expected an SVG root element")

    viewbox = None
    try:
        numbers = tuple(float(v) for v in re.split(r"[ ,]+", svg.attrib["viewBox"].strip()))
        if (len(numbers) != 4 or not all(map(math.isfinite, numbers))
                or numbers[2] <= 0 or numbers[3] <= 0):
            raise ValueError("viewBox must have positive width and height")
        viewbox = numbers
    except (KeyError, ValueError):
        errors.append(f"{name}: invalid or missing viewBox")

    tags = list(svg.iter())
    ids = {element.attrib["id"] for element in tags if "id" in element.attrib}
    if len(ids) != sum("id" in element.attrib for element in tags):
        errors.append(f"{name}: duplicate element IDs")
    for ref in svg.attrib.get("aria-labelledby", "").split():
        if ref not in ids:
            errors.append(f"{name}: missing accessibility label #{ref}")

    if not any(tag.tag in ANIMATION_TAGS for tag in tags):
        errors.append(f"{name}: no SVG animation elements found")

    for tag in tags:
        if tag.tag in {f"{SVG_NS}script", f"{SVG_NS}foreignObject"}:
            errors.append(f"{name}: unsupported active content ({tag.tag})")
        for attribute, value in tag.attrib.items():
            if attribute.lower().startswith("on"):
                errors.append(f"{name}: event-handler attribute {attribute}")
            for ref in re.findall(r"url\(\s*#([^\s)]+)\s*\)", value):
                if ref not in ids:
                    errors.append(f"{name}: missing referenced element #{ref}")
            if attribute.rsplit("}", 1)[-1] == "href":
                if value.startswith("#") and value[1:] not in ids:
                    errors.append(f"{name}: missing referenced element {value}")
                if tag.tag == f"{SVG_NS}image" and not value.startswith(("data:", "#")):
                    errors.append(f"{name}: embedded image must be self-contained")

    return errors, viewbox


def validate(root: Path) -> list[str]:
    errors: list[str] = []
    try:
        markdown = (root / "README.md").read_text(encoding="utf-8")
    except OSError as exc:
        return [f"Cannot read README.md: {exc}"]

    parser = Pictures()
    parser.feed(markdown)
    if not parser.pictures:
        return ["README.md: no picture elements found"]

    theme_assets: dict[str, Path] = {}
    fallback_assets: list[Path] = []
    fallback_count = sum(tag == "img" for tag, _ in parser.pictures[0])
    if fallback_count != 1:
        errors.append("README.md: banner must have exactly one fallback image")
    for tag, attrs in parser.pictures[0]:
        source = attrs.get("srcset") if tag == "source" else attrs.get("src")
        if not source:
            errors.append(f"README.md: missing source URL on banner {tag}")
            continue

        try:
            asset = local_asset(root, source)
        except ValueError as exc:
            errors.append(str(exc))
            continue

        if asset is None:
            errors.append(f"README.md: banner must use a local SVG asset: {source}")
            continue
        if not asset.is_file():
            errors.append(f"README.md: missing local asset {asset.name}")
        if tag == "source":
            match = re.search(r"prefers-color-scheme:\s*(dark|light)", attrs.get("media") or "")
            if match:
                theme = match.group(1)
                if theme in theme_assets:
                    errors.append(f"README.md: duplicate {theme} theme source")
                else:
                    theme_assets[theme] = asset
        else:
            fallback_assets.append(asset)
            if not (attrs.get("alt") or "").strip():
                errors.append("README.md: profile banner is missing alternative text")

    if set(theme_assets) != THEMES:
        errors.append("README.md: both light and dark theme sources are required")
    elif theme_assets["dark"] == theme_assets["light"]:
        errors.append("README.md: light and dark themes must use different SVGs")

    for fallback in fallback_assets:
        if fallback not in theme_assets.values():
            errors.append("README.md: fallback image must match one of the two theme SVGs")

    boxes = {}
    for theme, asset in theme_assets.items():
        if asset.is_file():
            issues, viewbox = validate_svg(asset)
            errors.extend(issues)
            if viewbox:
                boxes[theme] = viewbox

    if set(boxes) == THEMES and boxes["light"] != boxes["dark"]:
        errors.append("Theme assets must share the same viewBox")

    return errors


def main() -> int:
    errors = validate(Path(__file__).resolve().parent)
    if errors:
        print("Profile validation failed:", file=sys.stderr)
        for error in errors:
            print(f"  - {error}", file=sys.stderr)
        return 1
    print("Profile validation passed: local assets, themes, SVG structure and animations.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Compute WCAG 2.x contrast ratio and APCA Lc for color pairs or CSS custom properties."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

HEX = re.compile(r"^#?([0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")
RGB = re.compile(r"^rgb\(\s*(\d{1,3})\s*[, ]\s*(\d{1,3})\s*[, ]\s*(\d{1,3})\s*\)$", re.I)
BLOCK = re.compile(r"([^{}]+)\{([^{}]*)\}")
PROP = re.compile(r"(--[\w-]+)\s*:\s*([^;]+);")
TEXT_ROLES = ("--text-primary", "--text-secondary", "--text-muted")
SURFACES = ("--bg-canvas", "--bg-surface")
NORMAL_MIN = 4.5


def parse_color(value: str) -> tuple[int, int, int]:
    """Return (r, g, b) from `#RGB`, `#RRGGBB`, or `rgb(r, g, b)`; raise ValueError."""
    text = value.strip()
    match = HEX.match(text)
    if match:
        digits = match.group(1)
        if len(digits) == 3:
            digits = "".join(ch * 2 for ch in digits)
        return int(digits[0:2], 16), int(digits[2:4], 16), int(digits[4:6], 16)
    match = RGB.match(text)
    if match:
        channels = tuple(int(part) for part in match.groups())
        if max(channels) <= 255:
            return channels  # type: ignore[return-value]
    raise ValueError(f"unsupported color: {value!r}")


def _linear(channel: int) -> float:
    value = channel / 255
    return value / 12.92 if value <= 0.03928 else ((value + 0.055) / 1.055) ** 2.4


def luminance(rgb: tuple[int, int, int]) -> float:
    red, green, blue = (_linear(c) for c in rgb)
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def wcag_ratio(fg: tuple[int, int, int], bg: tuple[int, int, int]) -> float:
    lighter, darker = sorted((luminance(fg), luminance(bg)), reverse=True)
    return (lighter + 0.05) / (darker + 0.05)


def _apca_y(rgb: tuple[int, int, int]) -> float:
    red, green, blue = ((c / 255) ** 2.4 for c in rgb)
    y = 0.2126729 * red + 0.7151522 * green + 0.0721750 * blue
    return y if y >= 0.022 else y + (0.022 - y) ** 1.414


def apca_lc(fg: tuple[int, int, int], bg: tuple[int, int, int]) -> float:
    """APCA-W3 0.0.98G Lc: positive for dark text on light, negative for light on dark."""
    y_text, y_back = _apca_y(fg), _apca_y(bg)
    if abs(y_back - y_text) < 0.0005:
        return 0.0
    if y_back > y_text:
        contrast = (y_back**0.56 - y_text**0.57) * 1.14
        return 0.0 if contrast < 0.1 else (contrast - 0.027) * 100
    contrast = (y_back**0.65 - y_text**0.62) * 1.14
    return 0.0 if contrast > -0.1 else (contrast + 0.027) * 100


def check_pair(fg: str, bg: str, minimum: float, label: str = "") -> dict:
    ratio = wcag_ratio(parse_color(fg), parse_color(bg))
    lc = apca_lc(parse_color(fg), parse_color(bg))
    return {
        "label": label or f"{fg} on {bg}",
        "ratio": round(ratio, 2),
        "apca_lc": round(lc, 1),
        "minimum": minimum,
        "pass": ratio >= minimum,
    }


def parse_pairs_file(path: Path) -> list[tuple[str, str, float, str]]:
    pairs = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line == "#" or line.startswith("# "):
            continue
        parts = line.split(None, 3)
        if len(parts) < 2:
            raise ValueError(f"bad pair line: {raw!r}")
        minimum = float(parts[2]) if len(parts) > 2 else NORMAL_MIN
        label = parts[3] if len(parts) > 3 else ""
        pairs.append((parts[0], parts[1], minimum, label))
    return pairs


def _variables(css: str) -> dict[str, dict[str, str]]:
    """Map each selector that declares custom properties to its properties."""
    scopes: dict[str, dict[str, str]] = {}
    for selector, body in BLOCK.findall(re.sub(r"/\*.*?\*/", "", css, flags=re.S)):
        props = {name: value.strip() for name, value in PROP.findall(body)}
        if props:
            scopes.setdefault(" ".join(selector.split()), {}).update(props)
    return scopes


def _scope_pairs(scope: str, props: dict[str, str]) -> list[tuple[str, str, float, str]]:
    names = [(role, surface) for role in TEXT_ROLES for surface in SURFACES]
    names.append(("--text-on-accent", "--intent-primary"))
    return [
        (props[fg], props[bg], NORMAL_MIN, f"{scope}: {fg} on {bg}")
        for fg, bg in names
        if fg in props and bg in props
    ]


def css_pairs(path: Path) -> list[tuple[str, str, float, str]]:
    scopes = _variables(path.read_text(encoding="utf-8"))
    return [pair for scope, props in scopes.items() for pair in _scope_pairs(scope, props)]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("colors", nargs="*", help="foreground then background")
    parser.add_argument("--min", type=float, default=NORMAL_MIN, help="minimum ratio (default 4.5; use 3.0 for large text and UI)")
    parser.add_argument("--pairs", type=Path, help="file with `fg bg [min] [label]` per line; comment lines start with `# `")
    parser.add_argument("--css", type=Path, help="CSS file with semantic custom properties")
    parser.add_argument("--json", action="store_true", help="print JSON")
    return parser


def collect(args: argparse.Namespace) -> list[tuple[str, str, float, str]]:
    if args.pairs:
        return parse_pairs_file(args.pairs)
    if args.css:
        return css_pairs(args.css)
    if len(args.colors) != 2:
        raise ValueError("give a foreground and a background, or use --pairs or --css")
    return [(args.colors[0], args.colors[1], args.min, "")]


def main() -> int:
    args = build_parser().parse_args()
    try:
        pairs = collect(args)
        if not pairs:
            raise ValueError("no color pairs found")
        results = [check_pair(*pair) for pair in pairs]
    except (ValueError, OSError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(results, indent=2))
    else:
        for item in results:
            status = "PASS" if item["pass"] else "FAIL"
            print(f"{status} {item['ratio']:>6}:1 (min {item['minimum']}) Lc {item['apca_lc']:>6}  {item['label']}")
    return 0 if all(item["pass"] for item in results) else 1


if __name__ == "__main__":
    sys.exit(main())

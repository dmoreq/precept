# Resilience and Edge Cases

Reference for `ux-critic` (`harden` command). A screen that works with demo data is not verified. Feed the realistic worst case through the same boundary as the demo data (fixture, mock, props), then look.

## 1. Rules

1. Each worst-case value is realistic or equals the schema limit. If no limit exists, record `no limit found` and test a long but plausible value.
2. Change the data, never the markup or CSS.
3. Mix failures across rows: row 1 long name, row 2 long email, row 3 one-letter name.
4. Report before fixing. Some breaks are design decisions.
5. Check at the real container width, at 320px, at the widest layout, at 200% zoom, in dark theme, and in `dir="rtl"` when supported.

## 2. Worst-Case Catalog

| Area | Values |
| :--- | :--- |
| Text | Long hyphenated names with diacritics (Vietnamese, Polish), one-letter name, name that starts with an emoji, empty optional field |
| Identifiers | Email or URL with no break point, long file name, hash |
| Numbers | `0`, `1`, `1,284`, negative, very large, `null`, partial period |
| Collections | Empty, one item, 1,000+ rows |
| Time | Just now, future date, other time zone |
| Media | Missing image, wrong aspect ratio, failed load |
| Locale | Translation 40% longer, right-to-left text |

## 3. Symptom to Fix

| Symptom | Cause | Fix |
| :--- | :--- | :--- |
| Avatar squeezed into an oval | Flex child shrinks | `flex-shrink: 0` |
| Text overflows its box | Flex or grid child has `min-width: auto` | `min-width: 0`; grid `minmax(0, 1fr)` |
| Email or URL runs past the edge | No break opportunity | `overflow-wrap: anywhere` |
| Trailing action pushed off screen | Middle content takes all space | `min-width: 0` on middle, `flex-shrink: 0` on action |
| Badge wraps to two lines | Badge may shrink | `white-space: nowrap; flex-shrink: 0` |
| Page scrolls sideways | `100vw`, wide child | `overflow-x: clip` on `html` and `body`; never `100vw` |
| Diacritics clipped | Tight `line-height` with `overflow: hidden` | Looser `line-height`, no clipping on text |
| `1 members` | Hard-coded plural | `Intl.PluralRules` |
| Wrong initials or broken glyph | `name[0]` on a code unit | Grapheme clusters via `Intl.Segmenter`; fallback icon |
| Orphan dash where a value was missing | Placeholder for absent field | Omit the line or reserve its height on purpose |
| Numbers jitter | Proportional figures | `font-variant-numeric: tabular-nums` |
| `NaN`, `undefined`, `-0%` | Raw value rendered | Format with `Intl.NumberFormat`; guard null |
| Content jumps while loading | Unknown final size | Reserve dimensions or `aspect-ratio`; match skeleton height; do not hide the jump with a fade |
| Fixed-width button overflows when translated | `width` set | `min-width` and content-driven width |

## 4. Wrap, Truncate, or Clamp

| Field | Rule |
| :--- | :--- |
| Identifying names, titles | Wrap (two lines is normal) |
| Secondary metadata | Truncate at the end, with a way to read the full value |
| File names, emails with shared domain, paths, hashes | Truncate in the middle |
| Card previews | Clamp lines (`line-clamp`) to keep card height stable |
| Numbers, amounts, dates | Never truncate |

## 5. Report Format

Rows ordered worst first: `#`, severity (`Broken`, `Ugly`, `Fragile`), field, worst-case value, what happens, fix with `file:line`. Add `Decisions for the owner` (truncate vs wrap, empty-field display, paginate vs virtualize) and `What held up`.

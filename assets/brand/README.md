# Brand Assets

Single source of truth for the Precept identity. The SVGs are canonical; the PNGs
exist only for surfaces that reject SVG (GitHub social preview, repo avatar, favicons).

| File | Size | Use |
| :--- | :--- | :--- |
| `cover.svg` | 1280x480 | README hero banner (8:3), presentations, docs |
| `icon.svg` | 512x512 | Any SVG-capable surface; source for all PNG derivatives |
| `../icon.svg` | 512x512 | Host discovery entry (OpenCode/Rune side panel); byte-identical mirror of `brand/icon.svg` |
| `icon-512.png` | 512x512 | GitHub repository avatar, app-style icons |
| `icon-32.png` | 32x32 | Favicon |
| `social-preview.png` | 1280x640 | GitHub *Settings > Social preview* (upload manually; SVG is rejected) |

Palette: background `#F6F5F0`, ink `#1C1C1E`, accent `#D95D39`.
Cover-only neutrals: subtitle `#3F3F46`, hairline `#D5D2C8`.

Proportion system: phi, anchored on the mark. Cover uses canvas 1280x480 (8:3);
monogram height = phi x wordmark cap height, optical gap P->wordmark = cap/phi^4 = 15.5,
subtitle = 146/phi^3 = 34.5px, divider sits 40 units below the baseline. Equal margins: 103 top/bottom, 349 left/right.
Social preview is padded to 1280x640 (80 units each side), never cropped.

Regenerate every PNG from the canonical SVGs after editing them:

```bash
cd assets/brand
rsvg-convert -w 512 -h 512 icon.svg -o icon-512.png
rsvg-convert -w 32 -h 32 icon.svg -o icon-32.png
rsvg-convert -w 1280 -h 480 cover.svg -o /tmp/precept-cover.png
magick /tmp/precept-cover.png -background '#F6F5F0' -gravity center \
  -extent 1280x640 -strip social-preview.png
```

These assets are tracked so `package.sh` (built from `git archive HEAD`) ships them.
Do not place them under `docs/`, which is gitignored and excluded from bundles.

## Host discovery (OpenCode / Rune side panel)

The OpenCode desktop shell discovers a project icon from fixed candidate paths,
never from `assets/brand/`. It reads the first file that exists and stores it as a
base64 data URI in the `project` row of `~/.local/share/opencode/opencode.db`
(`icon_url`); the sidebar renders it in a 32 px box with `object-fit: cover`, so
the asset must be square and wordmark-free.

Search order, highest priority first (`opencode` CLI bundle, `ProjectIcon.discover`):

1. `assets/app-icon.{svg,png}`, `build/icon.*`, `src-tauri/icons/icon.*`,
   `resources/icon.*`, `icons/icon.*`, `extension/icons/icon.*`
2. `{public/,app/,src/app/,site/public/,}<name>` for `favicon.svg`, `icon.svg`,
   `favicon.png`, `apple-touch-icon.png`, `icon.png`, `favicon.ico`
3. `assets/icon.{svg,png}`, `assets/logo.{svg,png}`, `public/logo.*`, `logo.{svg,png}`

Constraints: regular file, <= 65536 bytes, extension `.svg/.png/.ico/.jpg/.jpeg/.webp`.
A candidate that fails any check is skipped silently. Because `assets/brand/icon.svg`
is not on the list, this repository keeps `assets/icon.svg` as a byte-identical
mirror; `tests/test_invariants.py::test_brand_icon_mirror_for_host_discovery`
enforces the equality, the 64 KiB cap, and the square 512x512 viewBox.

After changing the mark, copy it and force re-discovery (the shell caches a
`project.icon.discovery_version` marker and only rescans when it changes):

```bash
cp assets/brand/icon.svg assets/icon.svg
sqlite3 ~/.local/share/opencode/opencode.db \
  "update kv set value='1' where key='project.icon.discovery_version'"
```

Reload the OpenCode window afterwards: the renderer keeps the project list from
bootstrap.

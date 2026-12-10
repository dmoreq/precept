# Brand Assets

Single source of truth for the Precept identity. The SVGs are canonical; the PNGs
exist only for surfaces that reject SVG (GitHub social preview, repo avatar, favicons).

| File | Size | Use |
| :--- | :--- | :--- |
| `cover.svg` | 1280x480 | README hero banner (8:3), presentations, docs |
| `icon.svg` | 512x512 | Any SVG-capable surface; source for all PNG derivatives |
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

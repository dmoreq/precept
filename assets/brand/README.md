# Brand Assets

Single source of truth for the Precept identity. The SVGs are canonical; the PNGs
exist only for surfaces that reject SVG (GitHub social preview, repo avatar, favicons).

| File | Size | Use |
| :--- | :--- | :--- |
| `cover.svg` | 1280x720 | README hero banner, presentations, docs |
| `icon.svg` | 512x512 | Any SVG-capable surface; source for all PNG derivatives |
| `icon-512.png` | 512x512 | GitHub repository avatar, app-style icons |
| `icon-32.png` | 32x32 | Favicon |
| `social-preview.png` | 1280x640 | GitHub *Settings > Social preview* (upload manually; SVG is rejected) |

Palette: background `#F6F5F0`, ink `#1C1C1E`, accent `#D95D39`.

Regenerate every PNG from the canonical SVGs after editing them:

```bash
cd assets/brand
rsvg-convert -w 512 -h 512 icon.svg -o icon-512.png
rsvg-convert -w 32 -h 32 icon.svg -o icon-32.png
rsvg-convert -w 1280 -h 720 cover.svg -o /tmp/precept-cover.png
magick /tmp/precept-cover.png -gravity center -crop 1280x640+0+0 +repage -strip social-preview.png
```

These assets are tracked so `package.sh` (built from `git archive HEAD`) ships them.
Do not place them under `docs/`, which is gitignored and excluded from bundles.

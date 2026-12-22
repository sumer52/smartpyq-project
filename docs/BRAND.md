# SmartPYQ — Brand & logo usage

The Study Archive identity is an open book inside a Q with an antique-brass bookmark. The dark tile gives the ivory symbol contrast against both dark and light surfaces; the surrounding space stays transparent. The `SmartPYQ` wordmark is live typography, not encoded in an image.

## Colors

- Evergreen ink `#1B2521`: app background, header and install icons.
- Archive green `#28362F`: study surfaces.
- Ivory `#F2EBDD`: paper and brand mark.
- Aged brass `#D7B777`: primary actions, bookmark and selected navigation.

## Asset usage

| Asset | Size | Usage |
| --- | --- | --- |
| `logo.webp`, `logo-light.webp` | 860×860 | Large emblem / intro; both have the same contrast-safe dark tile |
| `logo-mark.webp`, `logo-mark-light.webp` | 256×256 | Shared header, footer, AI assistant, admin, splash, print |
| `logo-128.webp` | 128×128 | Small emblem |
| `favicon-16.png`, `favicon-32.png`, `favicon-48.png`, `favicon.ico` | 16 / 32 / 48 | Browser tabs and bookmarks |
| `icon-192.png`, `icon-512.png`, `icon-maskable-512.png`, `apple-touch-icon.png` | 192 / 512 / 512 / 180 | Installed app and mobile launcher |
| `og-image.jpg` | 1200×630 | Social sharing |

All assets share the same book-and-Q mark. Maintain its aspect ratio, avoid glows or recoloring, and place the mark beside a live wordmark when space allows. A small clear area separates the emblem from surrounding text.

Source: `smartpyq-frontend/brand/logo-master.webp` (1092×1092, original generated design, compressed). The master is outside the public directory. Rebuild all logo/icon assets with `python scripts/build-logos.py` from the frontend directory (requires ImageMagick 7). The social card is a separate designed composition and is not overwritten by the logo resize script.

The shared CSS study backdrop is dark, low contrast, and uses a physical-paper edge motif, with a one-shot entrance and reduced-motion support. It is decorative and non-interactive; it should never replace readable content surfaces.

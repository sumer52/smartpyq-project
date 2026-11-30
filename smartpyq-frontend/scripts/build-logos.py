#!/usr/bin/env python3
"""Rebuild the SmartPYQ logo assets from one master image.

Usage (from smartpyq-frontend/):
    python scripts/build-logos.py                 # reads brand/logo-master.png
    python scripts/build-logos.py path/to/file.png
    python scripts/build-logos.py master.png --out other-dir

Outputs (in public/ by default):
    logo.webp            intro logo + preloaded LCP image, max 1600px wide, quality 95
    logo-128.webp        splash screen mark, 128px wide
    logo-mark.webp       header / footer emblem: robot head on the circular badge, 256px
    logo-light.webp      badge for light surfaces (white paper, PDF, print): ink keyline
    logo-mark-light.webp emblem for light surfaces: ink keyline around the medallion
    favicon-16/32/48.png tab icons at every density, cropped to the robot's head
    favicon.ico          legacy multi-size tab icon (16/32/48)
    icon-192.png          PWA icon
    icon-512.png          PWA icon
    icon-maskable-512.png PWA icon padded for Android's mask
    apple-touch-icon.png 180x180 emblem on the brand dark background (same mark as the PWA icons)
    site.webmanifest     web app manifest referencing the PWA icons

The master should be a PNG (RGBA) with a transparent background, tightly
framed around the badge, and at least 2x the largest place the badge is shown
(430 CSS px in the intro, so 860px wide; 1600px keeps headroom for 3x screens
and print). Keep it in brand/, NOT in public/ — public/ is deployed, and a
multi-megabyte master is exactly the payload 67a23bc removed. Transparent
margins are trimmed automatically.
"""
import argparse
import os
import sys

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

# Field positions of the robot's head inside the badge artwork, as fractions of
# the trimmed logo box (measured from the original badge artwork, x0 y0 x1 y1).
HEAD_BOX = (0.339, 0.134, 0.673, 0.387)
FAVICON_CONTRAST = 1.12
# Emblem mark: the head sits on the badge's own dark disc colour with a warm rim,
# so the mark still reads at 32-56px where the full lockup turns to mush.
MARK_SIZE = 256
MARK_FILL = (36, 19, 13)        # disc colour sampled from the artwork
MARK_RING = (232, 158, 92, 235)  # warm rim, same hue as the artwork's edge
MARK_HEAD_INSET = 0.80

# Light-surface variants: the artwork's cream/gold accents are cut for #14110C
# (their glows read as pale fringe on white), so on paper the silhouette gets a
# hairline ink edge instead. Same pixels otherwise — nothing is recoloured.
KEYLINE_INK = (42, 24, 16)      # #2A1810, the badge's darkest ink
KEYLINE_ALPHA = 200
KEYLINE_PX = 1                  # at the delivered sizes; scales up with width

ICON_BG = (20, 17, 12)        # #14110C, same ground as the manifest
FAVICON_SIZES = (16, 32, 48)
PWA_ICON_SIZES = (192, 512)
PWA_ICON_INSET = 0.92         # "any" icons keep a hair of breathing room
MASKABLE_INSET = 0.72         # Android's mask crops to ~80% of the square
APPLE_BG = (20, 17, 12)  # #14110C, the intro/splash brand background
APPLE_SIZE = 180
# Delivered logo width. The badge is displayed at most 430 CSS px (intro), and
# the splash at 300; 860px covers 2x screens without shipping a 1MB master-sized
# image as the first-visit LCP payload.
MAX_LOGO_WIDTH = 860
# The 512px PWA/Apple icons need a natively drawn emblem or they inherit the
# 256px mark's softness; icons get their own render of the medallion.
ICON_MARK_SIZE = 512
# Largest CSS display of the badge (intro .sp-intro__logo).
LARGEST_CSS_WIDTH = 430


def trim(img):
    """Crop fully transparent margins, keeping a small even pad."""
    alpha = img.getchannel("A")
    if alpha.getextrema()[0] == 255:  # no transparency to trim
        return img
    box = alpha.point(lambda v: 255 if v > 6 else 0).getbbox()
    if not box:
        return img
    pad = max(2, round(0.012 * min(img.size)))
    left = max(0, box[0] - pad)
    top = max(0, box[1] - pad)
    right = min(img.width, box[2] + pad)
    bottom = min(img.height, box[3] + pad)
    return img.crop((left, top, right, bottom))


def square(img, size):
    """Centre img on a transparent square canvas and resize to size."""
    side = max(img.size)
    canvas = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    canvas.alpha_composite(img, ((side - img.width) // 2, (side - img.height) // 2))
    return canvas.resize((size, size), Image.LANCZOS)


def keyline(img, px=KEYLINE_PX, alpha=KEYLINE_ALPHA):
    """Add a hairline ink edge just outside the silhouette (light surfaces).

    On white/paper the artwork's baked-in warm glow is invisible, which leaves
    cream-on-white details without a hard edge; this closes the silhouette the
    way a printer would. Artwork pixels are untouched.
    """
    grow = img.getchannel("A").filter(ImageFilter.MaxFilter(px * 2 + 1))
    # Grow the canvas so the framing and aspect of the dark variant are kept;
    # the artwork itself is placed pixel-for-pixel at (px, px).
    out = Image.new("RGBA", (img.width + 2 * px, img.height + 2 * px), (0, 0, 0, 0))
    edge = Image.new("RGBA", img.size, (*KEYLINE_INK, 0))
    edge.putalpha(grow.point(lambda v: v * alpha // 255))
    out.alpha_composite(edge, (px, px))
    out.alpha_composite(img, (px, px))
    return out


def emblem_mark(head, size=MARK_SIZE):
    """Robot head on a dark disc with a warm rim — the header/footer mark."""
    S = size * 2  # draw at 2x, downsample for clean edges
    canvas = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    glow = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse([2, 2, S - 3, S - 3], fill=(200, 110, 50, 120))
    glow = glow.filter(ImageFilter.GaussianBlur(S * 0.03))
    canvas.alpha_composite(glow)
    ImageDraw.Draw(canvas).ellipse([3, 3, S - 4, S - 4], fill=(*MARK_FILL, 255))

    w, h = head.size
    scale = (S * MARK_HEAD_INSET) / max(w, h)
    face = head.resize((round(w * scale), round(h * scale)), Image.LANCZOS)
    canvas.alpha_composite(face, ((S - face.width) // 2, round((S - face.height) / 2)))

    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).ellipse([3, 3, S - 4, S - 4], fill=255)
    out = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    out.paste(canvas, (0, 0), mask)

    rim = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(rim).ellipse([3, 3, S - 4, S - 4], outline=MARK_RING, width=max(2, round(S * 0.022)))
    out.alpha_composite(rim)
    return out.resize((size, size), Image.LANCZOS)


def emblem_icon(size, inset, mark, bg=ICON_BG):
    """The emblem centred on the brand ground — PWA and Apple touch icons.

    Both platforms must show the same mark, so every home-screen icon goes
    through this one helper rather than one using the badge and one the emblem.
    """
    canvas = Image.new("RGBA", (size, size), (*bg, 255))
    inner = max(1, round(size * inset))
    glyph = mark.resize((inner, inner), Image.LANCZOS)
    canvas.alpha_composite(glyph, ((size - inner) // 2, (size - inner) // 2))
    return canvas.convert("RGB")


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    root = os.path.dirname(here)  # smartpyq-frontend/
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("master", nargs="?", default=os.path.join(root, "brand", "logo-master.png"))
    parser.add_argument("--out", default=os.path.join(root, "public"))
    args = parser.parse_args()

    if not os.path.exists(args.master):
        sys.exit(f"master image not found: {args.master}")
    os.makedirs(args.out, exist_ok=True)

    src = Image.open(args.master).convert("RGBA")
    logo = trim(src)
    w, h = logo.size
    print(f"master {src.size} -> trimmed {w}x{h}")
    needed = LARGEST_CSS_WIDTH * 2
    if w < needed:
        print(f"WARNING: master is {w}px wide; a 2x render of the {LARGEST_CSS_WIDTH}px "
              f"intro needs {needed}px, so the intro/splash will be upscaled. "
              f"Drop in a larger master rather than raising MAX_LOGO_WIDTH.")

    # 1) intro logo / LCP image: never upscale past the master
    out_w = min(MAX_LOGO_WIDTH, w)
    master = logo if out_w == w else logo.resize((out_w, round(h * out_w / w)), Image.LANCZOS)
    master.save(os.path.join(args.out, "logo.webp"), quality=95, method=6)
    print(f"logo.webp           {master.size[0]}x{master.size[1]}")

    # 2) header / footer / splash mark
    small_h = max(1, round(h * 128 / w))
    small = logo.resize((128, small_h), Image.LANCZOS)
    small.save(os.path.join(args.out, "logo-128.webp"), quality=92, method=6)
    print(f"logo-128.webp       {small.size[0]}x{small.size[1]}")

    # 2b) header / footer emblem: head on the circular badge
    head_box = (round(HEAD_BOX[0] * w), round(HEAD_BOX[1] * h),
                round(HEAD_BOX[2] * w), round(HEAD_BOX[3] * h))
    head = logo.crop(head_box)
    head = head.crop(head.getchannel("A").point(lambda v: 255 if v > 6 else 0).getbbox())
    mark = emblem_mark(head)
    mark.save(os.path.join(args.out, "logo-mark.webp"), quality=95, method=6)
    icon_mark = emblem_mark(head, ICON_MARK_SIZE)
    print(f"logo-mark.webp      {mark.size[0]}x{mark.size[1]}")
    print(f"icon emblem         {icon_mark.size[0]}x{icon_mark.size[1]} (for 192/512/180 icons)")

    # 2c) light-surface variants (white paper, PDF, certificates, print):
    # same artwork, hairline ink silhouette so nothing relies on a dark ground.
    px = max(1, round(master.size[0] * KEYLINE_PX / 342))
    light = keyline(master, px=px)
    light.save(os.path.join(args.out, "logo-light.webp"), quality=95, method=6)
    print(f"logo-light.webp     {light.size[0]}x{light.size[1]} (keyline {px}px)")
    mark_light = keyline(mark, px=max(1, round(mark.size[0] * KEYLINE_PX / 342)))
    mark_light.save(os.path.join(args.out, "logo-mark-light.webp"), quality=95, method=6)
    print(f"logo-mark-light.webp {mark_light.size[0]}x{mark_light.size[1]}")

    # 3) favicons: head crop only, so the tab icon stays readable at every size
    hx0, hy0, hx1, hy1 = HEAD_BOX
    head = logo.crop((round(hx0 * w), round(hy0 * h), round(hx1 * w), round(hy1 * h)))
    head = ImageEnhance.Contrast(head).enhance(FAVICON_CONTRAST)
    head_square = square(head, 512)
    for n in FAVICON_SIZES:
        icon = head_square.resize((n, n), Image.LANCZOS)
        icon = icon.filter(ImageFilter.UnsharpMask(radius=0.6, percent=45, threshold=1))
        icon.save(os.path.join(args.out, f"favicon-{n}.png"))
    print("favicon-" + "/".join(str(n) for n in FAVICON_SIZES) + ".png  (head crop)")
    head_square.resize((48, 48), Image.LANCZOS).save(
        os.path.join(args.out, "favicon.ico"), sizes=[(n, n) for n in FAVICON_SIZES])
    print("favicon.ico         " + "/".join(str(n) for n in FAVICON_SIZES))

    # 3b) PWA icons + manifest: the emblem on the brand ground
    for n in PWA_ICON_SIZES:
        emblem_icon(n, PWA_ICON_INSET, icon_mark).save(os.path.join(args.out, f"icon-{n}.png"), optimize=True)
    emblem_icon(max(PWA_ICON_SIZES), MASKABLE_INSET, icon_mark).save(
        os.path.join(args.out, f"icon-maskable-{max(PWA_ICON_SIZES)}.png"), optimize=True)
    print("icon-" + "/".join(str(n) for n in PWA_ICON_SIZES) + ".png + maskable")

    manifest = {
        "name": "SmartPYQ — Previous Year Papers",
        "short_name": "SmartPYQ",
        "description": "AI-powered previous year papers, sorted by topic, frequency and pattern.",
        "start_url": "/",
        "scope": "/",
        "display": "standalone",
        "background_color": "#14110C",
        "theme_color": "#14110C",
        "icons": [
            {"src": "/icon-192.png", "sizes": "192x192", "type": "image/png", "purpose": "any"},
            {"src": "/icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any"},
            {"src": "/icon-maskable-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
        ],
    }
    with open(os.path.join(args.out, "site.webmanifest"), "w", encoding="utf-8") as fh:
        import json
        json.dump(manifest, fh, indent=2, ensure_ascii=False)
        fh.write("\n")
    print("site.webmanifest    " + str(len(manifest["icons"])) + " icons")

    # 4) apple-touch-icon: same emblem-on-brand-ground as the PWA icons, so
    # Android and iOS home screens show the same mark.
    emblem_icon(APPLE_SIZE, PWA_ICON_INSET, icon_mark, bg=APPLE_BG).save(
        os.path.join(args.out, "apple-touch-icon.png"), optimize=True)
    print(f"apple-touch-icon.png {APPLE_SIZE}x{APPLE_SIZE} (emblem on ground)")

    print(f"\nsplash <img>: width=\"128\" height=\"{small.size[1]}\"; "
          f"header/footer mark: width=\"256\" height=\"256\"")


if __name__ == "__main__":
    main()

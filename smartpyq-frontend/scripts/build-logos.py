#!/usr/bin/env python3
"""Rebuild SmartPYQ's Study Archive logo/icon variants with ImageMagick 7.

Usage: python scripts/build-logos.py [master.webp] [--out path]
The master is a square, transparent image in brand/, outside the deployed
public folder. This script does not change the source or the social-card design.
"""
import argparse
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
BG = "#1B2521"

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("master", nargs="?", type=Path, default=ROOT / "brand" / "logo-master.webp")
    parser.add_argument("--out", type=Path, default=ROOT / "public")
    args = parser.parse_args()
    if not args.master.is_file():
        parser.error(f"Master artwork not found: {args.master}")
    magick = shutil.which("magick")
    if not magick:
        parser.error("ImageMagick 7 (magick) is required.")
    args.out.mkdir(parents=True, exist_ok=True)
    def run(*parts):
        subprocess.run([magick, *map(str, parts)], check=True)

    for name, size in [
        ("logo.webp", 860), ("logo-light.webp", 860),
        ("logo-mark.webp", 256), ("logo-mark-light.webp", 256),
        ("logo-128.webp", 128),
    ]:
        run(args.master, "-resize", f"{size}x{size}", "-strip", "-quality", "92", args.out / name)
    for size in (16, 32, 48):
        run(args.master, "-resize", f"{size}x{size}", "-strip", args.out / f"favicon-{size}.png")
    run(*(args.out / f"favicon-{size}.png" for size in (16, 32, 48)), args.out / "favicon.ico")
    for name, size, inner in [
        ("icon-192.png", 192, 176), ("icon-512.png", 512, 471),
        ("icon-maskable-512.png", 512, 368), ("apple-touch-icon.png", 180, 166),
    ]:
        run("-size", f"{size}x{size}", f"xc:{BG}", "(",
            args.master, "-resize", f"{inner}x{inner}", ")", "-gravity", "center",
            "-compose", "over", "-composite", "-alpha", "off", "-strip",
            "-colors", "192", args.out / name)

if __name__ == "__main__":
    main()

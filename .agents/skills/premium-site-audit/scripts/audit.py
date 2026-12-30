#!/usr/bin/env python3
"""First-pass static check. Finds hints only; confirm each one in a browser."""
import pathlib, re, sys

CHECKS = {
    "press feedback (:active)": r":active|active:",
    "keyboard focus (:focus-visible)": r"focus-visible",
    "reduced motion": r"prefers-reduced-motion|motion-reduce|useReducedMotion",
    "loading state": r"skeleton|aria-busy|spinner|isLoading|Suspense",
    "error or status message": r"role=[\"'](?:alert|status)|aria-live",
    "undo or confirm": r"undo|confirm\(|AlertDialog",
    "transitions": r"transition|@keyframes|\.animate\(|framer-motion|motion/react",
    "tabular numbers": r"tabular-nums",
    "empty state": r"empty[-_ ]?state|EmptyState|no results",
}
EXT = {".html", ".css", ".scss", ".js", ".jsx", ".ts", ".tsx", ".vue", ".svelte", ".astro", ".mjs", ".cjs"}
SKIP = {"node_modules", ".git", "dist", "build", ".next", "out", "coverage", ".turbo"}

def main():
    root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ".")
    if not root.exists():
        sys.exit(f"Path not found: {root}")
    paths = [root] if root.is_file() else root.rglob("*")
    files = [
        p for p in paths
        if p.suffix.lower() in EXT and not SKIP.intersection(p.parts) and p.is_file()
    ]
    if not files:
        sys.exit("No web source files found.")
    text = "\n".join(p.read_text(encoding="utf-8", errors="ignore") for p in files)
    found = 0
    for name, rx in CHECKS.items():
        ok = bool(re.search(rx, text, re.I))
        found += ok
        print(("FOUND   " if ok else "MISSING ") + name)
    print(f"\n{found}/{len(CHECKS)} hints found in {len(files)} files. Verify in the browser before scoring.")

if __name__ == "__main__":
    main()

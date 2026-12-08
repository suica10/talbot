#!/usr/bin/env python3
"""TALBOT Phase 2 bake-off: local dataset inventory script.

Counts images, breaks down formats, and inspects header dimensions ONLY
(never decodes pixels or transmits any image data externally).
Outputs a Markdown report.
"""

from __future__ import annotations

import argparse
from collections import defaultdict
from pathlib import Path

from PIL import Image, UnidentifiedImageError

KNOWN_IMAGE_EXTS = {
    ".jpg", ".jpeg", ".png", ".tif", ".tiff", ".webp", ".bmp", ".heic", ".avif", ".jxl",
    ".dng", ".cr2", ".cr3", ".nef", ".nrw", ".arw", ".raf", ".orf", ".rw2", ".pef", ".srw", ".x3f",
}


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Inventory an image directory (counts, formats, header dimensions) and write a Markdown summary."
    )
    p.add_argument("--dir", required=True, type=Path, help="Target directory to inventory.")
    p.add_argument("--out", type=Path, default=Path("inventory.md"), help="Output Markdown path (default: inventory.md).")
    p.add_argument("--no-recursive", action="store_true", help="Do not recurse into subdirectories.")
    return p.parse_args(argv)


def read_header_size(path: Path) -> tuple[int, int] | None:
    """Read image width/height from file header without decoding pixel data."""
    try:
        with Image.open(path) as im:
            return im.size  # lazy header read only; does not call im.load()
    except (UnidentifiedImageError, OSError):
        return None


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if not args.dir.exists() or not args.dir.is_dir():
        raise FileNotFoundError(f"Directory not found: {args.dir}")

    it = args.dir.iterdir() if args.no_recursive else args.dir.rglob("*")
    files = sorted(p for p in it if p.is_file() and p.suffix.lower() in KNOWN_IMAGE_EXTS)

    stats: dict[str, dict[str, object]] = defaultdict(
        lambda: {"count": 0, "bytes": 0, "min_mp": None, "max_mp": None, "dims_read": 0}
    )

    total_bytes = 0
    for p in files:
        ext = p.suffix.lower().lstrip(".")
        sz = p.stat().st_size
        total_bytes += sz
        entry = stats[ext]
        entry["count"] = int(entry["count"]) + 1
        entry["bytes"] = int(entry["bytes"]) + sz

        dims = read_header_size(p)
        if dims is not None:
            w, h = dims
            mp = (w * h) / 1_000_000.0
            entry["dims_read"] = int(entry["dims_read"]) + 1
            entry["min_mp"] = mp if entry["min_mp"] is None else min(float(entry["min_mp"]), mp)
            entry["max_mp"] = mp if entry["max_mp"] is None else max(float(entry["max_mp"]), mp)

    lines = [
        "# Bake-off Dataset Inventory",
        "",
        f"- Target directory: `{args.dir.resolve()}`",
        f"- Recursive: `{not args.no_recursive}`",
        f"- Total image files: **{len(files)}**",
        f"- Total size: **{total_bytes / (1024 * 1024):.2f} MB**",
        "",
        "## Breakdown by Format",
        "",
        "| Format | Count | Total Size (MB) | Header Dims Read | Min MP | Max MP |",
        "| :--- | ---: | ---: | ---: | ---: | ---: |",
    ]

    for ext in sorted(stats.keys()):
        e = stats[ext]
        min_s = f"{float(e['min_mp']):.2f}" if e["min_mp"] is not None else "n/a"
        max_s = f"{float(e['max_mp']):.2f}" if e["max_mp"] is not None else "n/a"
        lines.append(
            f"| `{ext}` | {e['count']} | {int(e['bytes']) / (1024 * 1024):.2f} | {e['dims_read']} | {min_s} | {max_s} |"
        )

    if not stats:
        lines.append("| *(none)* | 0 | 0.00 | 0 | n/a | n/a |")

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"[DONE] Inventoried {len(files)} images -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

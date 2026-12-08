#!/usr/bin/env python3
"""TALBOT Phase 1 synthetic catalog generator.

Duplicates and renames existing RAW files from a source directory into a dedicated
destination directory up to a target count (e.g., 500, 2000, 10000) for darktable
library/catalog scaling benchmarks. Never modifies source files.
"""

from __future__ import annotations

import argparse
import os
import shutil
from pathlib import Path

RAW_EXTS = {
    ".dng", ".cr2", ".cr3", ".nef", ".nrw", ".arw", ".raf", ".orf", ".rw2",
    ".pef", ".srw", ".x3f", ".raw", ".rwl", ".iiq", ".3fr", ".fff", ".jpg", ".jpeg", ".png",
}


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Generate a synthetic RAW catalog (500 / 2000 / 10000 files) in a dedicated directory."
    )
    p.add_argument("--src", required=True, type=Path, help="Source directory containing seed RAW files.")
    p.add_argument("--dst", required=True, type=Path, help="Dedicated destination directory (created if missing).")
    p.add_argument("--count", required=True, type=int, help="Target total file count (e.g., 500, 2000, 10000).")
    p.add_argument("--hardlink", action="store_true", help="Use hardlinks instead of full copies when on same volume.")
    p.add_argument("--include-xmp", action="store_true", help="Also copy/link matching .xmp sidecars if present.")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.count <= 0:
        raise ValueError("--count must be > 0")
    if not args.src.exists() or not args.src.is_dir():
        raise FileNotFoundError(f"Source directory not found: {args.src}")
    if args.src.resolve() == args.dst.resolve():
        raise ValueError("--dst must be a dedicated directory different from --src")

    seeds = sorted(p for p in args.src.iterdir() if p.is_file() and p.suffix.lower() in RAW_EXTS)
    if not seeds:
        raise ValueError(f"No seed RAW/image files found in {args.src}")

    args.dst.mkdir(parents=True, exist_ok=True)
    created = 0
    for i in range(args.count):
        seed = seeds[i % len(seeds)]
        dst_name = f"cat_{i + 1:05d}_{seed.stem}{seed.suffix}"
        dst_path = args.dst / dst_name
        if not dst_path.exists():
            if args.hardlink:
                os.link(seed, dst_path)
            else:
                shutil.copy2(seed, dst_path)
            created += 1

        if args.include_xmp:
            for cand_xmp in (seed.with_suffix(seed.suffix + ".xmp"), seed.with_suffix(".xmp")):
                if cand_xmp.exists():
                    dst_xmp = dst_path.with_suffix(dst_path.suffix + ".xmp")
                    if not dst_xmp.exists():
                        if args.hardlink:
                            os.link(cand_xmp, dst_xmp)
                        else:
                            shutil.copy2(cand_xmp, dst_xmp)
                    break

    print(
        f"[DONE] Catalog ready in {args.dst}: {args.count} target files "
        f"({created} newly created from {len(seeds)} seed(s), mode={'hardlink' if args.hardlink else 'copy'})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

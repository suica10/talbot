#!/usr/bin/env python3
"""TALBOT Phase 1 log parser.

Extracts per-module timings, total export pipeline time, --bench-module timings,
tiling tile counts, actual OpenCL status (detecting silent CPU fallback), and
peak RSS from darktable-cli logs, and appends rows to scores.csv.

CSV columns: file, module, opencl, seconds, tiling_tiles, peak_rss_mb
"""

from __future__ import annotations

import argparse
import csv
import re
from pathlib import Path

META_RE = re.compile(r"^#\s*TALBOT_META\s+(.+)$")
PIXELPIPE_MOD_RE = re.compile(
    r"\[dev_pixelpipe\]\s+took\s+([0-9.]+)\s+secs\s+\([0-9.]+\s+CPU\)\s+\[[^\]]+\]\s+processed\s+[`']([^'`]+)'\s+on\s+(GPU|CPU)"
)
PIXELPIPE_TOTAL_RE = re.compile(
    r"\[dev_process_export\]\s+pixel pipeline processing took\s+([0-9.]+)\s+secs"
)
BENCH_MOD_RE = re.compile(
    r"\[bench module\s+([^\]]+)\]\s+[`']([^'`]+)'\s+takes\s+([0-9.]+)s"
)
TILING_PT_RE = re.compile(
    r"(?:(?:default|process)\s+\*tiled\*\s+(?:cl_)?(?:ptp|roi)|tiling).*?(\d+)\s*x\s*(\d+)\s*tiles"
)
TILING_CPU_RE = re.compile(r"processed\s+[`']([^'`]+)'\s+on\s+CPU\s+\(tiling\)")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Parse darktable-cli -d perf/-d opencl/-d tiling logs and append to scores.csv."
    )
    p.add_argument(
        "--logs",
        required=True,
        type=Path,
        help="Path to a .log file or directory containing .log files (searched recursively).",
    )
    p.add_argument(
        "--csv",
        type=Path,
        default=Path("scores.csv"),
        help="Output CSV path to append rows to (default: scores.csv).",
    )
    return p.parse_args(argv)


def parse_meta(lines: list[str]) -> dict[str, str]:
    meta: dict[str, str] = {}
    for line in lines[:20]:
        m = META_RE.match(line.strip())
        if m:
            for tok in m.group(1).split():
                if "=" in tok:
                    k, v = tok.split("=", 1)
                    meta[k] = v
    return meta


def parse_single_log(log_path: Path) -> list[dict[str, object]]:
    text = log_path.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()
    meta = parse_meta(lines)

    file_name = meta.get("file", log_path.stem)
    req_ocl = meta.get("requested_opencl", "UNKNOWN")
    actual_ocl = meta.get("actual_opencl", req_ocl)
    peak_rss = meta.get("peak_rss_mb", "0")
    mode = meta.get("mode", "")

    # Detect tiling tile counts across log
    total_tiles = 0
    for m in TILING_PT_RE.finditer(text):
        tx, ty = int(m.group(1)), int(m.group(2))
        total_tiles += tx * ty
    if total_tiles == 0 and TILING_CPU_RE.search(text):
        total_tiles = 1

    rows: list[dict[str, object]] = []

    if mode == "bench_module" or BENCH_MOD_RE.search(text):
        for m in BENCH_MOD_RE.finditer(text):
            ctx_str = m.group(1).strip()
            mod = m.group(2).strip()
            secs = float(m.group(3))
            dev_tag = "ON_GPU" if "GPU" in ctx_str else ("ON_FALLBACK_CPU" if req_ocl == "ON" else "OFF")
            rows.append({
                "file": file_name,
                "module": f"bench:{mod}",
                "opencl": dev_tag,
                "seconds": round(secs, 6),
                "tiling_tiles": total_tiles,
                "peak_rss_mb": peak_rss,
            })
        if rows:
            return rows

    for m in PIXELPIPE_MOD_RE.finditer(text):
        secs = float(m.group(1))
        mod = m.group(2).strip()
        dev = m.group(3).strip()
        if req_ocl == "ON":
            ocl_label = "ON_GPU" if dev == "GPU" else "ON_FALLBACK_CPU"
        elif req_ocl == "OFF":
            ocl_label = "OFF"
        else:
            ocl_label = actual_ocl if actual_ocl != "UNKNOWN" else dev
        rows.append({
            "file": file_name,
            "module": mod,
            "opencl": ocl_label,
            "seconds": round(secs, 6),
            "tiling_tiles": total_tiles,
            "peak_rss_mb": peak_rss,
        })

    tot_m = PIXELPIPE_TOTAL_RE.search(text)
    if tot_m:
        rows.append({
            "file": file_name,
            "module": "TOTAL_PIXELPIPE",
            "opencl": actual_ocl,
            "seconds": round(float(tot_m.group(1)), 6),
            "tiling_tiles": total_tiles,
            "peak_rss_mb": peak_rss,
        })

    return rows


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if not args.logs.exists():
        raise FileNotFoundError(f"Logs path not found: {args.logs}")

    log_files = [args.logs] if args.logs.is_file() else sorted(args.logs.rglob("*.log"))
    if not log_files:
        raise ValueError(f"No .log files found under {args.logs}")

    all_rows: list[dict[str, object]] = []
    for lf in log_files:
        all_rows.extend(parse_single_log(lf))

    if not all_rows:
        print("[WARN] No timing entries extracted from logs.")
        return 0

    args.csv.parent.mkdir(parents=True, exist_ok=True)
    file_exists = args.csv.exists() and args.csv.stat().st_size > 0
    fieldnames = ["file", "module", "opencl", "seconds", "tiling_tiles", "peak_rss_mb"]
    with args.csv.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        if not file_exists:
            w.writeheader()
        w.writerows(all_rows)

    print(f"[DONE] Parsed {len(log_files)} log(s), appended {len(all_rows)} rows -> {args.csv}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

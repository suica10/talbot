#!/usr/bin/env python3
"""TALBOT Phase 2 bake-off: mask scoring & overlay generator.

Computes:
  - IoU (Intersection over Union) against reference masks
  - Boundary F-score (default tolerance: 2 px, for hair / fine edges)
  - Visual overlay PNGs (TP=green, FP=red, FN=blue)
  - Appends results to scores.csv
"""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import binary_dilation, binary_erosion


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Compute IoU and 2px boundary F-score against reference masks, generate overlays, and append scores.csv."
    )
    p.add_argument("--pred", required=True, type=Path, help="Predicted mask PNG file or directory.")
    p.add_argument("--ref", required=True, type=Path, help="Reference (ground truth) mask PNG file or directory.")
    p.add_argument("--images", type=Path, default=None, help="Optional source image file or directory for overlay background.")
    p.add_argument("--overlays", type=Path, default=Path("outputs/overlays"), help="Output directory for overlay PNGs (default: outputs/overlays).")
    p.add_argument("--csv", type=Path, default=Path("scores.csv"), help="CSV file to append scores to (default: scores.csv).")
    p.add_argument("--candidate", default="unknown", help="Candidate label for CSV (e.g. A, B, E, F).")
    p.add_argument("--class-name", default="hair", help="Class label for CSV (default: hair).")
    p.add_argument("--threshold", type=int, default=128, help="Mask binarization threshold 0..255 (default: 128).")
    p.add_argument("--tolerance", type=int, default=2, help="Boundary F-score tolerance in pixels (default: 2).")
    return p.parse_args(argv)


def _disk_kernel(radius: int) -> np.ndarray:
    y, x = np.ogrid[-radius : radius + 1, -radius : radius + 1]
    return (x * x + y * y) <= (radius * radius)


def _extract_boundary(mask: np.ndarray) -> np.ndarray:
    if not mask.any():
        return np.zeros_like(mask, dtype=bool)
    eroded = binary_erosion(mask, border_value=0)
    return mask & (~eroded)


def compute_metrics(pred_bin: np.ndarray, ref_bin: np.ndarray, tolerance: int) -> dict[str, float]:
    inter = int(np.logical_and(pred_bin, ref_bin).sum())
    union = int(np.logical_or(pred_bin, ref_bin).sum())
    iou = 1.0 if union == 0 else (inter / union)

    pred_b = _extract_boundary(pred_bin)
    ref_b = _extract_boundary(ref_bin)

    kernel = _disk_kernel(max(0, tolerance))
    pred_dil = binary_dilation(pred_b, structure=kernel) if tolerance > 0 else pred_b
    ref_dil = binary_dilation(ref_b, structure=kernel) if tolerance > 0 else ref_b

    pred_cnt = int(pred_b.sum())
    ref_cnt = int(ref_b.sum())

    if pred_cnt == 0 and ref_cnt == 0:
        prec = rec = f1 = 1.0
    elif pred_cnt == 0 or ref_cnt == 0:
        prec = rec = f1 = 0.0
    else:
        prec = float(np.logical_and(pred_b, ref_dil).sum()) / pred_cnt
        rec = float(np.logical_and(ref_b, pred_dil).sum()) / ref_cnt
        f1 = 0.0 if (prec + rec) == 0 else (2.0 * prec * rec / (prec + rec))

    return {
        "iou": round(iou, 6),
        "boundary_precision": round(prec, 6),
        "boundary_recall": round(rec, 6),
        "boundary_f1": round(f1, 6),
    }


def save_overlay(pred_bin: np.ndarray, ref_bin: np.ndarray, bg_img: Image.Image | None, out_path: Path) -> None:
    h, w = ref_bin.shape
    if bg_img is not None:
        base = np.array(bg_img.convert("RGB").resize((w, h), Image.Resampling.BILINEAR), dtype=np.float32)
    else:
        base = np.full((h, w, 3), 40.0, dtype=np.float32)

    overlay = base.copy()
    tp = pred_bin & ref_bin
    fp = pred_bin & (~ref_bin)
    fn = (~pred_bin) & ref_bin

    alpha = 0.45
    overlay[tp] = base[tp] * (1.0 - alpha) + np.array([0.0, 220.0, 80.0]) * alpha
    overlay[fp] = base[fp] * (1.0 - alpha) + np.array([240.0, 50.0, 50.0]) * alpha
    overlay[fn] = base[fn] * (1.0 - alpha) + np.array([50.0, 140.0, 255.0]) * alpha

    out_path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.clip(overlay, 0, 255).astype(np.uint8), mode="RGB").save(out_path)


def collect_pairs(pred_arg: Path, ref_arg: Path) -> list[tuple[Path, Path]]:
    if not pred_arg.exists():
        raise FileNotFoundError(f"Predicted path not found: {pred_arg}")
    if not ref_arg.exists():
        raise FileNotFoundError(f"Reference path not found: {ref_arg}")
    if pred_arg.is_file() and ref_arg.is_file():
        return [(pred_arg, ref_arg)]
    preds = sorted(p for p in pred_arg.iterdir() if p.is_file() and p.suffix.lower() == ".png")
    pairs: list[tuple[Path, Path]] = []
    for p in preds:
        r = ref_arg / p.name if ref_arg.is_dir() else ref_arg
        if not r.exists():
            raise FileNotFoundError(f"Reference mask not found for {p.name}: expected {r}")
        pairs.append((p, r))
    if not pairs:
        raise ValueError(f"No PNG masks found in {pred_arg}")
    return pairs


def find_source_image(images_arg: Path | None, stem: str) -> Image.Image | None:
    if images_arg is None:
        return None
    if images_arg.is_file():
        return Image.open(images_arg)
    for ext in (".jpg", ".jpeg", ".png", ".tif", ".tiff", ".webp", ".bmp"):
        cand = images_arg / f"{stem}{ext}"
        if cand.exists():
            return Image.open(cand)
    return None


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    pairs = collect_pairs(args.pred, args.ref)

    rows: list[dict[str, object]] = []
    for pred_path, ref_path in pairs:
        ref_img = Image.open(ref_path).convert("L")
        pred_img = Image.open(pred_path).convert("L")
        if pred_img.size != ref_img.size:
            pred_img = pred_img.resize(ref_img.size, Image.Resampling.BILINEAR)

        pred_bin = np.array(pred_img) >= args.threshold
        ref_bin = np.array(ref_img) >= args.threshold
        metrics = compute_metrics(pred_bin, ref_bin, args.tolerance)

        bg = find_source_image(args.images, pred_path.stem)
        ov_path = args.overlays / f"{args.candidate}_{args.class_name}_{pred_path.stem}_overlay.png"
        save_overlay(pred_bin, ref_bin, bg, ov_path)

        row = {
            "candidate": args.candidate,
            "class": args.class_name,
            "image": pred_path.name,
            "tolerance_px": args.tolerance,
            "iou": metrics["iou"],
            "boundary_precision": metrics["boundary_precision"],
            "boundary_recall": metrics["boundary_recall"],
            "boundary_f1": metrics["boundary_f1"],
            "overlay_path": str(ov_path),
        }
        rows.append(row)
        print(
            f"  {pred_path.name}: IoU={metrics['iou']:.4f}, "
            f"BF@{args.tolerance}px={metrics['boundary_f1']:.4f} "
            f"(P={metrics['boundary_precision']:.4f}, R={metrics['boundary_recall']:.4f})"
        )

    args.csv.parent.mkdir(parents=True, exist_ok=True)
    file_exists = args.csv.exists() and args.csv.stat().st_size > 0
    fieldnames = [
        "candidate", "class", "image", "tolerance_px",
        "iou", "boundary_precision", "boundary_recall", "boundary_f1", "overlay_path",
    ]
    with args.csv.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        if not file_exists:
            w.writeheader()
        w.writerows(rows)

    mean_iou = sum(float(r["iou"]) for r in rows) / len(rows)
    mean_bf = sum(float(r["boundary_f1"]) for r in rows) / len(rows)
    print(f"[DONE] Appended {len(rows)} rows to {args.csv} (mean IoU={mean_iou:.4f}, mean BF@{args.tolerance}px={mean_bf:.4f})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

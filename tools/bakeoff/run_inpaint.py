#!/usr/bin/env python3
"""TALBOT Phase 2 bake-off: generative removal runner (Candidate G: LaMa).

Takes image(s) + binary/grayscale mask PNG(s), runs LaMa inpainting, and writes
inpainted PNGs plus timing / peak VRAM logs (inpaint_log.json, inpaint_log.csv).
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import time
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".webp", ".bmp"}


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Run LaMa generative removal (Candidate G) on image + mask pairs."
    )
    p.add_argument("--images", required=True, type=Path, help="Input image file or directory.")
    p.add_argument("--masks", required=True, type=Path, help="Input mask PNG file or directory (matched by stem).")
    p.add_argument("--out", type=Path, default=Path("outputs/inpaint"), help="Output directory (default: outputs/inpaint).")
    p.add_argument("--dilate", type=int, default=0, help="Optional mask dilation radius in pixels before inpainting (default: 0).")
    p.add_argument("--threshold", type=int, default=128, help="Mask binarization threshold 0..255 (default: 128).")
    p.add_argument("--device", choices=["auto", "cuda", "cpu"], default="auto", help="Execution device (default: auto).")
    p.add_argument("--model-path", type=Path, default=None, help="Optional local path to big-lama.pt TorchScript checkpoint.")
    return p.parse_args(argv)


def match_pairs(images_arg: Path, masks_arg: Path) -> list[tuple[Path, Path]]:
    if not images_arg.exists():
        raise FileNotFoundError(f"Images path not found: {images_arg}")
    if not masks_arg.exists():
        raise FileNotFoundError(f"Masks path not found: {masks_arg}")

    if images_arg.is_file() and masks_arg.is_file():
        return [(images_arg, masks_arg)]

    imgs = sorted(p for p in images_arg.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_EXTS) if images_arg.is_dir() else [images_arg]
    pairs: list[tuple[Path, Path]] = []
    for img in imgs:
        if masks_arg.is_file():
            pairs.append((img, masks_arg))
            continue
        candidates = [
            masks_arg / f"{img.stem}.png",
            masks_arg / f"{img.stem}_mask.png",
        ]
        found = next((c for c in candidates if c.exists()), None)
        if not found:
            raise FileNotFoundError(f"Mask not found for {img.name} in {masks_arg} (tried {[c.name for c in candidates]})")
        pairs.append((img, found))
    if not pairs:
        raise ValueError(f"No image/mask pairs matched in {images_arg}")
    return pairs


def prepare_mask(mask_path: Path, size: tuple[int, int], threshold: int, dilate_px: int) -> Image.Image:
    m = Image.open(mask_path).convert("L")
    if m.size != size:
        m = m.resize(size, Image.Resampling.NEAREST)
    arr = np.array(m) >= threshold
    if dilate_px > 0:
        from scipy.ndimage import binary_dilation

        arr = binary_dilation(arr, iterations=dilate_px)
    return Image.fromarray((arr.astype(np.uint8) * 255), mode="L")


DEFAULT_LAMA_URL = (
    "https://github.com/enesmsahin/simple-lama-inpainting/releases/download/v0.1.0/big-lama.pt"
)


def resolve_lama_checkpoint(model_path: Path | None) -> Path:
    if model_path is not None:
        if not model_path.exists():
            raise FileNotFoundError(f"LaMa checkpoint not found: {model_path}")
        return model_path
    env_path = os.environ.get("LAMA_MODEL")
    if env_path:
        p = Path(env_path)
        if not p.exists():
            raise FileNotFoundError(f"LAMA_MODEL checkpoint not found: {p}")
        return p

    import torch

    hub_dir = Path(torch.hub.get_dir()) / "checkpoints"
    hub_dir.mkdir(parents=True, exist_ok=True)
    ckpt = hub_dir / "big-lama.pt"
    if not ckpt.exists():
        print(f"[Candidate G / LaMa] Downloading big-lama.pt -> {ckpt} (~200 MB)...")
        torch.hub.download_url_to_file(DEFAULT_LAMA_URL, str(ckpt), progress=True)
    return ckpt


def run_lama_inference(model, pil_img: Image.Image, pil_mask: Image.Image, device: str) -> Image.Image:
    import torch

    img_np = np.array(pil_img.convert("RGB"), dtype=np.float32) / 255.0
    mask_np = (np.array(pil_mask.convert("L"), dtype=np.float32) >= 128.0).astype(np.float32)

    orig_h, orig_w = img_np.shape[:2]
    pad_h = (8 - (orig_h % 8)) % 8
    pad_w = (8 - (orig_w % 8)) % 8
    if pad_h > 0 or pad_w > 0:
        img_np = np.pad(img_np, ((0, pad_h), (0, pad_w), (0, 0)), mode="symmetric")
        mask_np = np.pad(mask_np, ((0, pad_h), (0, pad_w)), mode="symmetric")

    img_t = torch.from_numpy(img_np).permute(2, 0, 1).unsqueeze(0).to(device)
    mask_t = torch.from_numpy(mask_np).unsqueeze(0).unsqueeze(0).to(device)

    with torch.inference_mode():
        out_t = model(img_t, mask_t)
    out_np = out_t[0].permute(1, 2, 0).detach().cpu().numpy()
    out_np = np.clip(out_np[:orig_h, :orig_w], 0.0, 255.0)
    if out_np.max() <= 1.0:
        out_np = out_np * 255.0
    return Image.fromarray(out_np.round().astype(np.uint8), mode="RGB")


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    pairs = match_pairs(args.images, args.masks)

    import torch

    device = "cuda" if (args.device == "auto" and torch.cuda.is_available()) else ("cpu" if args.device == "auto" else args.device)
    if device == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("--device cuda requested, but torch.cuda.is_available() is False.")

    ckpt_path = resolve_lama_checkpoint(args.model_path)
    print(f"[Candidate G / LaMa] Loading TorchScript model ({ckpt_path}) on {device}...")
    model = torch.jit.load(str(ckpt_path), map_location=device)
    model.eval()

    args.out.mkdir(parents=True, exist_ok=True)
    records: list[dict[str, Any]] = []

    for img_path, mask_path in pairs:
        pil_img = Image.open(img_path).convert("RGB")
        pil_mask = prepare_mask(mask_path, pil_img.size, args.threshold, args.dilate)

        if device == "cuda":
            torch.cuda.synchronize()
            torch.cuda.reset_peak_memory_stats()

        t0 = time.perf_counter()
        result = run_lama_inference(model, pil_img, pil_mask, device)
        if device == "cuda":
            torch.cuda.synchronize()
            vram = round(torch.cuda.max_memory_allocated() / (1024 * 1024), 2)
        else:
            vram = 0.0
        elapsed = round(time.perf_counter() - t0, 4)

        out_img = args.out / f"{img_path.stem}_inpainted.png"
        result.save(out_img)
        records.append({
            "candidate": "G",
            "model": f"big-lama ({ckpt_path.name})",
            "image": img_path.name,
            "mask": mask_path.name,
            "width": pil_img.width,
            "height": pil_img.height,
            "output_path": str(out_img),
            "elapsed_sec": elapsed,
            "peak_vram_mb": vram,
            "device": device,
            "status": "ok",
        })
        print(f"  [OK] {img_path.name} -> {out_img.name} ({elapsed:.3f}s, {vram} MB VRAM)")

    json_path = args.out / "inpaint_log.json"
    csv_path = args.out / "inpaint_log.csv"
    json_path.write_text(json.dumps(records, indent=2, ensure_ascii=False), encoding="utf-8")
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(records[0].keys()))
        w.writeheader()
        w.writerows(records)
    print(f"[DONE] Wrote {len(records)} records -> {json_path} & {csv_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

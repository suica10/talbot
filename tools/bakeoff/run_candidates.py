#!/usr/bin/env python3
"""TALBOT Phase 2 bake-off: segmentation & matting candidate runner (A / B / E / F).

Candidates:
  A: SAM 3.1 (text-prompted, Hugging Face gated weights; requires HF_TOKEN env var)
  B: GroundingDINO (tiny/base) -> SAM 2.1 (base-plus)
  E: SAM 2.1 click-prompted baseline
  F: Winner of A or B + ViTMatte (hair boundary refinement)

Outputs:
  - Mask PNGs (uint8, 0..255) under <out>/<candidate>/<class>/<variant>/
  - Execution logs: <out>/run_log.json and <out>/run_log.csv (elapsed_sec, peak_vram_mb)
"""

from __future__ import annotations

import argparse
import csv
import gc
import json
import os
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".webp", ".bmp"}


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Run TALBOT bake-off segmentation candidates (A, B, E, F) and record timing/VRAM."
    )
    p.add_argument(
        "--images",
        required=True,
        type=Path,
        help="Input image file or directory of images.",
    )
    p.add_argument(
        "--classes",
        default="hair",
        help="Comma-separated target class names defined in --prompts (default: hair).",
    )
    p.add_argument(
        "--prompts",
        type=Path,
        default=Path(__file__).with_name("prompts.json"),
        help="Path to JSON prompt configuration file (default: tools/bakeoff/prompts.json).",
    )
    p.add_argument(
        "--prompt-variant",
        default="all",
        help="Prompt variant index (0, 1, 2, ...) or 'all' (default: all).",
    )
    p.add_argument(
        "--candidates",
        default="B,E",
        help="Comma-separated candidates to run from {A,B,E,F} (default: B,E).",
    )
    p.add_argument(
        "--out",
        type=Path,
        default=Path("outputs/candidates"),
        help="Output root directory for masks and logs (default: outputs/candidates).",
    )
    p.add_argument(
        "--clicks",
        type=Path,
        default=None,
        help="Optional JSON file for Candidate E clicks: {filename: {class: [[x, y, label], ...]}}.",
    )
    p.add_argument(
        "--base-mask-dir",
        type=Path,
        default=None,
        help="Optional directory of base masks for Candidate F (ViTMatte). If omitted, uses A/B output from this run.",
    )
    p.add_argument(
        "--gdino-model",
        default="IDEA-Research/grounding-dino-tiny",
        help="GroundingDINO model ID for Candidate B (default: IDEA-Research/grounding-dino-tiny).",
    )
    p.add_argument(
        "--sam2-model",
        default="facebook/sam2.1-hiera-base-plus",
        help="SAM 2.1 model ID for Candidates B and E (default: facebook/sam2.1-hiera-base-plus).",
    )
    p.add_argument(
        "--sam3-model",
        default="facebook/sam3.1",
        help="SAM 3.1 gated model ID for Candidate A (default: facebook/sam3.1).",
    )
    p.add_argument(
        "--vitmatte-model",
        default="hustvl/vitmatte-small-composition-1k",
        help="ViTMatte model ID for Candidate F (default: hustvl/vitmatte-small-composition-1k).",
    )
    p.add_argument("--box-threshold", type=float, default=0.30, help="GroundingDINO box threshold (default: 0.30).")
    p.add_argument("--text-threshold", type=float, default=0.25, help="GroundingDINO text threshold (default: 0.25).")
    p.add_argument("--trimap-erode", type=int, default=10, help="Trimap foreground erosion radius in px for F (default: 10).")
    p.add_argument("--trimap-dilate", type=int, default=20, help="Trimap unknown dilation radius in px for F (default: 20).")
    p.add_argument(
        "--device",
        choices=["auto", "cuda", "cpu"],
        default="auto",
        help="Execution device (default: auto).",
    )
    p.add_argument(
        "--dtype",
        choices=["auto", "fp16", "bf16", "fp32"],
        default="auto",
        help="Model precision (default: auto -> fp16 on CUDA, fp32 on CPU).",
    )
    return p.parse_args(argv)


def collect_images(path: Path) -> list[Path]:
    if not path.exists():
        raise FileNotFoundError(f"Input path does not exist: {path}")
    if path.is_file():
        return [path]
    imgs = sorted(p for p in path.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_EXTS)
    if not imgs:
        raise ValueError(f"No supported images found in: {path}")
    return imgs


def load_prompts(path: Path, classes: list[str], variant_spec: str) -> dict[str, list[str]]:
    if not path.exists():
        raise FileNotFoundError(f"Prompt config not found: {path}")
    data = json.loads(path.read_text(encoding="utf-8"))
    cls_map = data.get("classes", data)
    selected: dict[str, list[str]] = {}
    for cls in classes:
        if cls not in cls_map or not cls_map[cls]:
            raise ValueError(f"Class '{cls}' not found in prompt config {path}. Available: {sorted(cls_map.keys())}")
        variants = list(cls_map[cls])
        if variant_spec == "all":
            selected[cls] = variants
        else:
            idx = int(variant_spec)
            if idx < 0 or idx >= len(variants):
                raise ValueError(f"--prompt-variant {idx} out of range for class '{cls}' (len={len(variants)})")
            selected[cls] = [variants[idx]]
    return selected


def resolve_device_dtype(device_arg: str, dtype_arg: str):
    import torch

    device = "cuda" if (device_arg == "auto" and torch.cuda.is_available()) else ("cpu" if device_arg == "auto" else device_arg)
    if device == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("--device cuda requested, but torch.cuda.is_available() is False.")
    if dtype_arg == "fp32" or device == "cpu":
        dtype = torch.float32
    elif dtype_arg == "bf16":
        dtype = torch.bfloat16
    elif dtype_arg == "fp16":
        dtype = torch.float16
    else:
        dtype = torch.float16
    return device, dtype


def reset_vram(device: str) -> None:
    import torch

    if device == "cuda":
        torch.cuda.synchronize()
        torch.cuda.reset_peak_memory_stats()


def peak_vram_mb(device: str) -> float:
    import torch

    if device == "cuda":
        torch.cuda.synchronize()
        return round(torch.cuda.max_memory_allocated() / (1024 * 1024), 2)
    return 0.0


def cleanup_gpu() -> None:
    import torch

    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()


def save_mask_png(mask_float: np.ndarray, out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    arr = np.clip(mask_float, 0.0, 1.0)
    img = Image.fromarray((arr * 255.0).round().astype(np.uint8), mode="L")
    img.save(out_path)


def run_candidate_a(
    args: argparse.Namespace,
    images: list[Path],
    prompts: dict[str, list[str]],
    device: str,
    dtype,
) -> list[dict[str, Any]]:
    """Candidate A: SAM 3.1 (HF gated weights). Never logs in or accepts licenses automatically."""
    from huggingface_hub import HfApi
    from huggingface_hub.errors import GatedRepoError, HfHubHTTPError, RepositoryNotFoundError

    records: list[dict[str, Any]] = []
    hf_token = os.environ.get("HF_TOKEN") or os.environ.get("HUGGING_FACE_HUB_TOKEN")

    def _skip(reason: str) -> list[dict[str, Any]]:
        print(f"[Candidate A] 未取得: {args.sam3_model} ({reason}) — Candidate A をスキップし他候補を続行します。", file=sys.stderr)
        for img_path in images:
            for cls, variants in prompts.items():
                for v_idx, prompt_text in enumerate(variants):
                    records.append({
                        "candidate": "A",
                        "model": args.sam3_model,
                        "image": img_path.name,
                        "class": cls,
                        "variant_idx": v_idx,
                        "prompt": prompt_text,
                        "mask_path": "",
                        "elapsed_sec": 0.0,
                        "peak_vram_mb": 0.0,
                        "device": device,
                        "status": "skipped_unacquired",
                        "note": reason,
                    })
        return records

    if not hf_token:
        return _skip("HF_TOKEN 環境変数が未設定のためゲート付き重みにアクセスできません")

    try:
        api = HfApi(token=hf_token)
        api.model_info(args.sam3_model)
    except GatedRepoError:
        return _skip("Hugging Face リポジトリのライセンス同意が未完了です")
    except (RepositoryNotFoundError, HfHubHTTPError) as exc:
        return _skip(f"HF リポジトリ参照失敗 ({exc.__class__.__name__}: {exc})")
    except Exception as exc:
        return _skip(f"モデル確認エラー ({exc})")

    # Try loading SAM 3.1 via transformers AutoProcessor / AutoModel (when supported)
    try:
        import torch
        from transformers import AutoModel, AutoProcessor

        processor = AutoProcessor.from_pretrained(args.sam3_model, token=hf_token)
        model = AutoModel.from_pretrained(args.sam3_model, token=hf_token, torch_dtype=dtype).to(device)
        model.eval()
    except Exception as exc:
        return _skip(f"重み未取得または現行 transformers 未対応 ({exc})")

    for img_path in images:
        pil_img = Image.open(img_path).convert("RGB")
        w, h = pil_img.size
        for cls, variants in prompts.items():
            for v_idx, prompt_text in enumerate(variants):
                reset_vram(device)
                t0 = time.perf_counter()
                try:
                    inputs = processor(images=pil_img, text=prompt_text, return_tensors="pt").to(device)
                    with torch.inference_mode():
                        outputs = model(**inputs)
                    # Generic mask extraction for text-prompted SAM variants
                    if hasattr(processor, "post_process_masks") and hasattr(outputs, "pred_masks"):
                        masks = processor.post_process_masks(
                            outputs.pred_masks.cpu(),
                            inputs["original_sizes"].cpu(),
                        )
                        m = masks[0].float().sigmoid().numpy()
                        while m.ndim > 2:
                            m = m.max(axis=0)
                    else:
                        m = np.zeros((h, w), dtype=np.float32)
                    elapsed = round(time.perf_counter() - t0, 4)
                    vram = peak_vram_mb(device)
                    out_mask = args.out / "A" / cls / f"v{v_idx}" / f"{img_path.stem}.png"
                    save_mask_png(m, out_mask)
                    records.append({
                        "candidate": "A",
                        "model": args.sam3_model,
                        "image": img_path.name,
                        "class": cls,
                        "variant_idx": v_idx,
                        "prompt": prompt_text,
                        "mask_path": str(out_mask),
                        "elapsed_sec": elapsed,
                        "peak_vram_mb": vram,
                        "device": device,
                        "status": "ok",
                        "note": "",
                    })
                except Exception as exc:
                    elapsed = round(time.perf_counter() - t0, 4)
                    records.append({
                        "candidate": "A",
                        "model": args.sam3_model,
                        "image": img_path.name,
                        "class": cls,
                        "variant_idx": v_idx,
                        "prompt": prompt_text,
                        "mask_path": "",
                        "elapsed_sec": elapsed,
                        "peak_vram_mb": peak_vram_mb(device),
                        "device": device,
                        "status": "error",
                        "note": str(exc),
                    })
    del model, processor
    cleanup_gpu()
    return records


def _load_sam2(model_id: str, device: str, dtype):
    from transformers import Sam2Model, Sam2Processor

    processor = Sam2Processor.from_pretrained(model_id)
    model = Sam2Model.from_pretrained(model_id, torch_dtype=dtype).to(device)
    model.eval()
    return processor, model


def run_candidate_b(
    args: argparse.Namespace,
    images: list[Path],
    prompts: dict[str, list[str]],
    device: str,
    dtype,
) -> list[dict[str, Any]]:
    """Candidate B: GroundingDINO -> SAM 2.1."""
    import torch
    from transformers import AutoModelForZeroShotObjectDetection, AutoProcessor

    print(f"[Candidate B] Loading GroundingDINO ({args.gdino_model}) and SAM 2.1 ({args.sam2_model}) on {device}...")
    gd_proc = AutoProcessor.from_pretrained(args.gdino_model)
    gd_model = AutoModelForZeroShotObjectDetection.from_pretrained(args.gdino_model).to(device)
    gd_model.eval()

    sam_proc, sam_model = _load_sam2(args.sam2_model, device, dtype)

    records: list[dict[str, Any]] = []
    for img_path in images:
        pil_img = Image.open(img_path).convert("RGB")
        w, h = pil_img.size
        for cls, variants in prompts.items():
            for v_idx, prompt_text in enumerate(variants):
                gd_text = prompt_text.strip().lower()
                if not gd_text.endswith("."):
                    gd_text += "."
                reset_vram(device)
                t0 = time.perf_counter()
                try:
                    gd_inputs = gd_proc(images=pil_img, text=gd_text, return_tensors="pt").to(device)
                    with torch.inference_mode():
                        gd_outputs = gd_model(**gd_inputs)
                    det = gd_proc.post_process_grounded_object_detection(
                        gd_outputs,
                        gd_inputs.input_ids,
                        threshold=args.box_threshold,
                        text_threshold=args.text_threshold,
                        target_sizes=[(h, w)],
                    )[0]
                    boxes = det["boxes"].detach().cpu().tolist()

                    if boxes:
                        # SAM 2.1 expects input_boxes as [batch, num_boxes, 4]
                        sam_inputs = sam_proc(
                            images=pil_img,
                            input_boxes=[boxes],
                            return_tensors="pt",
                        ).to(device)
                        if dtype != torch.float32 and "pixel_values" in sam_inputs:
                            sam_inputs["pixel_values"] = sam_inputs["pixel_values"].to(dtype=dtype)
                        with torch.inference_mode():
                            sam_outputs = sam_model(**sam_inputs, multimask_output=False)
                        post_masks = sam_proc.post_process_masks(
                            sam_outputs.pred_masks.cpu(),
                            sam_inputs["original_sizes"].cpu(),
                        )[0]
                        m = post_masks.float().numpy()
                        # Reduce [N, 1, H, W] -> [H, W]
                        while m.ndim > 2:
                            m = m.max(axis=0)
                        # post_process_masks returns binary/bool or logits depending on version
                        if m.max() > 1.0 or m.min() < 0.0:
                            m = 1.0 / (1.0 + np.exp(-m))
                        note = f"boxes={len(boxes)}"
                    else:
                        m = np.zeros((h, w), dtype=np.float32)
                        note = "boxes=0 (empty mask)"

                    elapsed = round(time.perf_counter() - t0, 4)
                    vram = peak_vram_mb(device)
                    out_mask = args.out / "B" / cls / f"v{v_idx}" / f"{img_path.stem}.png"
                    save_mask_png(m, out_mask)
                    records.append({
                        "candidate": "B",
                        "model": f"{args.gdino_model} -> {args.sam2_model}",
                        "image": img_path.name,
                        "class": cls,
                        "variant_idx": v_idx,
                        "prompt": prompt_text,
                        "mask_path": str(out_mask),
                        "elapsed_sec": elapsed,
                        "peak_vram_mb": vram,
                        "device": device,
                        "status": "ok",
                        "note": note,
                    })
                except Exception as exc:
                    elapsed = round(time.perf_counter() - t0, 4)
                    records.append({
                        "candidate": "B",
                        "model": f"{args.gdino_model} -> {args.sam2_model}",
                        "image": img_path.name,
                        "class": cls,
                        "variant_idx": v_idx,
                        "prompt": prompt_text,
                        "mask_path": "",
                        "elapsed_sec": elapsed,
                        "peak_vram_mb": peak_vram_mb(device),
                        "device": device,
                        "status": "error",
                        "note": str(exc),
                    })

    del gd_model, gd_proc, sam_model, sam_proc
    cleanup_gpu()
    return records


def run_candidate_e(
    args: argparse.Namespace,
    images: list[Path],
    classes: list[str],
    device: str,
    dtype,
) -> list[dict[str, Any]]:
    """Candidate E: SAM 2.1 click-prompted baseline."""
    import torch

    clicks_map: dict[str, Any] = {}
    if args.clicks:
        clicks_map = json.loads(args.clicks.read_text(encoding="utf-8"))

    print(f"[Candidate E] Loading SAM 2.1 ({args.sam2_model}) on {device}...")
    sam_proc, sam_model = _load_sam2(args.sam2_model, device, dtype)

    records: list[dict[str, Any]] = []
    for img_path in images:
        pil_img = Image.open(img_path).convert("RGB")
        w, h = pil_img.size
        for cls in classes:
            pts_spec = clicks_map.get(img_path.name, {}).get(cls)
            if pts_spec:
                pts = [[float(p[0]), float(p[1])] for p in pts_spec]
                labels = [int(p[2]) for p in pts_spec]
                note = f"clicks={len(pts)}"
            else:
                pts = [[w / 2.0, h / 2.0]]
                labels = [1]
                note = "clicks=1 (center fallback)"

            reset_vram(device)
            t0 = time.perf_counter()
            try:
                sam_inputs = sam_proc(
                    images=pil_img,
                    input_points=[[pts]],
                    input_labels=[[labels]],
                    return_tensors="pt",
                ).to(device)
                if dtype != torch.float32 and "pixel_values" in sam_inputs:
                    sam_inputs["pixel_values"] = sam_inputs["pixel_values"].to(dtype=dtype)
                with torch.inference_mode():
                    sam_outputs = sam_model(**sam_inputs, multimask_output=True)
                post_masks = sam_proc.post_process_masks(
                    sam_outputs.pred_masks.cpu(),
                    sam_inputs["original_sizes"].cpu(),
                )[0]
                iou_scores = sam_outputs.iou_scores.detach().cpu().numpy().reshape(-1)
                best_idx = int(np.argmax(iou_scores))
                m = post_masks[0, best_idx].float().numpy()
                if m.max() > 1.0 or m.min() < 0.0:
                    m = 1.0 / (1.0 + np.exp(-m))

                elapsed = round(time.perf_counter() - t0, 4)
                vram = peak_vram_mb(device)
                out_mask = args.out / "E" / cls / "clicks" / f"{img_path.stem}.png"
                save_mask_png(m, out_mask)
                records.append({
                    "candidate": "E",
                    "model": args.sam2_model,
                    "image": img_path.name,
                    "class": cls,
                    "variant_idx": 0,
                    "prompt": f"click:{pts}",
                    "mask_path": str(out_mask),
                    "elapsed_sec": elapsed,
                    "peak_vram_mb": vram,
                    "device": device,
                    "status": "ok",
                    "note": f"{note}, best_iou={iou_scores[best_idx]:.3f}",
                })
            except Exception as exc:
                elapsed = round(time.perf_counter() - t0, 4)
                records.append({
                    "candidate": "E",
                    "model": args.sam2_model,
                    "image": img_path.name,
                    "class": cls,
                    "variant_idx": 0,
                    "prompt": f"click:{pts}",
                    "mask_path": "",
                    "elapsed_sec": elapsed,
                    "peak_vram_mb": peak_vram_mb(device),
                    "device": device,
                    "status": "error",
                    "note": str(exc),
                })

    del sam_model, sam_proc
    cleanup_gpu()
    return records


def _mask_to_trimap(mask_u8: np.ndarray, erode_px: int, dilate_px: int) -> Image.Image:
    from scipy.ndimage import binary_dilation, binary_erosion

    fg_bin = mask_u8 >= 128
    if fg_bin.any():
        fg = binary_erosion(fg_bin, iterations=max(1, erode_px))
        bg_zone = binary_dilation(fg_bin, iterations=max(1, dilate_px))
    else:
        fg = np.zeros_like(fg_bin)
        bg_zone = np.zeros_like(fg_bin)
    trimap = np.zeros_like(mask_u8, dtype=np.uint8)
    trimap[bg_zone] = 128
    trimap[fg] = 255
    return Image.fromarray(trimap, mode="L")


def run_candidate_f(
    args: argparse.Namespace,
    images: list[Path],
    classes: list[str],
    prior_records: list[dict[str, Any]],
    device: str,
    dtype,
) -> list[dict[str, Any]]:
    """Candidate F: Winner of A/B (or --base-mask-dir) + ViTMatte refinement."""
    import torch
    from transformers import VitMatteForImageMatting, VitMatteImageProcessor

    print(f"[Candidate F] Loading ViTMatte ({args.vitmatte_model}) on {device}...")
    proc = VitMatteImageProcessor.from_pretrained(args.vitmatte_model)
    model = VitMatteForImageMatting.from_pretrained(args.vitmatte_model, torch_dtype=dtype).to(device)
    model.eval()

    records: list[dict[str, Any]] = []
    for img_path in images:
        pil_img = Image.open(img_path).convert("RGB")
        for cls in classes:
            base_mask_path: Path | None = None
            if args.base_mask_dir:
                cand_path = args.base_mask_dir / f"{img_path.stem}.png"
                if cand_path.exists():
                    base_mask_path = cand_path
            else:
                for r in prior_records:
                    if r["candidate"] in ("A", "B") and r["image"] == img_path.name and r["class"] == cls and r["status"] == "ok" and r["mask_path"]:
                        base_mask_path = Path(r["mask_path"])
                        break

            if not base_mask_path or not base_mask_path.exists():
                records.append({
                    "candidate": "F",
                    "model": args.vitmatte_model,
                    "image": img_path.name,
                    "class": cls,
                    "variant_idx": 0,
                    "prompt": "vitmatte",
                    "mask_path": "",
                    "elapsed_sec": 0.0,
                    "peak_vram_mb": 0.0,
                    "device": device,
                    "status": "skipped_no_base_mask",
                    "note": "No base mask from A/B or --base-mask-dir",
                })
                continue

            reset_vram(device)
            t0 = time.perf_counter()
            try:
                base_u8 = np.array(Image.open(base_mask_path).convert("L"))
                trimap = _mask_to_trimap(base_u8, args.trimap_erode, args.trimap_dilate)
                inputs = proc(images=pil_img, trimaps=trimap, return_tensors="pt").to(device)
                if dtype != torch.float32 and "pixel_values" in inputs:
                    inputs["pixel_values"] = inputs["pixel_values"].to(dtype=dtype)
                with torch.inference_mode():
                    outputs = model(**inputs)
                alpha = outputs.alphas[0, 0].detach().float().cpu().numpy()
                alpha = alpha[: pil_img.height, : pil_img.width]
                elapsed = round(time.perf_counter() - t0, 4)
                vram = peak_vram_mb(device)
                out_mask = args.out / "F" / cls / "refined" / f"{img_path.stem}.png"
                save_mask_png(alpha, out_mask)
                records.append({
                    "candidate": "F",
                    "model": args.vitmatte_model,
                    "image": img_path.name,
                    "class": cls,
                    "variant_idx": 0,
                    "prompt": f"base:{base_mask_path.name}",
                    "mask_path": str(out_mask),
                    "elapsed_sec": elapsed,
                    "peak_vram_mb": vram,
                    "device": device,
                    "status": "ok",
                    "note": f"erode={args.trimap_erode},dilate={args.trimap_dilate}",
                })
            except Exception as exc:
                elapsed = round(time.perf_counter() - t0, 4)
                records.append({
                    "candidate": "F",
                    "model": args.vitmatte_model,
                    "image": img_path.name,
                    "class": cls,
                    "variant_idx": 0,
                    "prompt": "vitmatte",
                    "mask_path": "",
                    "elapsed_sec": elapsed,
                    "peak_vram_mb": peak_vram_mb(device),
                    "device": device,
                    "status": "error",
                    "note": str(exc),
                })

    del model, proc
    cleanup_gpu()
    return records


def write_logs(out_dir: Path, records: list[dict[str, Any]]) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / "run_log.json"
    csv_path = out_dir / "run_log.csv"
    json_path.write_text(json.dumps(records, indent=2, ensure_ascii=False), encoding="utf-8")
    fieldnames = [
        "candidate", "model", "image", "class", "variant_idx",
        "prompt", "mask_path", "elapsed_sec", "peak_vram_mb", "device", "status", "note",
    ]
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(records)
    print(f"[DONE] Wrote {len(records)} records -> {json_path} & {csv_path}")


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    classes = [c.strip() for c in args.classes.split(",") if c.strip()]
    candidates = [c.strip().upper() for c in args.candidates.split(",") if c.strip()]
    invalid = [c for c in candidates if c not in {"A", "B", "E", "F"}]
    if invalid:
        raise ValueError(f"Unsupported candidate(s): {invalid}. Choose from A, B, E, F.")

    images = collect_images(args.images)
    prompts = load_prompts(args.prompts, classes, args.prompt_variant)
    device, dtype = resolve_device_dtype(args.device, args.dtype)

    all_records: list[dict[str, Any]] = []
    if "A" in candidates:
        all_records.extend(run_candidate_a(args, images, prompts, device, dtype))
    if "B" in candidates:
        all_records.extend(run_candidate_b(args, images, prompts, device, dtype))
    if "E" in candidates:
        all_records.extend(run_candidate_e(args, images, classes, device, dtype))
    if "F" in candidates:
        all_records.extend(run_candidate_f(args, images, classes, all_records, device, dtype))

    write_logs(args.out, all_records)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

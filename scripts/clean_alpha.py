import argparse
import ctypes
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image
from scipy.ndimage import (
    binary_dilation,
    distance_transform_edt,
    gaussian_filter,
    label,
)

SUPPORTED_EXTS = {".png", ".webp", ".tga"}


def collect_targets(inputs: list[str], recursive: bool) -> list[Path]:
    targets: list[Path] = []
    seen: set[Path] = set()
    for raw in inputs:
        p = Path(raw)
        if p.is_file():
            resolved = p.resolve()
            if resolved not in seen:
                seen.add(resolved)
                targets.append(p)
        elif p.is_dir():
            it = p.rglob("*") if recursive else p.glob("*")
            for child in sorted(it):
                if child.is_file() and child.suffix.lower() in SUPPORTED_EXTS:
                    # 跳过已经生成过的 _clean 文件，避免重复套娃
                    if child.stem.endswith("_clean"):
                        continue
                    resolved = child.resolve()
                    if resolved not in seen:
                        seen.add(resolved)
                        targets.append(child)
    return targets


def inspect_rgba(arr: np.ndarray, threshold: int = 3) -> dict[str, Any]:
    rgb = arr[..., :3]
    a = arr[..., 3]

    a0_mask = a == 0
    a0_count = int(a0_mask.sum())
    a0_nonblack = int((a0_mask & np.any(rgb != 0, axis=-1)).sum())

    fg_core = a >= 16
    if fg_core.any():
        labeled, _ = label(a > 0)
        keep_labels = np.unique(labeled[fg_core])
        connected_fg = np.isin(labeled, keep_labels[keep_labels > 0])
        disconnected_specks = int(((a > 0) & (~connected_fg)).sum())
        low_noise = int(((a >= 1) & (a <= threshold) & (~connected_fg)).sum())
    else:
        disconnected_specks = int((a > 0).sum())
        low_noise = int(((a >= 1) & (a <= threshold)).sum())

    return {
        "width": int(arr.shape[1]),
        "height": int(arr.shape[0]),
        "a0_pixels": a0_count,
        "a0_nonblack_rgb_pixels": a0_nonblack,
        "low_alpha_noise_pixels": low_noise,
        "far_background_specks": disconnected_specks,
        "needs_clean": (a0_nonblack > 0) or (disconnected_specks > 0),
    }


def denoise_alpha_and_zero_rgb(
    arr: np.ndarray,
    threshold: int = 3,
    smooth_glow: bool = True,
    bleed_px: int = 0,
) -> np.ndarray:
    """清除 Alpha 孤立背景噪点、平滑极低半透明光晕，并将透明区 RGB 清零（可选保留窄边扩色防直通采样黑边）。"""
    work = arr.astype(np.float32)
    rgb = work[..., :3]
    a = work[..., 3]

    # 1. 仅保留与真实前景 (A >= 16) 连通的 (A > threshold) 区域，清除全图孤立散点
    fg_core = a >= 16
    if fg_core.any():
        labeled, _ = label(a > threshold)
        keep_labels = np.unique(labeled[fg_core])
        keep_mask = np.isin(labeled, keep_labels[keep_labels > 0])
        a_clean = np.where(keep_mask, a, 0.0)
    else:
        a_clean = np.zeros_like(a)

    # 2. 仅对远离硬边缘的微弱半透明光晕 (A < 24) 做轻量平滑，消除颗粒噪点
    if smooth_glow:
        sharp_edge = binary_dilation(a >= 200, iterations=3)
        faint_glow = (a_clean > 0) & (a_clean < 24) & (~sharp_edge)
        a_smooth = gaussian_filter(a_clean, sigma=1.2)
        a_final = np.where(faint_glow, a_smooth, a_clean)
    else:
        a_final = a_clean

    # 3. 压制 <= threshold 底噪并平滑收口
    t = float(threshold)
    a_final = np.where(a_final <= t, 0.0, a_final)
    taper_hi = max(t + 7.0, 10.0)
    taper = (a_final > t) & (a_final < taper_hi)
    a_final[taper] = (a_final[taper] - t) * (taper_hi / (taper_hi - t))

    # 4. 二次清理平滑后可能产生的孤立碎点
    if (a_final >= 12).any():
        labeled2, _ = label(a_final > 0)
        keep2 = np.unique(labeled2[a_final >= 12])
        a_final = np.where(np.isin(labeled2, keep2[keep2 > 0]), a_final, 0.0)

    a_u8 = np.clip(np.round(a_final), 0, 255).astype(np.uint8)
    rgb_u8 = np.clip(np.round(rgb), 0, 255).astype(np.uint8)

    zero_mask = a_u8 == 0
    if bleed_px > 0 and (~zero_mask).any():
        donor_mask = a_u8 >= 32 if (a_u8 >= 32).any() else (a_u8 > 0)
        _, nearest_idx = distance_transform_edt(~donor_mask, return_indices=True)
        bleed_ring = zero_mask & binary_dilation(a_u8 > 0, iterations=bleed_px)
        rgb_u8[zero_mask] = 0
        rgb_u8[bleed_ring] = rgb_u8[
            nearest_idx[0][bleed_ring], nearest_idx[1][bleed_ring]
        ]
    else:
        rgb_u8[zero_mask] = 0

    return np.dstack([rgb_u8, a_u8])


def save_rgba_image(arr: np.ndarray, out_path: Path) -> None:
    """按目标文件扩展名写出匹配的 RGBA 图像格式，防止 --inplace 覆盖非 PNG 文件时错写文件头。"""
    ext = out_path.suffix.lower()
    img = Image.fromarray(arr, "RGBA")
    if ext == ".webp":
        img.save(out_path, format="WEBP", lossless=True, quality=100, exact=True)
    elif ext == ".tga":
        img.save(out_path, format="TGA")
    else:
        img.save(out_path, format="PNG", optimize=True)


def process_file(
    path: Path,
    *,
    inspect_only: bool = False,
    inplace: bool = False,
    out_dir: Path | None = None,
    keep_format: bool = False,
    dry_run: bool = False,
    threshold: int = 3,
    smooth_glow: bool = True,
    bleed_px: int = 0,
) -> dict[str, Any]:
    if not path.is_file():
        return {"file": str(path), "status": "error", "error": "not_a_file"}

    try:
        with Image.open(path) as src_img:
            has_alpha = "A" in src_img.getbands() or (
                src_img.mode == "P" and "transparency" in src_img.info
            )
            if not has_alpha:
                return {
                    "file": str(path),
                    "status": "skipped",
                    "reason": f"no_alpha_channel (mode={src_img.mode})",
                }
            arr = np.array(
                src_img.convert("RGBA") if src_img.mode != "RGBA" else src_img
            )
    except Exception as exc:
        return {"file": str(path), "status": "error", "error": str(exc)}

    diag = inspect_rgba(arr, threshold=threshold)
    before_size = path.stat().st_size

    if inspect_only:
        return {
            "file": str(path),
            "status": "inspected",
            "size_bytes": before_size,
            **diag,
        }

    src_ext = path.suffix.lower() if path.suffix.lower() in SUPPORTED_EXTS else ".png"
    out_ext = src_ext if keep_format else ".png"

    if inplace:
        out_path = path
    elif out_dir is not None:
        out_dir.mkdir(parents=True, exist_ok=True)
        out_path = out_dir / f"{path.stem}{out_ext}"
    else:
        out_path = path.with_name(f"{path.stem}_clean{out_ext}")

    if dry_run:
        return {
            "file": str(path),
            "out_file": str(out_path),
            "status": "dry_run",
            "before_bytes": before_size,
            **diag,
        }

    cleaned = denoise_alpha_and_zero_rgb(
        arr,
        threshold=threshold,
        smooth_glow=smooth_glow,
        bleed_px=bleed_px,
    )
    save_rgba_image(cleaned, out_path)
    after_size = out_path.stat().st_size
    reduction_pct = (
        round((1.0 - after_size / before_size) * 100.0, 2) if before_size > 0 else 0.0
    )

    return {
        "file": str(path),
        "out_file": str(out_path),
        "status": "cleaned",
        "before_bytes": before_size,
        "after_bytes": after_size,
        "reduction_pct": reduction_pct,
        "zeroed_alpha_pixels": int((cleaned[..., 3] == 0).sum()),
        "bleed_px": bleed_px,
        **diag,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="检测并清理 RGBA 图像中的 Alpha 底噪与透明区残余 RGB"
    )
    parser.add_argument("inputs", nargs="*", help="图像文件或文件夹路径")
    parser.add_argument("--inspect", action="store_true", help="仅检测诊断，不修改或输出图片")
    parser.add_argument("--inplace", action="store_true", help="直接覆盖原文件（自动保持原文件格式）")
    parser.add_argument("--out-dir", type=Path, default=None, help="指定输出目录")
    parser.add_argument(
        "--keep-format",
        action="store_true",
        help="非原地输出时保留源格式扩展名（.png / .webp / .tga），默认统一输出 .png",
    )
    parser.add_argument("-r", "--recursive", action="store_true", help="递归处理子文件夹")
    parser.add_argument("--dry-run", action="store_true", help="试运行，不实际写入文件")
    parser.add_argument("--threshold", type=int, default=3, help="Alpha 底噪阈值 (默认: 3)")
    parser.add_argument("--no-glow-smooth", action="store_true", help="不对微弱半透明光晕做平滑")
    parser.add_argument(
        "--bleed-px",
        type=int,
        default=0,
        help="在前景外侧 A==0 边缘保留 N 像素最近邻前景 RGB，防止直通 Alpha 双线性采样黑边 (默认: 0)",
    )
    parser.add_argument("--json", action="store_true", help="以 JSON 格式输出结果（方便 Agent 调用）")
    parser.add_argument("--no-pause", action="store_true", help="运行结束后不暂停等待按键")
    args = parser.parse_args()

    if args.threshold < 0:
        parser.error("--threshold 必须 >= 0")
    if args.bleed_px < 0:
        parser.error("--bleed-px 必须 >= 0")

    def maybe_pause() -> None:
        if args.json or args.no_pause or not getattr(sys, "frozen", False):
            return
        try:
            arr_pids = (ctypes.c_uint * 4)()
            count = ctypes.windll.kernel32.GetConsoleProcessList(arr_pids, 4)
            if count <= 1:
                input("\n按回车键退出...")
        except Exception:
            pass

    if not args.inputs:
        if args.json:
            print(json.dumps({"error": "no_inputs"}, ensure_ascii=False))
        else:
            print("用法: 直接将图片文件或文件夹拖到本程序上，或在命令行传入路径。")
            print("命令行参数: --inspect | --inplace | --out-dir <目录> | -r | --bleed-px <N> | --json")
        maybe_pause()
        return 1

    targets = collect_targets(args.inputs, recursive=args.recursive)
    if not targets:
        if args.json:
            print(json.dumps({"results": [], "summary": {"total": 0}}, ensure_ascii=False))
        else:
            print("未找到支持的图像文件 (.png / .webp / .tga)。")
        return 0

    results = [
        process_file(
            p,
            inspect_only=args.inspect,
            inplace=args.inplace,
            out_dir=args.out_dir,
            keep_format=args.keep_format,
            dry_run=args.dry_run,
            threshold=args.threshold,
            smooth_glow=not args.no_glow_smooth,
            bleed_px=args.bleed_px,
        )
        for p in targets
    ]

    if args.json:
        summary = {
            "total": len(results),
            "cleaned": sum(1 for r in results if r["status"] == "cleaned"),
            "inspected": sum(1 for r in results if r["status"] == "inspected"),
            "skipped": sum(1 for r in results if r["status"] == "skipped"),
            "errors": sum(1 for r in results if r["status"] == "error"),
        }
        print(json.dumps({"results": results, "summary": summary}, ensure_ascii=False, indent=2))
        return 0

    for r in results:
        st = r["status"]
        name = Path(r["file"]).name
        if st == "cleaned":
            out_name = Path(r["out_file"]).name
            print(
                f"[完成] {name} -> {out_name} | "
                f"清零前透明残余RGB: {r['a0_nonblack_rgb_pixels']:,} px | "
                f"隔离背景噪点: {r['far_background_specks']:,} px | "
                f"体积: {r['before_bytes']/1024:.1f} KB -> {r['after_bytes']/1024:.1f} KB (-{r['reduction_pct']:.1f}%)"
            )
        elif st == "inspected":
            flag = "需要清理" if r["needs_clean"] else "干净"
            print(
                f"[诊断:{flag}] {name} ({r['width']}x{r['height']}, {r['size_bytes']/1024:.1f} KB) | "
                f"A=0残余RGB: {r['a0_nonblack_rgb_pixels']:,} px | "
                f"低Alpha底噪(1..{args.threshold}): {r['low_alpha_noise_pixels']:,} px | "
                f"孤立背景散点: {r['far_background_specks']:,} px"
            )
        elif st == "dry_run":
            print(f"[试运行] {name} -> {r['out_file']} (needs_clean={r['needs_clean']})")
        elif st == "skipped":
            print(f"[跳过] {name}: {r['reason']}")
        else:
            print(f"[失败] {name}: {r['error']}")

    maybe_pause()
    return 0


if __name__ == "__main__":
    sys.exit(main())

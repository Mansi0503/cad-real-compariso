"""Multi-cue classical computer vision part presence detector."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from src.dataset_loader import (
    DatasetError,
    ExtractedPart,
    decode_mask_to_label_map,
    extract_parts_from_mask,
    load_image_checked,
    normalize_dimensions,
    parse_part_mapping,
)
from src.registration import RegistrationResult, register_cad_to_real


@dataclass
class PartDetectionResult:
    """Detection outcome and diagnostic CV metrics for one visible CAD part."""

    name: str
    pixel_value: int | tuple[int, int, int]
    status: str  # "Present" | "Absent" | "Uncertain"
    confidence: float  # 0.0 .. 1.0
    cad_area_px: int
    is_large_structure: bool
    bbox_real: tuple[int, int, int, int]  # (x1, y1, x2, y2) in Real image coordinates
    local_shift_px: tuple[int, int]  # (dx, dy) in Real image coordinates
    edge_recall: float
    grad_support: float
    abs_grad_cos: float
    interior_p95_p5: float
    interior_grad_mean: float
    flat_fraction: float
    reason: str
    mask_cad: np.ndarray   # Binary uint8 mask at working resolution (CAD frame)
    mask_real: np.ndarray  # Binary uint8 mask at working resolution (Real frame)


@dataclass
class InspectionResult:
    """Complete inspection output for a single CAD-Real comparison."""

    sample_name: str
    real_shape: tuple[int, int]  # (width, height)
    work_shape: tuple[int, int]  # (width, height)
    cad_bgr: np.ndarray  # Working-resolution aligned CAD BGR
    real_bgr: np.ndarray  # Working-resolution Real BGR
    registration: RegistrationResult
    resize_info: dict[str, Any]
    total_cad_parts: int
    visible_parts_count: int
    occluded_parts: list[dict[str, Any]]
    results: list[PartDetectionResult] = field(default_factory=list)

    @property
    def present_parts(self) -> list[PartDetectionResult]:
        return [r for r in self.results if r.status == "Present"]

    @property
    def absent_parts(self) -> list[PartDetectionResult]:
        return [r for r in self.results if r.status == "Absent"]

    @property
    def uncertain_parts(self) -> list[PartDetectionResult]:
        return [r for r in self.results if r.status == "Uncertain"]


def _compute_feature_maps(cad_w: np.ndarray, real_w: np.ndarray) -> dict[str, np.ndarray]:
    """Compute lighting-normalized grayscale, Sobel gradients, Canny edge distance, and Lab maps."""
    cad_gray = cv2.cvtColor(cad_w, cv2.COLOR_BGR2GRAY)
    real_gray = cv2.cvtColor(real_w, cv2.COLOR_BGR2GRAY)

    # CLAHE normalizes exposure and contrast across synthetic CAD and real camera lighting
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    cad_eq = clahe.apply(cad_gray)
    real_eq = clahe.apply(real_gray)

    cad_gx = cv2.Sobel(cad_eq, cv2.CV_32F, 1, 0, ksize=3)
    cad_gy = cv2.Sobel(cad_eq, cv2.CV_32F, 0, 1, ksize=3)

    real_gx = cv2.Sobel(real_eq, cv2.CV_32F, 1, 0, ksize=3)
    real_gy = cv2.Sobel(real_eq, cv2.CV_32F, 0, 1, ksize=3)
    real_gmag = np.hypot(real_gx, real_gy)

    # Canny edge distance transform enables fast Chamfer-like boundary matching
    real_edges = cv2.Canny(cv2.GaussianBlur(real_eq, (3, 3), 0), 40, 120)
    real_edge_dist = cv2.distanceTransform((real_edges == 0).astype(np.uint8), cv2.DIST_L2, 3)

    # Local 5x5 standard deviation detects synthetic flat fills / uniform empty holes
    real_f = real_gray.astype(np.float32)
    loc_mean = cv2.blur(real_f, (5, 5))
    loc_sq = cv2.blur(real_f ** 2, (5, 5))
    loc_std = np.sqrt(np.maximum(0.0, loc_sq - loc_mean ** 2))

    real_lab = cv2.cvtColor(real_w, cv2.COLOR_BGR2LAB).astype(np.float32)

    return {
        "cad_eq": cad_eq,
        "real_eq": real_eq,
        "real_gray": real_gray,
        "cad_gx": cad_gx,
        "cad_gy": cad_gy,
        "real_gx": real_gx,
        "real_gy": real_gy,
        "real_gmag": real_gmag,
        "real_edge_dist": real_edge_dist,
        "loc_std": loc_std,
        "real_lab": real_lab,
    }


def _find_local_shift(
    boundary_mask: np.ndarray,
    bw: int,
    bh: int,
    area_frac: float,
    is_large: bool,
    real_edge_dist: np.ndarray,
    real_gmag: np.ndarray,
) -> tuple[int, int]:
    """Coarse-to-fine local boundary search to tolerate slight part/pose misalignment."""
    if area_frac >= 0.25:
        return 0, 0

    nh, nw = real_edge_dist.shape[:2]
    bys, bxs = np.where(boundary_mask > 0)
    if len(bys) == 0:
        return 0, 0

    if len(bys) > 1500:
        idx = np.linspace(0, len(bys) - 1, 1500, dtype=int)
        sbys, sbxs = bys[idx], bxs[idx]
    else:
        sbys, sbxs = bys, bxs

    search_r = 10 if is_large else min(18, max(5, int(0.16 * max(bw, bh))))
    best_dx, best_dy = 0, 0
    best_score = -1e9

    for step, rad, fixed in [(2, search_r, True), (1, 2, False)]:
        cx0, cy0 = (0, 0) if fixed else (best_dx, best_dy)
        for dy in range(cy0 - rad, cy0 + rad + 1, step):
            for dx in range(cx0 - rad, cx0 + rad + 1, step):
                ny = sbys + dy
                nx = sbxs + dx
                valid = (ny >= 0) & (ny < nh) & (nx >= 0) & (nx < nw)
                if int(valid.sum()) < 0.6 * len(sbys):
                    continue
                d_vals = real_edge_dist[ny[valid], nx[valid]]
                edge_align = float(np.exp(-(d_vals ** 2) / (2.0 * 2.5 ** 2)).mean())
                b_grad = float(np.minimum(80.0, real_gmag[ny[valid], nx[valid]]).mean()) / 80.0
                prior = -0.003 * float(np.hypot(dx, dy))
                sc = 0.70 * edge_align + 0.30 * b_grad + prior
                if sc > best_score:
                    best_score = sc
                    best_dx, best_dy = dx, dy

    return best_dx, best_dy


def _evaluate_part(
    part: ExtractedPart,
    mask_w: np.ndarray,
    feats: dict[str, np.ndarray],
    scale_to_real: float,
    present_thresh: float = 0.68,
    absent_thresh: float = 0.52,
) -> PartDetectionResult | None:
    """Evaluate presence/absence of a single CAD part in the Real image."""
    sv = int(part.stencil_value) if not isinstance(part.stencil_value, tuple) else None
    # mask_w uses normalized integer labels; match via part.mask resized or label
    nh, nw = mask_w.shape[:2]
    m = cv2.resize(part.mask, (nw, nh), interpolation=cv2.INTER_NEAREST)
    m = (m > 0).astype(np.uint8)
    if int(m.sum()) < 20:
        return None

    ys, xs = np.where(m > 0)
    x1, y1, x2, y2 = int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())
    bw, bh = x2 - x1 + 1, y2 - y1 + 1
    area_frac = float(m.sum()) / float(nw * nh)
    is_large = area_frac >= 0.05

    b_outer = cv2.dilate(m, np.ones((3, 3), np.uint8)) - cv2.erode(m, np.ones((3, 3), np.uint8))
    outer_1px = cv2.dilate(m, np.ones((3, 3), np.uint8)) - m
    touches_bg = float((mask_w[outer_1px > 0] == 0).mean()) if int(outer_1px.sum()) > 0 else 0.0

    best_dx, best_dy = _find_local_shift(
        b_outer,
        bw,
        bh,
        area_frac,
        is_large,
        feats["real_edge_dist"],
        feats["real_gmag"],
    )

    shifted_m = np.zeros_like(m)
    sy1, sy2 = max(0, y1 + best_dy), min(nh, y2 + 1 + best_dy)
    sx1, sx2 = max(0, x1 + best_dx), min(nw, x2 + 1 + best_dx)
    my1, my2 = sy1 - best_dy, sy2 - best_dy
    mx1, mx2 = sx1 - best_dx, sx2 - best_dx
    if sy2 > sy1 and sx2 > sx1:
        shifted_m[sy1:sy2, sx1:sx2] = m[my1:my2, mx1:mx2]

    # 1. Boundary edge recall (Chamfer distance within scale-adaptive tolerance)
    s_b = cv2.dilate(shifted_m, np.ones((3, 3), np.uint8)) - cv2.erode(shifted_m, np.ones((3, 3), np.uint8))
    b_dists = feats["real_edge_dist"][s_b > 0]
    edge_tol = max(3.5, min(12.0, 0.015 * max(bw, bh)))
    edge_recall = float((b_dists <= edge_tol).mean()) if len(b_dists) else 0.0

    # 2. Boundary gradient orientation consistency & strong-edge gradient support
    b_band_cad = cv2.dilate(b_outer, np.ones((5, 5), np.uint8))
    if sy2 > sy1 and sx2 > sx1 and int(b_band_cad[my1:my2, mx1:mx2].sum()) > 0:
        sub_mask = b_band_cad[my1:my2, mx1:mx2] > 0
        cgx = feats["cad_gx"][my1:my2, mx1:mx2][sub_mask]
        cgy = feats["cad_gy"][my1:my2, mx1:mx2][sub_mask]
        rgx = feats["real_gx"][sy1:sy2, sx1:sx2][sub_mask]
        rgy = feats["real_gy"][sy1:sy2, sx1:sx2][sub_mask]
        cm = np.hypot(cgx, cgy) + 1e-6
        rm = np.hypot(rgx, rgy) + 1e-6
        weights = cm / cm.sum()
        # Unsigned cosine alignment handles intensity/lighting inversions between CAD and Real
        abs_gcos = float((weights * np.abs((cgx * rgx + cgy * rgy) / (cm * rm))).sum())
        cad_strong = cm > np.percentile(cm, 50)
        grad_support = float((rm[cad_strong] > 22.0).mean()) if int(cad_strong.sum()) > 0 else 0.0

        pm_sub = m[my1:my2, mx1:mx2] > 0
        a = feats["cad_eq"][my1:my2, mx1:mx2][pm_sub].astype(np.float32)
        b = feats["real_eq"][sy1:sy2, sx1:sx2][pm_sub].astype(np.float32)
        gray_corr = float(np.corrcoef(a, b)[0, 1]) if (len(a) > 10 and a.std() > 1e-3 and b.std() > 1e-3) else 0.0
    else:
        abs_gcos, grad_support, gray_corr = 0.0, 0.0, 0.0

    # 3. Interior 3D shading relief & texture integrity
    core = cv2.erode(shifted_m, np.ones((3, 3), np.uint8))
    if int(core.sum()) < 20:
        core = shifted_m
    er_sz = max(3, min(9, int(0.18 * min(bw, bh)) | 1))
    deep_core = cv2.erode(shifted_m, np.ones((er_sz, er_sz), np.uint8))
    # Only apply deep-core flatness penalty when interior core has >= 750 px (avoids penalizing small recessed nuts)
    use_deep = int(deep_core.sum()) >= 750
    eval_core = deep_core if use_deep else core

    core_vals = feats["real_gray"][eval_core > 0]
    core_p95_5 = float(np.percentile(core_vals, 95) - np.percentile(core_vals, 5)) if len(core_vals) else 0.0
    core_grad = float(feats["real_gmag"][eval_core > 0].mean()) if len(core_vals) else 0.0
    flat_frac = float((feats["loc_std"][eval_core > 0] < 1.5).mean()) if len(core_vals) else 1.0

    # 4. Protruding silhouette check against adjacent background (prevents textured background false positives)
    bg_sim = 999.0
    if not is_large and touches_bg > 0.15:
        cad_fg_dil = cv2.dilate((mask_w > 0).astype(np.uint8), np.ones((9, 9), np.uint8))
        part_dil = cv2.dilate(shifted_m, np.ones((25, 25), np.uint8))
        adj_bg = (part_dil > 0) & (cad_fg_dil == 0)
        if int(adj_bg.sum()) > 20 and int(shifted_m.sum()) > 0:
            in_lab = feats["real_lab"][shifted_m > 0].mean(axis=0)
            out_lab = feats["real_lab"][adj_bg].mean(axis=0)
            bg_sim = float(np.linalg.norm(in_lab - out_lab))

    # 5. Composite presence confidence
    if is_large:
        score = 0.45 * edge_recall + 0.35 * abs_gcos + 0.20 * grad_support
    else:
        b_struct = 0.30 * edge_recall + 0.45 * grad_support + 0.25 * abs_gcos
        relief = min(1.0, 0.55 * min(1.0, core_p95_5 / 45.0) + 0.45 * min(1.0, core_grad / 40.0))
        if use_deep:
            tex_ok = max(0.0, min(1.0, 1.0 - max(0.0, flat_frac - 0.12) / 0.38))
        else:
            tex_ok = 1.0
        interior = 0.50 * relief + 0.50 * tex_ok
        score = float(np.sqrt(max(0.0, b_struct) * max(0.0, interior)))
        if touches_bg > 0.15 and gray_corr < 0.25 and bg_sim < 25.0:
            score *= 0.45

    score = float(np.clip(score, 0.0, 1.0))

    if score >= present_thresh:
        status = "Present"
        if abs(best_dx) >= 8 or abs(best_dy) >= 8:
            reason = f"Strong structural & boundary match (detected with {best_dx:+d},{best_dy:+d} px local offset)"
        else:
            reason = "Strong boundary contour alignment, gradient orientation, and 3D relief"
    elif score >= absent_thresh:
        status = "Uncertain"
        if use_deep and flat_frac > 0.25:
            reason = "Partial boundary match, but interior texture is irregular or flat (manual check advised)"
        else:
            reason = "Borderline boundary/gradient agreement (manual verification recommended)"
    else:
        status = "Absent"
        if flat_frac > 0.80 and edge_recall < 0.25:
            reason = "Smooth uniform surface with no structural edges or 3D relief (part removed/missing)"
        elif use_deep and flat_frac > 0.40:
            reason = "Low gradient support and flat interior consistent with an empty hole or missing part"
        elif touches_bg > 0.15 and bg_sim < 25.0:
            reason = "Protruding CAD region matches background appearance (no physical protrusion found)"
        else:
            reason = "Insufficient boundary edge alignment and gradient support"

    sy_coords, sx_coords = np.where(shifted_m > 0)
    if len(sx_coords) > 0:
        bx1, by1, bx2, by2 = int(sx_coords.min()), int(sy_coords.min()), int(sx_coords.max()), int(sy_coords.max())
    else:
        bx1, by1, bx2, by2 = x1, y1, x2, y2

    bbox_real = (
        int(round(bx1 * scale_to_real)),
        int(round(by1 * scale_to_real)),
        int(round(bx2 * scale_to_real)),
        int(round(by2 * scale_to_real)),
    )
    shift_real = (int(round(best_dx * scale_to_real)), int(round(best_dy * scale_to_real)))

    return PartDetectionResult(
        name=part.name,
        pixel_value=part.stencil_value,
        status=status,
        confidence=round(score, 4),
        cad_area_px=part.clean_area,
        is_large_structure=is_large,
        bbox_real=bbox_real,
        local_shift_px=shift_real,
        edge_recall=round(edge_recall, 3),
        grad_support=round(grad_support, 3),
        abs_grad_cos=round(abs_gcos, 3),
        interior_p95_p5=round(core_p95_5, 1),
        interior_grad_mean=round(core_grad, 1),
        flat_fraction=round(flat_frac, 3),
        reason=reason,
        mask_cad=m,
        mask_real=shifted_m,
    )


def run_comparison_pipeline(
    cad_bgr: np.ndarray,
    real_bgr: np.ndarray,
    mask_raw: np.ndarray,
    part_entries: list[dict[str, Any]],
    sample_name: str = "Sample",
    work_max_dim: int = 1600,
    present_thresh: float = 0.68,
    absent_thresh: float = 0.52,
) -> InspectionResult:
    """Execute the full CAD-vs-Real comparison pipeline on in-memory arrays."""
    label_map, norm_entries = decode_mask_to_label_map(mask_raw, part_entries)
    cad_norm, real_norm, label_norm, resize_info = normalize_dimensions(cad_bgr, real_bgr, label_map)

    reg = register_cad_to_real(cad_norm, real_norm, label_norm)
    visible_parts, occluded_parts = extract_parts_from_mask(reg.label_map_aligned, norm_entries)

    rh, rw = real_norm.shape[:2]
    work_scale = min(1.0, float(work_max_dim) / float(max(rh, rw)))
    nw, nh = max(64, int(round(rw * work_scale))), max(64, int(round(rh * work_scale)))

    cad_w = cv2.resize(reg.cad_aligned, (nw, nh), interpolation=cv2.INTER_AREA)
    real_w = cv2.resize(real_norm, (nw, nh), interpolation=cv2.INTER_AREA)
    mask_w = cv2.resize(reg.label_map_aligned.astype(np.int32), (nw, nh), interpolation=cv2.INTER_NEAREST)

    feats = _compute_feature_maps(cad_w, real_w)
    scale_to_real = 1.0 / work_scale

    results: list[PartDetectionResult] = []
    for part in visible_parts:
        res = _evaluate_part(
            part,
            mask_w,
            feats,
            scale_to_real=scale_to_real,
            present_thresh=present_thresh,
            absent_thresh=absent_thresh,
        )
        if res is not None:
            results.append(res)

    occluded_summary = [
        {"name": p.name, "pixel_value": p.stencil_value, "raw_pixels": p.raw_area}
        for p in occluded_parts
    ]

    return InspectionResult(
        sample_name=sample_name,
        real_shape=(rw, rh),
        work_shape=(nw, nh),
        cad_bgr=cad_w,
        real_bgr=real_w,
        registration=reg,
        resize_info=resize_info,
        total_cad_parts=len(part_entries),
        visible_parts_count=len(results),
        occluded_parts=occluded_summary,
        results=results,
    )


def run_comparison_from_paths(
    cad_path: str | Path,
    real_path: str | Path,
    mask_path: str | Path,
    json_path: str | Path,
    sample_name: str | None = None,
    present_thresh: float = 0.68,
    absent_thresh: float = 0.52,
) -> InspectionResult:
    """Load files from disk, validate, and run the CAD-vs-Real comparison pipeline."""
    cad_bgr = load_image_checked(cad_path, "CAD")
    real_bgr = load_image_checked(real_path, "Real")
    mask_raw = load_image_checked(mask_path, "Mask", flags=cv2.IMREAD_UNCHANGED)
    part_entries = parse_part_mapping(json_path, mask_filename=Path(mask_path).name)
    if not part_entries:
        raise DatasetError("No part mappings found in JSON.")

    name = sample_name or Path(real_path).stem
    return run_comparison_pipeline(
        cad_bgr=cad_bgr,
        real_bgr=real_bgr,
        mask_raw=mask_raw,
        part_entries=part_entries,
        sample_name=name,
        present_thresh=present_thresh,
        absent_thresh=absent_thresh,
    )

"""Global and local edge-based CAD-to-Real image registration."""

from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np


@dataclass
class RegistrationResult:
    """Result of aligning CAD and Mask images onto the Real image frame."""

    cad_aligned: np.ndarray
    label_map_aligned: np.ndarray
    dx: float
    dy: float
    angle_deg: float
    ecc_score: float
    applied: bool


def register_cad_to_real(
    cad_bgr: np.ndarray,
    real_bgr: np.ndarray,
    label_map: np.ndarray,
    max_shift_fraction: float = 0.08,
    max_angle_deg: float = 10.0,
) -> RegistrationResult:
    """Align CAD and segmentation mask onto the Real image using masked gradient ECC.

    Why gradient-magnitude ECC instead of raw RGB or global ORB?
    - CAD renders and real-world photographs differ drastically in color,
      paint finish, and illumination, so raw intensity ECC fails.
    - Cluttered backgrounds (fabric patterns, room objects) cause global feature
      matchers (ORB/SIFT) to match background textures instead of the part.
    - Computing smoothed Sobel gradient magnitudes inside a dilated CAD
      foreground silhouette focuses alignment strictly on structural object
      edges while remaining invariant to color and lighting differences.
    """
    h, w = real_bgr.shape[:2]
    scale = 800.0 / float(max(h, w))
    sw, sh = max(64, int(w * scale)), max(64, int(h * scale))

    cad_s = cv2.resize(cad_bgr, (sw, sh), interpolation=cv2.INTER_AREA)
    real_s = cv2.resize(real_bgr, (sw, sh), interpolation=cv2.INTER_AREA)
    mask_s = cv2.resize(
        label_map.astype(np.int32),
        (sw, sh),
        interpolation=cv2.INTER_NEAREST,
    )

    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    cad_eq = cv2.GaussianBlur(
        clahe.apply(cv2.cvtColor(cad_s, cv2.COLOR_BGR2GRAY)),
        (5, 5),
        1.2,
    )
    real_eq = cv2.GaussianBlur(
        clahe.apply(cv2.cvtColor(real_s, cv2.COLOR_BGR2GRAY)),
        (5, 5),
        1.2,
    )

    cad_g = np.hypot(
        cv2.Sobel(cad_eq, cv2.CV_32F, 1, 0, ksize=3),
        cv2.Sobel(cad_eq, cv2.CV_32F, 0, 1, ksize=3),
    )
    real_g = np.hypot(
        cv2.Sobel(real_eq, cv2.CV_32F, 1, 0, ksize=3),
        cv2.Sobel(real_eq, cv2.CV_32F, 0, 1, ksize=3),
    )

    cad_g = cv2.GaussianBlur(cad_g, (7, 7), 2.0)
    real_g = cv2.GaussianBlur(real_g, (7, 7), 2.0)
    cad_g /= float(cad_g.max()) + 1e-6
    real_g /= float(real_g.max()) + 1e-6

    roi_mask = cv2.dilate(
        ((mask_s > 0).astype(np.uint8) * 255),
        np.ones((31, 31), np.uint8),
    )

    warp = np.eye(2, 3, dtype=np.float32)
    criteria = (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 100, 1e-5)

    try:
        cc, warp = cv2.findTransformECC(
            real_g,
            cad_g,
            warp,
            cv2.MOTION_EUCLIDEAN,
            criteria,
            inputMask=roi_mask,
        )
        dx = float(warp[0, 2] / scale)
        dy = float(warp[1, 2] / scale)
        angle_deg = float(np.degrees(np.arctan2(warp[1, 0], warp[0, 0])))

        # Reject implausible warps
        if (
            abs(dx) > max_shift_fraction * w
            or abs(dy) > max_shift_fraction * h
            or abs(angle_deg) > max_angle_deg
        ):
            return RegistrationResult(
                cad_aligned=cad_bgr,
                label_map_aligned=label_map,
                dx=0.0,
                dy=0.0,
                angle_deg=0.0,
                ecc_score=float(cc),
                applied=False,
            )

        warp_full = warp.copy()
        warp_full[0, 2] /= scale
        warp_full[1, 2] /= scale

        cad_aligned = cv2.warpAffine(
            cad_bgr,
            warp_full,
            (w, h),
            flags=cv2.INTER_LINEAR,
            borderMode=cv2.BORDER_CONSTANT,
            borderValue=(0, 0, 0),
        )
        label_map_aligned = cv2.warpAffine(
            label_map.astype(np.int32),
            warp_full,
            (w, h),
            flags=cv2.INTER_NEAREST,
            borderMode=cv2.BORDER_CONSTANT,
            borderValue=0,
        )
        return RegistrationResult(
            cad_aligned=cad_aligned,
            label_map_aligned=label_map_aligned,
            dx=dx,
            dy=dy,
            angle_deg=angle_deg,
            ecc_score=float(cc),
            applied=True,
        )
    except cv2.error:
        return RegistrationResult(
            cad_aligned=cad_bgr,
            label_map_aligned=label_map,
            dx=0.0,
            dy=0.0,
            angle_deg=0.0,
            ecc_score=-1.0,
            applied=False,
        )

"""Visualization utilities for CAD, Real, and Comparison inspection outputs."""

from __future__ import annotations

import colorsys
import cv2
import numpy as np

from src.detector import InspectionResult, PartDetectionResult

# BGR colors matching Green=Present, Red=Absent, Yellow=Uncertain
STATUS_COLORS_BGR: dict[str, tuple[int, int, int]] = {
    "Present": (74, 197, 34),     # Crisp emerald green
    "Absent": (68, 68, 239),      # Crisp vivid red
    "Uncertain": (8, 179, 234),   # Crisp amber yellow
}


def _distinct_bgr_palette(n: int) -> list[tuple[int, int, int]]:
    """Generate ``n`` visually distinct BGR colors via golden-ratio HSV spacing."""
    colors: list[tuple[int, int, int]] = []
    for i in range(max(1, n)):
        hue = (i * 0.618033988749895) % 1.0
        r, g, b = colorsys.hsv_to_rgb(hue, 0.85, 0.95)
        colors.append((int(b * 255), int(g * 255), int(r * 255)))
    return colors


def _draw_badge(
    img: np.ndarray,
    text: str,
    anchor_x: int,
    anchor_y: int,
    bg_color: tuple[int, int, int],
    placed_boxes: list[tuple[int, int, int, int]],
    font_scale: float = 0.45,
) -> None:
    """Draw a compact pill label near ``(anchor_x, anchor_y)`` avoiding overlaps."""
    h, w = img.shape[:2]
    font = cv2.FONT_HERSHEY_SIMPLEX
    thickness = 1
    (tw, th), baseline = cv2.getTextSize(text, font, font_scale, thickness)
    pad_x, pad_y = 6, 4
    box_w = tw + 2 * pad_x
    box_h = th + baseline + 2 * pad_y

    # Candidate positions around anchor (expanding spiral avoids badge overlaps)
    candidates = [
        (anchor_x - box_w // 2, anchor_y - box_h // 2),
        (anchor_x - box_w // 2, anchor_y - box_h - 14),
        (anchor_x - box_w // 2, anchor_y + 14),
        (anchor_x + 14, anchor_y - box_h // 2),
        (anchor_x - box_w - 14, anchor_y - box_h // 2),
        (anchor_x + 14, anchor_y - box_h - 12),
        (anchor_x - box_w - 14, anchor_y - box_h - 12),
        (anchor_x + 14, anchor_y + 12),
        (anchor_x - box_w - 14, anchor_y + 12),
        (anchor_x - box_w // 2, anchor_y - box_h - 38),
        (anchor_x - box_w // 2, anchor_y + 38),
        (anchor_x + 28, anchor_y - box_h - 32),
        (anchor_x - box_w - 28, anchor_y - box_h - 32),
        (anchor_x + 28, anchor_y + 32),
        (anchor_x - box_w - 28, anchor_y + 32),
        (anchor_x - box_w // 2, anchor_y - box_h - 62),
        (anchor_x - box_w // 2, anchor_y + 62),
    ]

    chosen = None
    for cx, cy in candidates:
        x1 = max(4, min(w - box_w - 4, cx))
        y1 = max(4, min(h - box_h - 4, cy))
        x2, y2 = x1 + box_w, y1 + box_h
        overlaps = any(
            not (x2 <= px1 or x1 >= px2 or y2 <= py1 or y1 >= py2)
            for px1, py1, px2, py2 in placed_boxes
        )
        if not overlaps:
            chosen = (x1, y1, x2, y2)
            break

    if chosen is None:
        x1 = max(4, min(w - box_w - 4, anchor_x - box_w // 2))
        y1 = max(4, min(h - box_h - 4, anchor_y - box_h // 2))
        chosen = (x1, y1, x1 + box_w, y1 + box_h)

    x1, y1, x2, y2 = chosen
    placed_boxes.append(chosen)

    # Dark backdrop with colored border
    cv2.rectangle(img, (x1, y1), (x2, y2), (22, 24, 29), -1)
    cv2.rectangle(img, (x1, y1), (x2, y2), bg_color, 1)
    cv2.putText(
        img,
        text,
        (x1 + pad_x, y1 + pad_y + th),
        font,
        font_scale,
        (245, 247, 250),
        thickness,
        cv2.LINE_AA,
    )


def _short_part_label(part: PartDetectionResult, idx: int) -> str:
    """Shorten long CAD names while keeping them identifiable."""
    name = part.name
    if len(name) > 22:
        name = "..." + name[-19:]
    return f"#{idx} {name}"


def _mask_centroid(mask: np.ndarray) -> tuple[int, int]:
    ys, xs = np.where(mask > 0)
    if len(xs) == 0:
        return 0, 0
    return int(np.mean(xs)), int(np.mean(ys))


def render_cad_highlighted(inspection: InspectionResult) -> np.ndarray:
    """Render the CAD image with individual visible parts highlighted and labeled."""
    canvas = inspection.cad_bgr.copy()
    palette = _distinct_bgr_palette(len(inspection.results))
    overlay = canvas.copy()
    placed_boxes: list[tuple[int, int, int, int]] = []

    # Draw large structural parts first (contour + subtle tint) so smaller parts stay crisp on top
    ordered = sorted(
        enumerate(inspection.results, start=1),
        key=lambda item: (not item[1].is_large_structure, -item[1].cad_area_px),
    )

    for idx, part in ordered:
        color = palette[idx - 1]
        mask = part.mask_cad
        alpha = 0.12 if part.is_large_structure else 0.35
        overlay[mask > 0] = (
            (1.0 - alpha) * overlay[mask > 0] + alpha * np.array(color, dtype=np.float32)
        ).astype(np.uint8)

    canvas = overlay
    for idx, part in ordered:
        color = palette[idx - 1]
        contours, _ = cv2.findContours(part.mask_cad, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        cv2.drawContours(canvas, contours, -1, color, 2, cv2.LINE_AA)

        cx, cy = _mask_centroid(part.mask_cad)
        if part.is_large_structure:
            ys, xs = np.where(part.mask_cad > 0)
            if len(ys):
                cx, cy = (int(xs.min()) + int(xs.max())) // 2, int(ys.min()) + 22
        _draw_badge(canvas, _short_part_label(part, idx), cx, cy, color, placed_boxes)

    return canvas


def render_real_highlighted(inspection: InspectionResult) -> np.ndarray:
    """Render the Real image with Present (green), Absent (red), and Uncertain (yellow) highlights."""
    canvas = inspection.real_bgr.copy()
    overlay = canvas.copy()
    placed_boxes: list[tuple[int, int, int, int]] = []

    # Paint translucent fills (subtle for large plates, stronger for localized components)
    ordered = sorted(
        enumerate(inspection.results, start=1),
        key=lambda item: (not item[1].is_large_structure, -item[1].cad_area_px),
    )

    for _, part in ordered:
        color = STATUS_COLORS_BGR[part.status]
        alpha = 0.08 if part.is_large_structure else 0.32
        m = part.mask_real > 0
        overlay[m] = (
            (1.0 - alpha) * overlay[m] + alpha * np.array(color, dtype=np.float32)
        ).astype(np.uint8)

    canvas = overlay
    for idx, part in ordered:
        color = STATUS_COLORS_BGR[part.status]
        contours, _ = cv2.findContours(part.mask_real, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        thickness = 2 if part.is_large_structure else 3
        cv2.drawContours(canvas, contours, -1, color, thickness, cv2.LINE_AA)

        cx, cy = _mask_centroid(part.mask_real)
        if part.is_large_structure:
            ys, xs = np.where(part.mask_real > 0)
            if len(ys):
                cx, cy = (int(xs.min()) + int(xs.max())) // 2, int(ys.min()) + 22
        label = f"#{idx} {part.status} ({part.confidence:.0%})"
        _draw_badge(canvas, label, cx, cy, color, placed_boxes)

    return canvas


def render_comparison_panel(inspection: InspectionResult) -> np.ndarray:
    """Create a clean side-by-side CAD vs Real comparison composite with header & legend."""
    cad_vis = render_cad_highlighted(inspection)
    real_vis = render_real_highlighted(inspection)

    h, w = cad_vis.shape[:2]
    # Resize side-by-side panels to reasonable export width (each max 900px)
    panel_w = min(900, w)
    panel_h = int(round(h * (panel_w / float(w))))
    cad_p = cv2.resize(cad_vis, (panel_w, panel_h), interpolation=cv2.INTER_AREA)
    real_p = cv2.resize(real_vis, (panel_w, panel_h), interpolation=cv2.INTER_AREA)

    gap = 12
    header_h = 64
    footer_h = 46
    total_w = panel_w * 2 + gap
    total_h = header_h + panel_h + footer_h

    canvas = np.full((total_h, total_w, 3), (20, 23, 28), dtype=np.uint8)

    # Header bar
    present_n = len(inspection.present_parts)
    absent_n = len(inspection.absent_parts)
    uncertain_n = len(inspection.uncertain_parts)
    title = (
        f"CAD vs Real Inspection: {inspection.sample_name}  |  "
        f"Evaluated: {inspection.visible_parts_count} (Total CAD JSON: {inspection.total_cad_parts})  |  "
        f"Present: {present_n}  |  Absent: {absent_n}  |  Uncertain: {uncertain_n}"
    )
    cv2.putText(
        canvas,
        title,
        (20, 28),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.58,
        (240, 244, 248),
        1,
        cv2.LINE_AA,
    )
    cv2.putText(
        canvas,
        "Left: CAD Model (Visible Parts Highlighted)",
        (20, 52),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.48,
        (165, 178, 195),
        1,
        cv2.LINE_AA,
    )
    cv2.putText(
        canvas,
        "Right: Real-World Image (Part Presence Overlay)",
        (panel_w + gap + 20, 52),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.48,
        (165, 178, 195),
        1,
        cv2.LINE_AA,
    )

    # Paste panels
    canvas[header_h : header_h + panel_h, 0:panel_w] = cad_p
    canvas[header_h : header_h + panel_h, panel_w + gap : panel_w * 2 + gap] = real_p

    # Footer legend
    fy = header_h + panel_h + 28
    legend_items = [
        ("Present", STATUS_COLORS_BGR["Present"]),
        ("Absent / Missing", STATUS_COLORS_BGR["Absent"]),
        ("Uncertain (Verify Manually)", STATUS_COLORS_BGR["Uncertain"]),
    ]
    lx = 24
    for text, color in legend_items:
        cv2.rectangle(canvas, (lx, fy - 14), (lx + 18, fy + 2), color, -1)
        cv2.putText(
            canvas,
            text,
            (lx + 26, fy),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.52,
            (230, 235, 240),
            1,
            cv2.LINE_AA,
        )
        lx += 240

    return canvas


def bgr_to_rgb(img_bgr: np.ndarray) -> np.ndarray:
    """Convert OpenCV BGR array to RGB for Streamlit / Pillow display."""
    return cv2.cvtColor(img_bgr, cv2.COLOR_BGR2RGB)

"""Dataset discovery, validation, mask decoding, and part extraction."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import cv2
import numpy as np


@dataclass
class DatasetSample:
    """Represents a matched CAD-Real inspection sample."""

    sample_id: str
    display_name: str
    cad_path: Path
    real_path: Path
    mask_path: Path
    json_path: Path


@dataclass
class ExtractedPart:
    """A single CAD component extracted from the segmentation mask."""

    name: str
    stencil_value: int | tuple[int, int, int]
    raw_area: int
    clean_area: int
    bbox: tuple[int, int, int, int]  # (x1, y1, x2, y2)
    mask: np.ndarray  # Binary uint8 mask (0 or 1) at working/original size
    is_visible: bool


class DatasetError(ValueError):
    """Raised when dataset files or JSON mappings are missing or invalid."""


def discover_samples(data_root: str | Path) -> list[DatasetSample]:
    """Discover matched CAD/Real/Mask/JSON samples under a dataset directory.

    Supports both:
    1. The provided VizExperts layout (`FG_00.png`, `Mask_00_00.bmp`, `0000.json`,
       and one or more `BG_00*.png` / `*.jpeg` real images per folder).
    2. Standard prefix-matched layout (`<id>_CAD.png`, `<id>_Real.jpeg`,
       `<id>_Mask.png`, `<id>_PartNamesToPixelMap.json`).
    """
    root = Path(data_root)
    if not root.exists():
        return []

    samples: list[DatasetSample] = []
    candidate_dirs = [root] + sorted(p for p in root.rglob("*") if p.is_dir())

    for folder in candidate_dirs:
        rel = folder.relative_to(root)
        folder_label = "TestCase1" if str(rel) == "." else str(rel).replace("\\", "/")

        # Pattern 1: VizExperts dataset layout (FG_00.*, Mask_00_00.*, 0000.json, BG_00*.png)
        fg_candidates = sorted(folder.glob("FG_*.*"))
        mask_candidates = sorted(folder.glob("Mask_*.*"))
        json_candidates = sorted(folder.glob("*.json"))

        if fg_candidates and mask_candidates and json_candidates:
            cad_path = fg_candidates[0]
            mask_path = mask_candidates[0]
            json_path = json_candidates[0]
            real_candidates = sorted(
                p
                for p in folder.iterdir()
                if p.is_file()
                and p.name.startswith("BG_")
                and p.suffix.lower() in {".png", ".jpg", ".jpeg", ".bmp"}
            )
            for real_path in real_candidates:
                sample_id = f"{folder_label}/{real_path.stem}"
                samples.append(
                    DatasetSample(
                        sample_id=sample_id,
                        display_name=f"{folder_label} — {real_path.name}",
                        cad_path=cad_path,
                        real_path=real_path,
                        mask_path=mask_path,
                        json_path=json_path,
                    )
                )
            continue

        # Pattern 2: Standard *_CAD.*, *_Real.*, *_Mask.*, *_PartNamesToPixelMap.json
        for cad_path in sorted(folder.glob("*_CAD.*")):
            prefix = cad_path.name[: cad_path.name.rfind("_CAD.")]
            real_matches = [
                p
                for p in folder.glob(f"{prefix}_Real.*")
                if p.suffix.lower() in {".png", ".jpg", ".jpeg", ".bmp"}
            ]
            mask_matches = [
                p
                for p in folder.glob(f"{prefix}_Mask.*")
                if p.suffix.lower() in {".png", ".bmp", ".tif", ".tiff"}
            ]
            json_matches = list(folder.glob(f"{prefix}_PartNamesToPixelMap.json"))
            if real_matches and mask_matches and json_matches:
                samples.append(
                    DatasetSample(
                        sample_id=f"{folder_label}/{prefix}",
                        display_name=f"{folder_label} — {prefix}",
                        cad_path=cad_path,
                        real_path=real_matches[0],
                        mask_path=mask_matches[0],
                        json_path=json_matches[0],
                    )
                )

    return samples


def load_image_checked(path: str | Path, label: str, flags: int = cv2.IMREAD_COLOR) -> np.ndarray:
    """Load an image file with clear validation errors."""
    p = Path(path)
    if not p.is_file():
        raise DatasetError(f"{label} file not found: {p}")
    img = cv2.imread(str(p), flags)
    if img is None:
        raise DatasetError(f"Failed to decode {label} image (corrupt or unsupported format): {p}")
    if flags == cv2.IMREAD_COLOR and img.ndim == 3 and img.shape[2] == 4:
        img = cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)
    return img


def parse_part_mapping(json_source: str | Path | bytes | dict[str, Any], mask_filename: str | None = None) -> list[dict[str, Any]]:
    """Parse part-name-to-pixel mapping JSON in either VizExperts or flat dict format.

    Supported formats:
    - VizExperts list format:
      ``{"Mask_00_00.bmp": [{"NodeId": 0, "Name": "box", "StencilValue": 2}, ...]}``
      (If the internal key differs from ``mask_filename``, e.g. ``"0000_00.bmp"``
      in TestCase2, falls back to the first list entry in the JSON object.)
    - Flat dict format:
      ``{"part_a": 1, "part_b": 2}`` or ``{"part_a": [255, 0, 0]}``
    """
    try:
        if isinstance(json_source, dict):
            data = json_source
        elif isinstance(json_source, bytes):
            data = json.loads(json_source.decode("utf-8"))
        else:
            p = Path(json_source)
            if not p.is_file():
                raise DatasetError(f"JSON mapping file not found: {p}")
            data = json.loads(p.read_text(encoding="utf-8"))
    except DatasetError:
        raise
    except Exception as exc:
        raise DatasetError(f"Invalid JSON mapping: {exc}") from exc

    if not isinstance(data, dict) or not data:
        raise DatasetError("JSON mapping must be a non-empty JSON object.")

    entries: list[dict[str, Any]] = []

    # Check if values are lists of part-entry dicts (VizExperts format)
    list_values = [
        v for v in data.values()
        if isinstance(v, list) and any(isinstance(item, dict) for item in v)
    ]
    if list_values:
        chosen_list = data.get(mask_filename) if (mask_filename and isinstance(data.get(mask_filename), list)) else list_values[0]
        if not chosen_list:
            raise DatasetError("JSON part list is empty.")
        for item in chosen_list:
            if not isinstance(item, dict) or "Name" not in item or "StencilValue" not in item:
                raise DatasetError(f"Invalid part entry in JSON mapping: {item}")
            entries.append(
                {
                    "name": str(item["Name"]),
                    "value": item["StencilValue"],
                }
            )
        return entries

    # Otherwise flat dict {"part_name": pixel_val_or_rgb}
    for name, val in data.items():
        if isinstance(val, (int, float)):
            entries.append({"name": str(name), "value": int(val)})
        elif isinstance(val, list) and len(val) == 3:
            entries.append({"name": str(name), "value": tuple(int(c) for c in val)})
        else:
            raise DatasetError(f"Unsupported pixel mapping value for '{name}': {val}")

    if not entries:
        raise DatasetError("No valid part mappings found in JSON.")
    return entries


def decode_mask_to_label_map(mask_raw: np.ndarray, part_entries: list[dict[str, Any]]) -> tuple[np.ndarray, list[dict[str, Any]]]:
    """Convert raw mask image (grayscale, red-channel BMP, or RGB color mask) into an integer label map.

    Returns ``(label_map, normalized_entries)`` where every entry's ``value`` is
    guaranteed to be an ``int`` label present in ``label_map``.
    """
    if mask_raw.ndim == 2:
        return mask_raw.astype(np.int32), [
            {"name": e["name"], "value": int(e["value"])} for e in part_entries
        ]

    if mask_raw.ndim == 3:
        b, g, r = mask_raw[:, :, 0], mask_raw[:, :, 1], mask_raw[:, :, 2]
        # Check if part_entries specify RGB tuples
        if any(isinstance(e["value"], tuple) for e in part_entries):
            rgb = mask_raw[:, :, [2, 1, 0]]
            label_map = np.zeros(mask_raw.shape[:2], dtype=np.int32)
            norm_entries: list[dict[str, Any]] = []
            for idx, e in enumerate(part_entries, start=1):
                val = e["value"]
                if isinstance(val, tuple):
                    target = np.array(val, dtype=np.uint8)
                    hit = np.all(rgb == target, axis=2)
                    label_map[hit] = idx
                    norm_entries.append({"name": e["name"], "value": idx, "raw_value": val})
                else:
                    label_map[r == int(val)] = int(val)
                    norm_entries.append({"name": e["name"], "value": int(val)})
            return label_map, norm_entries

        # Check VizExperts BMP convention: B==0 and G==0, StencilValue stored in Red channel (BGR[:,:,2])
        if np.all(b == 0) and np.all(g == 0):
            return r.astype(np.int32), [
                {"name": e["name"], "value": int(e["value"])} for e in part_entries
            ]

        # Grayscale stored across all 3 channels
        if np.array_equal(b, g) and np.array_equal(g, r):
            return r.astype(np.int32), [
                {"name": e["name"], "value": int(e["value"])} for e in part_entries
            ]

        # Fallback: Red channel
        return r.astype(np.int32), [
            {"name": e["name"], "value": int(e["value"])} for e in part_entries
        ]

    raise DatasetError(f"Unsupported mask image shape: {mask_raw.shape}")


def normalize_dimensions(
    cad_bgr: np.ndarray,
    real_bgr: np.ndarray,
    label_map: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, dict[str, Any]]:
    """Ensure CAD and mask match the Real image dimensions carefully.

    Uses ``INTER_NEAREST`` when resizing segmentation masks so discrete part
    IDs are never corrupted by interpolation.
    """
    rh, rw = real_bgr.shape[:2]
    ch, cw = cad_bgr.shape[:2]
    mh, mw = label_map.shape[:2]

    resized_info = {
        "real_shape": (rw, rh),
        "cad_original_shape": (cw, ch),
        "mask_original_shape": (mw, mh),
        "cad_resized": (cw, ch) != (rw, rh),
        "mask_resized": (mw, mh) != (rw, rh),
    }

    if (ch, cw) != (rh, rw):
        interp = cv2.INTER_AREA if (cw > rw or ch > rh) else cv2.INTER_LINEAR
        cad_bgr = cv2.resize(cad_bgr, (rw, rh), interpolation=interp)

    if (mh, mw) != (rh, rw):
        label_map = cv2.resize(
            label_map.astype(np.int32),
            (rw, rh),
            interpolation=cv2.INTER_NEAREST,
        )

    return cad_bgr, real_bgr, label_map, resized_info


def extract_parts_from_mask(
    label_map: np.ndarray,
    part_entries: list[dict[str, Any]],
    min_component_area: int = 80,
    min_thickness_radius: float = 2.0,
) -> tuple[list[ExtractedPart], list[ExtractedPart]]:
    """Extract clean binary masks per part, filtering out anti-aliasing fringes.

    3D stencil masks rendered with anti-aliasing produce 1-pixel boundary rings
    between adjacent parts whose interpolated integer values collide with other
    parts' stencil IDs. Applying a 3x3 morphological opening, a distance-transform
    thickness check, and connected-component area filtering removes those
    spurious boundary fringes while preserving genuine visible components.
    """
    h, w = label_map.shape[:2]
    scale_factor = (h * w) / float(1600 * 1200)
    scaled_min_area = max(25, int(min_component_area * min(1.0, scale_factor)))
    kernel = np.ones((3, 3), np.uint8)

    visible_parts: list[ExtractedPart] = []
    occluded_parts: list[ExtractedPart] = []

    for entry in part_entries:
        sv = int(entry["value"])
        name = entry["name"]
        raw = (label_map == sv).astype(np.uint8)
        raw_area = int(raw.sum())

        if raw_area == 0:
            occluded_parts.append(
                ExtractedPart(
                    name=name,
                    stencil_value=entry.get("raw_value", sv),
                    raw_area=0,
                    clean_area=0,
                    bbox=(0, 0, 0, 0),
                    mask=raw,
                    is_visible=False,
                )
            )
            continue

        # Check thickness before opening: 1px AA fringes have max_radius <= 1.0
        dist = cv2.distanceTransform(raw, cv2.DIST_L2, 3)
        if float(dist.max()) < min_thickness_radius:
            occluded_parts.append(
                ExtractedPart(
                    name=name,
                    stencil_value=entry.get("raw_value", sv),
                    raw_area=raw_area,
                    clean_area=0,
                    bbox=(0, 0, 0, 0),
                    mask=np.zeros_like(raw),
                    is_visible=False,
                )
            )
            continue

        opened = cv2.morphologyEx(raw, cv2.MORPH_OPEN, kernel)
        num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(opened)
        valid_mask = np.zeros_like(opened)
        clean_area = 0
        for lbl in range(1, num_labels):
            area = int(stats[lbl, cv2.CC_STAT_AREA])
            if area >= scaled_min_area:
                valid_mask[labels == lbl] = 1
                clean_area += area

        if clean_area == 0:
            occluded_parts.append(
                ExtractedPart(
                    name=name,
                    stencil_value=entry.get("raw_value", sv),
                    raw_area=raw_area,
                    clean_area=0,
                    bbox=(0, 0, 0, 0),
                    mask=valid_mask,
                    is_visible=False,
                )
            )
            continue

        ys, xs = np.where(valid_mask > 0)
        bbox = (int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max()))
        visible_parts.append(
            ExtractedPart(
                name=name,
                stencil_value=entry.get("raw_value", sv),
                raw_area=raw_area,
                clean_area=clean_area,
                bbox=bbox,
                mask=valid_mask,
                is_visible=True,
            )
        )

    return visible_parts, occluded_parts

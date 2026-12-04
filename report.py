"""Tabular, JSON, and Markdown reporting utilities."""

from __future__ import annotations

import json
from typing import Any

import pandas as pd

from src.detector import InspectionResult


def results_to_dataframe(inspection: InspectionResult) -> pd.DataFrame:
    """Convert part detection results into a clean Pandas DataFrame."""
    rows: list[dict[str, Any]] = []
    for idx, r in enumerate(inspection.results, start=1):
        rows.append(
            {
                "ID": idx,
                "Part Name": r.name,
                "Pixel / Stencil Value": str(r.pixel_value),
                "Status": r.status,
                "Confidence": round(float(r.confidence), 3),
                "CAD Area (px)": r.cad_area_px,
                "Edge Recall": r.edge_recall,
                "Gradient Support": r.grad_support,
                "Orientation Cos": r.abs_grad_cos,
                "Flat Fraction": r.flat_fraction,
                "Local Shift (px)": f"({r.local_shift_px[0]:+d}, {r.local_shift_px[1]:+d})",
                "Diagnostic Note": r.reason,
            }
        )
    return pd.DataFrame(rows)


def build_summary_dict(inspection: InspectionResult) -> dict[str, Any]:
    """Create a structured JSON-serializable summary report."""
    present = inspection.present_parts
    absent = inspection.absent_parts
    uncertain = inspection.uncertain_parts
    mean_conf = (
        round(sum(r.confidence for r in inspection.results) / len(inspection.results), 4)
        if inspection.results
        else 0.0
    )

    return {
        "sample_name": inspection.sample_name,
        "real_image_dimensions": {
            "width": inspection.real_shape[0],
            "height": inspection.real_shape[1],
        },
        "global_registration": {
            "applied": inspection.registration.applied,
            "dx_px": round(inspection.registration.dx, 2),
            "dy_px": round(inspection.registration.dy, 2),
            "rotation_deg": round(inspection.registration.angle_deg, 3),
            "ecc_correlation": round(inspection.registration.ecc_score, 4),
        },
        "summary_counts": {
            "total_parts_in_cad_json": inspection.total_cad_parts,
            "visible_parts_evaluated": inspection.visible_parts_count,
            "occluded_or_hidden_in_cad_view": len(inspection.occluded_parts),
            "present_count": len(present),
            "absent_count": len(absent),
            "uncertain_count": len(uncertain),
            "mean_confidence": mean_conf,
        },
        "present_parts": [r.name for r in present],
        "absent_parts": [r.name for r in absent],
        "uncertain_parts": [r.name for r in uncertain],
        "occluded_cad_parts": [p["name"] for p in inspection.occluded_parts],
        "part_details": [
            {
                "part_name": r.name,
                "pixel_value": r.pixel_value,
                "status": r.status,
                "confidence": r.confidence,
                "cad_area_px": r.cad_area_px,
                "bbox_real": list(r.bbox_real),
                "local_shift_px": list(r.local_shift_px),
                "metrics": {
                    "edge_recall": r.edge_recall,
                    "grad_support": r.grad_support,
                    "abs_grad_cos": r.abs_grad_cos,
                    "interior_p95_p5": r.interior_p95_p5,
                    "interior_grad_mean": r.interior_grad_mean,
                    "flat_fraction": r.flat_fraction,
                },
                "reason": r.reason,
            }
            for r in inspection.results
        ],
    }


def build_json_report(inspection: InspectionResult) -> str:
    """Serialize summary report to formatted JSON."""
    return json.dumps(build_summary_dict(inspection), indent=2)


def build_markdown_report(inspection: InspectionResult) -> str:
    """Generate a human-readable Markdown inspection report."""
    s = build_summary_dict(inspection)
    cnt = s["summary_counts"]
    reg = s["global_registration"]

    lines = [
        f"# CAD vs Real Inspection Report — {inspection.sample_name}",
        "",
        "## Summary",
        f"- **Total parts in CAD JSON:** {cnt['total_parts_in_cad_json']}",
        f"- **Visible CAD parts evaluated:** {cnt['visible_parts_evaluated']}",
        f"- **Occluded / not visible in CAD view:** {cnt['occluded_or_hidden_in_cad_view']}",
        f"- **Present parts detected:** {cnt['present_count']}",
        f"- **Absent / missing parts:** {cnt['absent_count']}",
        f"- **Uncertain detections (manual check):** {cnt['uncertain_count']}",
        f"- **Mean detection confidence:** {cnt['mean_confidence']:.3f}",
        f"- **Global ECC alignment:** applied={reg['applied']} (dx={reg['dx_px']} px, dy={reg['dy_px']} px, rot={reg['rotation_deg']} deg)",
        "",
        "## Part Lists",
        f"- **Present:** {', '.join(s['present_parts']) if s['present_parts'] else 'None'}",
        f"- **Absent:** {', '.join(s['absent_parts']) if s['absent_parts'] else 'None'}",
        f"- **Uncertain:** {', '.join(s['uncertain_parts']) if s['uncertain_parts'] else 'None'}",
        "",
        "## Detailed Part Results",
        "| # | Part Name | Pixel Value | Status | Confidence | Shift (px) | Diagnostic Note |",
        "|---|---|---|---|---|---|---|",
    ]
    for idx, r in enumerate(inspection.results, start=1):
        lines.append(
            f"| {idx} | {r.name} | `{r.pixel_value}` | **{r.status}** | {r.confidence:.3f} | "
            f"`({r.local_shift_px[0]:+d}, {r.local_shift_px[1]:+d})` | {r.reason} |"
        )

    if inspection.occluded_parts:
        lines.extend(
            [
                "",
                "## Occluded / Non-Visible CAD Parts (Not Evaluated)",
                "The following parts exist in the CAD assembly JSON but have 0 genuine pixels in this camera viewpoint's segmentation mask (excluding 1-pixel anti-aliasing fringes):",
                "",
                ", ".join(f"`{p['name']}` (ID {p['pixel_value']})" for p in inspection.occluded_parts),
            ]
        )

    return "\n".join(lines)

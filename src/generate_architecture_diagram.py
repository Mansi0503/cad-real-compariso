"""Generate a crisp high-level architecture diagram for Problem Statement 1 & 2."""

from __future__ import annotations

from pathlib import Path

import matplotlib.patches as mpatches
import matplotlib.pyplot as plt


def _draw_box(
    ax: plt.Axes,
    x: float,
    y: float,
    w: float,
    h: float,
    title: str,
    subtitle: str,
    facecolor: str,
    edgecolor: str,
    title_color: str = "#0F172A",
    sub_color: str = "#334155",
    linestyle: str = "-",
) -> None:
    patch = mpatches.FancyBboxPatch(
        (x, y),
        w,
        h,
        boxstyle="round,pad=0.012,rounding_size=0.015",
        facecolor=facecolor,
        edgecolor=edgecolor,
        linewidth=1.8,
        linestyle=linestyle,
    )
    ax.add_patch(patch)
    ax.text(
        x + w / 2,
        y + h * 0.64,
        title,
        ha="center",
        va="center",
        fontsize=9.5,
        fontweight="bold",
        color=title_color,
    )
    ax.text(
        x + w / 2,
        y + h * 0.28,
        subtitle,
        ha="center",
        va="center",
        fontsize=7.6,
        color=sub_color,
    )


def _draw_arrow(
    ax: plt.Axes,
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    color: str = "#475569",
    style: str = "-",
) -> None:
    ax.annotate(
        "",
        xy=(x2, y2),
        xytext=(x1, y1),
        arrowprops=dict(
            arrowstyle="-|>,head_width=0.35,head_length=0.5",
            color=color,
            lw=1.6,
            linestyle=style,
        ),
    )


def generate_architecture_diagram(output_path: str | Path = "docs/architecture_problem2.png") -> Path:
    """Render and save the end-to-end PS1 (implemented) + PS2 (proposed) architecture diagram."""
    fig, ax = plt.subplots(figsize=(16, 9.5), dpi=200)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    fig.patch.set_facecolor("#F8FAFC")

    # Header
    ax.text(
        0.5,
        0.965,
        "High-Level System Architecture: Part Presence (PS1) & Geometric Tolerance Inspection (PS2)",
        ha="center",
        va="center",
        fontsize=14,
        fontweight="bold",
        color="#0F172A",
    )
    ax.text(
        0.5,
        0.933,
        "Solid blue/green blocks = Implemented in Problem Statement 1   |   Dashed amber/purple blocks = Proposed Extension in Problem Statement 2",
        ha="center",
        va="center",
        fontsize=9.5,
        color="#475569",
    )

    # Zone 1: PS1 Implemented Container
    ps1_zone = mpatches.FancyBboxPatch(
        (0.02, 0.50),
        0.96,
        0.39,
        boxstyle="round,pad=0.01,rounding_size=0.015",
        facecolor="#EFF6FF",
        edgecolor="#2563EB",
        linewidth=1.5,
        alpha=0.55,
    )
    ax.add_patch(ps1_zone)
    ax.text(
        0.035,
        0.87,
        "PROBLEM STATEMENT 1 — IMPLEMENTED PIPELINE (2D Part Presence Detection)",
        fontsize=10,
        fontweight="bold",
        color="#1D4ED8",
        va="center",
    )

    # Zone 2: PS2 Proposed Container
    ps2_zone = mpatches.FancyBboxPatch(
        (0.02, 0.04),
        0.96,
        0.42,
        boxstyle="round,pad=0.01,rounding_size=0.015",
        facecolor="#FFFBEB",
        edgecolor="#D97706",
        linewidth=1.5,
        linestyle="--",
        alpha=0.65,
    )
    ax.add_patch(ps2_zone)
    ax.text(
        0.035,
        0.44,
        "PROBLEM STATEMENT 2 — PROPOSED EXTENSION (Location, Orientation, Dimension & GD&T Verification)",
        fontsize=10,
        fontweight="bold",
        color="#B45309",
        va="center",
    )

    # --- PS1 Boxes ---
    _draw_box(
        ax, 0.035, 0.70, 0.16, 0.13,
        "1. Dataset Inputs",
        "CAD Render, Real Photo,\nStencil Mask, Part JSON Map",
        "#FFFFFF", "#2563EB",
    )
    _draw_box(
        ax, 0.23, 0.70, 0.17, 0.13,
        "2. Mask Decoding & Cleanup",
        "Dimension Normalization (NN),\nMorph Opening & AA Fringe Filter",
        "#FFFFFF", "#2563EB",
    )
    _draw_box(
        ax, 0.435, 0.70, 0.17, 0.13,
        "3. Global Registration",
        "CLAHE + Sobel Gradient ECC\n(Euclidean Warp in CAD ROI)",
        "#FFFFFF", "#2563EB",
    )
    _draw_box(
        ax, 0.64, 0.70, 0.16, 0.13,
        "4. Multi-Cue Detection",
        "Local Edge Shift, Grad Cos,\n3D Relief & Flat-Fill Check",
        "#FFFFFF", "#2563EB",
    )
    _draw_box(
        ax, 0.83, 0.70, 0.135, 0.13,
        "5. PS1 Outputs",
        "Present/Absent/Uncertain,\nOverlays, Table & Report",
        "#ECFDF5", "#16A34A", title_color="#14532D",
    )

    # PS1 Arrows
    _draw_arrow(ax, 0.195, 0.765, 0.23, 0.765, "#2563EB")
    _draw_arrow(ax, 0.40, 0.765, 0.435, 0.765, "#2563EB")
    _draw_arrow(ax, 0.605, 0.765, 0.64, 0.765, "#2563EB")
    _draw_arrow(ax, 0.80, 0.765, 0.83, 0.765, "#16A34A")

    # Occluded note inside PS1
    _draw_box(
        ax, 0.23, 0.53, 0.375, 0.11,
        "Visibility Triage (Occluded vs Visible Parts)",
        "Parts with 0 solid mask pixels in the CAD viewpoint are logged as\nOccluded/Hidden rather than falsely flagged as Absent.",
        "#F8FAFC", "#64748B",
    )
    _draw_arrow(ax, 0.315, 0.70, 0.315, 0.64, "#64748B")

    # --- PS2 Boxes (Row 1: Calibration & Geometry Extraction) ---
    _draw_box(
        ax, 0.035, 0.26, 0.20, 0.13,
        "A. Camera Calibration &\nPerspective Rectification",
        "Intrinsic K, Distortion (k1..p2),\nHomography / Planar Rectification,\nScale Factor (px -> mm)",
        "#FFFFFF", "#D97706", linestyle="--",
    )
    _draw_box(
        ax, 0.27, 0.26, 0.21, 0.13,
        "B. 3D CAD Coordinate &\nGD&T Datum Extraction",
        "STEP / B-Rep Centroids (X,Y,Z),\nNominal Sizes, Hole Diameters,\nPosition & Orientation Tolerances",
        "#FFFFFF", "#D97706", linestyle="--",
    )
    _draw_box(
        ax, 0.515, 0.26, 0.21, 0.13,
        "C. 2D-3D / Homography\nPrecision Registration",
        "Feature + Contour Matching,\nRANSAC Homography / PnP Pose,\nSub-pixel Edge Alignment",
        "#FFFFFF", "#D97706", linestyle="--",
    )
    _draw_box(
        ax, 0.76, 0.26, 0.205, 0.13,
        "D. Part Localization &\nContour Extraction",
        "Sub-pixel Canny / Ellipse & Hex\nFitting, Oriented Bounding Box,\nOptional Stereo / Depth 3D Fit",
        "#FFFFFF", "#D97706", linestyle="--",
    )

    # --- PS2 Boxes (Row 2: Verification & Pass/Fail) ---
    _draw_box(
        ax, 0.14, 0.07, 0.24, 0.13,
        "E. Position & Orientation\nVerification",
        "Measure Offset (dx, dy in mm) &\nAngular Error (d_theta in deg)\nFlag Misplaced or Rotated Parts",
        "#FFFFFF", "#7C3AED", linestyle="--",
    )
    _draw_box(
        ax, 0.42, 0.07, 0.24, 0.13,
        "F. Dimension Measurement\n& Tolerance Checking",
        "Compare Width, Height, Diameter\nin mm vs CAD GD&T Specs\nFlag Oversized / Undersized Parts",
        "#FFFFFF", "#7C3AED", linestyle="--",
    )
    _draw_box(
        ax, 0.70, 0.07, 0.265, 0.13,
        "G. Automated Pass / Fail\nMetrology Report",
        "Per-Part Pass / Warn / Fail Verdict,\nDeviation Heatmap & Audit Export\n(JSON, CSV, PDF Inspection Sheet)",
        "#FEF2F2", "#DC2626", title_color="#7F1D1D", linestyle="--",
    )

    # Arrows connecting PS1 -> PS2 and inside PS2
    _draw_arrow(ax, 0.115, 0.70, 0.115, 0.39, "#D97706", style="--")
    _draw_arrow(ax, 0.72, 0.70, 0.72, 0.39, "#D97706", style="--")
    _draw_arrow(ax, 0.235, 0.325, 0.27, 0.325, "#D97706", style="--")
    _draw_arrow(ax, 0.48, 0.325, 0.515, 0.325, "#D97706", style="--")
    _draw_arrow(ax, 0.725, 0.325, 0.76, 0.325, "#D97706", style="--")

    _draw_arrow(ax, 0.86, 0.26, 0.26, 0.20, "#7C3AED", style="--")
    _draw_arrow(ax, 0.86, 0.26, 0.54, 0.20, "#7C3AED", style="--")
    _draw_arrow(ax, 0.38, 0.135, 0.42, 0.135, "#7C3AED", style="--")
    _draw_arrow(ax, 0.66, 0.135, 0.70, 0.135, "#DC2626", style="--")

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, bbox_inches="tight", dpi=200)
    plt.close(fig)
    return out


if __name__ == "__main__":
    path = generate_architecture_diagram()
    print(f"Saved architecture diagram to: {path}")

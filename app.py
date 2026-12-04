"""Streamlit UI for CAD vs Real Image Comparison and Part Presence Detection."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import cv2
import numpy as np
import streamlit as st

from src.dataset_loader import (
    DatasetError,
    DatasetSample,
    discover_samples,
    load_image_checked,
    parse_part_mapping,
)
from src.detector import InspectionResult, run_comparison_pipeline
from src.report import (
    build_json_report,
    build_markdown_report,
    results_to_dataframe,
)
from src.visualizer import (
    bgr_to_rgb,
    render_cad_highlighted,
    render_comparison_panel,
    render_real_highlighted,
)

st.set_page_config(
    page_title="CAD vs Real Part Inspection",
    page_icon=":material/precision_manufacturing:",
    layout="wide",
)

DATA_ROOT = Path(__file__).parent / "data"
ARCH_IMG = Path(__file__).parent / "docs" / "architecture_problem2.png"
GDRIVE_FOLDER_URL = "https://drive.google.com/drive/folders/1Jp_nGoG2EEFBWZ1fMJTdEDb9Kz5BJzCa?usp=sharing"


def _download_sample_dataset() -> None:
    import gdown

    DATA_ROOT.mkdir(parents=True, exist_ok=True)
    gdown.download_folder(GDRIVE_FOLDER_URL, output=str(DATA_ROOT), quiet=True, use_cookies=False)


def _encode_png(img_bgr: np.ndarray) -> bytes:
    ok, buf = cv2.imencode(".png", img_bgr)
    return buf.tobytes() if ok else b""


def _decode_uploaded_image(uploaded_file: Any, flags: int = cv2.IMREAD_COLOR) -> np.ndarray:
    raw_bytes = np.frombuffer(uploaded_file.getvalue(), dtype=np.uint8)
    img = cv2.imdecode(raw_bytes, flags)
    if img is None:
        raise DatasetError(f"Could not decode uploaded image: {uploaded_file.name}")
    if flags == cv2.IMREAD_COLOR and img.ndim == 3 and img.shape[2] == 4:
        img = cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)
    return img


@st.cache_data(max_entries=16, show_spinner=False)
def _run_sample_cached(
    cad_path: str,
    real_path: str,
    mask_path: str,
    json_path: str,
    sample_name: str,
    present_thresh: float,
    absent_thresh: float,
) -> dict[str, Any]:
    cad_bgr = load_image_checked(cad_path, "CAD")
    real_bgr = load_image_checked(real_path, "Real")
    mask_raw = load_image_checked(mask_path, "Mask", flags=cv2.IMREAD_UNCHANGED)
    part_entries = parse_part_mapping(json_path, mask_filename=Path(mask_path).name)
    inspection = run_comparison_pipeline(
        cad_bgr=cad_bgr,
        real_bgr=real_bgr,
        mask_raw=mask_raw,
        part_entries=part_entries,
        sample_name=sample_name,
        present_thresh=present_thresh,
        absent_thresh=absent_thresh,
    )
    return _package_outputs(inspection)


def _package_outputs(inspection: InspectionResult) -> dict[str, Any]:
    cad_vis = render_cad_highlighted(inspection)
    real_vis = render_real_highlighted(inspection)
    comp_vis = render_comparison_panel(inspection)
    return {
        "inspection": inspection,
        "cad_vis_rgb": bgr_to_rgb(cad_vis),
        "real_vis_rgb": bgr_to_rgb(real_vis),
        "comp_vis_rgb": bgr_to_rgb(comp_vis),
        "cad_vis_png": _encode_png(cad_vis),
        "real_vis_png": _encode_png(real_vis),
        "comp_vis_png": _encode_png(comp_vis),
        "df": results_to_dataframe(inspection),
        "json_str": build_json_report(inspection),
        "md_str": build_markdown_report(inspection),
    }


st.session_state.setdefault("run_requested", True)
st.session_state.setdefault("last_custom_outputs", None)

st.title("CAD vs real part presence inspection")
st.caption(
    "Automated classical computer vision comparison between CAD renders, segmentation masks, and physical inspection photographs."
)

# Sidebar controls
with st.sidebar:
    st.subheader("Input source")
    input_mode = st.segmented_control(
        "Source mode",
        ["Dataset sample", "Upload files"],
        default="Dataset sample",
        key="input_mode",
        label_visibility="collapsed",
    )

    samples: list[DatasetSample] = discover_samples(DATA_ROOT)
    selected_sample: DatasetSample | None = None
    uploaded_cad = uploaded_real = uploaded_mask = uploaded_json = None

    if input_mode == "Dataset sample":
        if not samples:
            st.warning("No dataset samples found under `data/`.", icon=":material/warning:")
            if st.button("Download dataset from Google Drive", icon=":material/cloud_download:", width="stretch"):
                with st.spinner("Downloading dataset (~130 MB)..."):
                    try:
                        _download_sample_dataset()
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Download failed: {exc}")
        else:
            sample_map = {s.display_name: s for s in samples}
            choice = st.selectbox(
                "Select dataset sample",
                options=list(sample_map.keys()),
                key="selected_sample_name",
            )
            selected_sample = sample_map[choice]
    else:
        uploaded_cad = st.file_uploader("CAD image", type=["png", "jpg", "jpeg"], key="up_cad")
        uploaded_real = st.file_uploader("Real-world image", type=["png", "jpg", "jpeg"], key="up_real")
        uploaded_mask = st.file_uploader("Segmentation mask", type=["png", "bmp", "tif"], key="up_mask")
        uploaded_json = st.file_uploader("Part-to-pixel JSON mapping", type=["json"], key="up_json")

    with st.expander("Detection thresholds", icon=":material/tune:"):
        present_thresh = st.slider(
            "Present confidence threshold",
            min_value=0.50,
            max_value=0.85,
            value=0.68,
            step=0.02,
            key="present_thresh",
        )
        absent_thresh = st.slider(
            "Absent cutoff threshold",
            min_value=0.30,
            max_value=0.65,
            value=0.52,
            step=0.02,
            key="absent_thresh",
        )
        if absent_thresh >= present_thresh:
            st.warning("Absent cutoff should be lower than Present threshold.")

    run_clicked = st.button(
        "Run comparison",
        type="primary",
        icon=":material/play_arrow:",
        width="stretch",
    )
    if run_clicked:
        st.session_state["run_requested"] = True

# Main tabs
tab_inspect, tab_report, tab_arch = st.tabs(
    [
        ":material/compare: Visual inspection",
        ":material/table_chart: Detection report & exports",
        ":material/account_tree: Problem 2 architecture",
    ],
    on_change="rerun",
)

# Resolve preview images and run inspection
outputs: dict[str, Any] | None = None
preview_cad_rgb: np.ndarray | None = None
preview_real_rgb: np.ndarray | None = None
error_message: str | None = None

if input_mode == "Dataset sample" and selected_sample is not None:
    try:
        preview_cad_rgb = bgr_to_rgb(load_image_checked(selected_sample.cad_path, "CAD"))
        preview_real_rgb = bgr_to_rgb(load_image_checked(selected_sample.real_path, "Real"))
        if st.session_state["run_requested"] and absent_thresh < present_thresh:
            outputs = _run_sample_cached(
                cad_path=str(selected_sample.cad_path),
                real_path=str(selected_sample.real_path),
                mask_path=str(selected_sample.mask_path),
                json_path=str(selected_sample.json_path),
                sample_name=selected_sample.display_name,
                present_thresh=present_thresh,
                absent_thresh=absent_thresh,
            )
    except DatasetError as exc:
        error_message = str(exc)
elif input_mode == "Upload files":
    if uploaded_cad and uploaded_real and uploaded_mask and uploaded_json:
        try:
            cad_arr = _decode_uploaded_image(uploaded_cad, cv2.IMREAD_COLOR)
            real_arr = _decode_uploaded_image(uploaded_real, cv2.IMREAD_COLOR)
            mask_arr = _decode_uploaded_image(uploaded_mask, cv2.IMREAD_UNCHANGED)
            entries = parse_part_mapping(uploaded_json.getvalue(), mask_filename=uploaded_mask.name)
            preview_cad_rgb = bgr_to_rgb(cad_arr)
            preview_real_rgb = bgr_to_rgb(real_arr)
            if run_clicked or st.session_state.get("last_custom_outputs") is None:
                if absent_thresh < present_thresh:
                    with st.spinner("Running CAD vs Real comparison..."):
                        ins = run_comparison_pipeline(
                            cad_bgr=cad_arr,
                            real_bgr=real_arr,
                            mask_raw=mask_arr,
                            part_entries=entries,
                            sample_name=uploaded_real.name,
                            present_thresh=present_thresh,
                            absent_thresh=absent_thresh,
                        )
                        outputs = _package_outputs(ins)
                        st.session_state["last_custom_outputs"] = outputs
            else:
                outputs = st.session_state["last_custom_outputs"]
        except DatasetError as exc:
            error_message = str(exc)

if error_message:
    st.error(error_message, icon=":material/error:")

if tab_inspect.open:
    with tab_inspect:
        if preview_cad_rgb is None or preview_real_rgb is None:
            st.info(
                "Select a dataset sample or upload all four required files (CAD, Real, Mask, JSON) in the sidebar.",
                icon=":material/upload_file:",
            )
        else:
            with st.expander("Raw input images (CAD model vs real photograph)", expanded=False):
                c1, c2 = st.columns(2)
                with c1:
                    st.image(preview_cad_rgb, caption="Original CAD render")
                with c2:
                    st.image(preview_real_rgb, caption="Original real-world photograph")

            if outputs is not None:
                ins: InspectionResult = outputs["inspection"]
                present_n = len(ins.present_parts)
                absent_n = len(ins.absent_parts)
                uncertain_n = len(ins.uncertain_parts)

                # KPI Row
                with st.container(horizontal=True):
                    st.metric("Total CAD JSON parts", ins.total_cad_parts, border=True)
                    st.metric(
                        "Visible parts evaluated",
                        ins.visible_parts_count,
                        delta=f"{len(ins.occluded_parts)} occluded",
                        delta_color="off",
                        border=True,
                    )
                    st.metric("Present parts", present_n, border=True)
                    st.metric("Missing / absent", absent_n, border=True)
                    st.metric("Uncertain", uncertain_n, border=True)

                if ins.registration.applied:
                    st.caption(
                        f"Global ECC alignment applied: dx={ins.registration.dx:+.1f} px, "
                        f"dy={ins.registration.dy:+.1f} px, rotation={ins.registration.angle_deg:+.2f} deg "
                        f"(ECC correlation {ins.registration.ecc_score:.3f})."
                    )

                with st.container(border=True):
                    st.subheader("Side-by-side part presence comparison")
                    st.image(
                        outputs["comp_vis_rgb"],
                        caption="Left: CAD model visible components | Right: Real image overlay (Green=Present, Red=Absent, Yellow=Uncertain)",
                    )

                col_l, col_r = st.columns(2)
                with col_l:
                    with st.container(border=True):
                        st.subheader("CAD model highlighted")
                        st.image(outputs["cad_vis_rgb"])
                with col_r:
                    with st.container(border=True):
                        st.subheader("Real image detections")
                        st.image(outputs["real_vis_rgb"])

                # Summary lists
                s_col1, s_col2, s_col3 = st.columns(3)
                with s_col1:
                    with st.container(border=True):
                        st.markdown(f":green-badge[Present ({present_n})]")
                        if ins.present_parts:
                            for p in ins.present_parts:
                                st.write(f"- `{p.name}` ({p.confidence:.0%})")
                        else:
                            st.caption("None detected.")
                with s_col2:
                    with st.container(border=True):
                        st.markdown(f":red-badge[Absent ({absent_n})]")
                        if ins.absent_parts:
                            for p in ins.absent_parts:
                                st.write(f"- `{p.name}` ({p.confidence:.0%})")
                        else:
                            st.caption("No missing parts.")
                with s_col3:
                    with st.container(border=True):
                        st.markdown(f":orange-badge[Uncertain ({uncertain_n})]")
                        if ins.uncertain_parts:
                            for p in ins.uncertain_parts:
                                st.write(f"- `{p.name}` ({p.confidence:.0%})")
                        else:
                            st.caption("None flagged.")

if tab_report.open:
    with tab_report:
        if outputs is None:
            st.info("Run a comparison first to view the detailed results table and download exports.")
        else:
            ins = outputs["inspection"]
            df = outputs["df"]

            status_filter = st.pills(
                "Filter by status",
                ["Present", "Absent", "Uncertain"],
                default=["Present", "Absent", "Uncertain"],
                selection_mode="multi",
                key="status_filter",
            )
            filtered_df = df[df["Status"].isin(status_filter)] if status_filter else df

            st.dataframe(
                filtered_df,
                hide_index=True,
                column_config={
                    "ID": st.column_config.NumberColumn("ID", width="small"),
                    "Confidence": st.column_config.ProgressColumn(
                        "Confidence",
                        min_value=0.0,
                        max_value=1.0,
                        format="%.2f",
                    ),
                    "Edge Recall": st.column_config.NumberColumn(format="%.2f"),
                    "Gradient Support": st.column_config.NumberColumn(format="%.2f"),
                    "Orientation Cos": st.column_config.NumberColumn(format="%.2f"),
                    "Flat Fraction": st.column_config.NumberColumn(format="%.2f"),
                },
            )

            st.subheader("Download outputs")
            with st.container(horizontal=True):
                st.download_button(
                    "Comparison PNG",
                    data=outputs["comp_vis_png"],
                    file_name="comparison.png",
                    mime="image/png",
                    icon=":material/download:",
                )
                st.download_button(
                    "CAD highlighted PNG",
                    data=outputs["cad_vis_png"],
                    file_name="cad_highlighted.png",
                    mime="image/png",
                    icon=":material/download:",
                )
                st.download_button(
                    "Real highlighted PNG",
                    data=outputs["real_vis_png"],
                    file_name="real_highlighted.png",
                    mime="image/png",
                    icon=":material/download:",
                )
                st.download_button(
                    "Results CSV",
                    data=df.to_csv(index=False).encode("utf-8"),
                    file_name="results.csv",
                    mime="text/csv",
                    icon=":material/table_chart:",
                )
                st.download_button(
                    "Report JSON",
                    data=outputs["json_str"].encode("utf-8"),
                    file_name="report.json",
                    mime="application/json",
                    icon=":material/code:",
                )
                st.download_button(
                    "Report Markdown",
                    data=outputs["md_str"].encode("utf-8"),
                    file_name="report.md",
                    mime="text/markdown",
                    icon=":material/article:",
                )

            with st.expander(
                f"Occluded / non-visible CAD parts ({len(ins.occluded_parts)} parts)",
                icon=":material/visibility_off:",
            ):
                st.caption(
                    "These parts are defined in the CAD JSON assembly but have zero solid pixels in this CAD camera viewpoint (after removing 1-pixel anti-aliasing boundary fringes)."
                )
                st.write(", ".join(f"`{p['name']}` (ID {p['pixel_value']})" for p in ins.occluded_parts))

if tab_arch.open:
    with tab_arch:
        st.subheader("Problem Statement 2: Extension for Location, Orientation & Dimension Verification")
        if ARCH_IMG.is_file():
            st.image(str(ARCH_IMG), caption="End-to-end architecture distinguishing PS1 (implemented) from PS2 (proposed extension)")
        col_a, col_b = st.columns(2)
        with col_a:
            with st.container(border=True):
                st.markdown("**Implemented in Problem Statement 1**")
                st.markdown(
                    "- Flexible dataset matching and dimension normalization (`INTER_NEAREST` for masks)\n"
                    "- Anti-aliasing fringe removal via morphological opening & distance-transform thickness check\n"
                    "- Masked Sobel gradient ECC global registration\n"
                    "- Local edge-shift refinement, boundary gradient orientation cosine, 3D shading relief, and flat-fill/hole checks\n"
                    "- 3-class triage (`Present`, `Absent`, `Uncertain`) with confidence scores and visual overlays"
                )
        with col_b:
            with st.container(border=True):
                st.markdown("**Proposed Extension in Problem Statement 2**")
                st.markdown(
                    "- Camera intrinsic calibration & lens undistortion + perspective/homography rectification\n"
                    "- 3D CAD datum/centroid extraction & GD&T tolerance specification\n"
                    "- Precision 2D–3D PnP / homography registration with metric pixel-to-mm scale recovery\n"
                    "- Sub-pixel contour, ellipse, and hexagon fitting for misplaced/rotated part detection\n"
                    "- Calibrated dimension metrology (mm) against CAD tolerances -> Pass / Warn / Fail"
                )

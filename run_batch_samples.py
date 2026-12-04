"""Batch runner to process all discovered dataset samples and export sample outputs."""

from __future__ import annotations

import argparse
from pathlib import Path

import cv2

from src.dataset_loader import discover_samples
from src.detector import run_comparison_from_paths
from src.report import build_json_report, build_markdown_report, results_to_dataframe
from src.visualizer import (
    render_cad_highlighted,
    render_comparison_panel,
    render_real_highlighted,
)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run CAD vs Real comparison across dataset samples.")
    parser.add_argument("--data-dir", default="data", help="Root dataset directory.")
    parser.add_argument("--out-dir", default="outputs", help="Output directory for images and reports.")
    args = parser.parse_args()

    samples = discover_samples(args.data_dir)
    if not samples:
        raise SystemExit(f"No samples found under {args.data_dir}")

    out_root = Path(args.out_dir)
    out_root.mkdir(parents=True, exist_ok=True)

    for sample in samples:
        safe_id = sample.sample_id.replace("/", "__")
        sample_out = out_root / safe_id
        sample_out.mkdir(parents=True, exist_ok=True)

        inspection = run_comparison_from_paths(
            cad_path=sample.cad_path,
            real_path=sample.real_path,
            mask_path=sample.mask_path,
            json_path=sample.json_path,
            sample_name=sample.display_name,
        )

        cad_vis = render_cad_highlighted(inspection)
        real_vis = render_real_highlighted(inspection)
        comp_vis = render_comparison_panel(inspection)

        cv2.imwrite(str(sample_out / "cad_highlighted.png"), cad_vis)
        cv2.imwrite(str(sample_out / "real_highlighted.png"), real_vis)
        cv2.imwrite(str(sample_out / "comparison.png"), comp_vis)

        (sample_out / "report.json").write_text(build_json_report(inspection), encoding="utf-8")
        (sample_out / "report.md").write_text(build_markdown_report(inspection), encoding="utf-8")
        results_to_dataframe(inspection).to_csv(sample_out / "results.csv", index=False)

        print(
            f"[{sample.display_name}] total_cad={inspection.total_cad_parts}, "
            f"visible={inspection.visible_parts_count}, "
            f"present={len(inspection.present_parts)}, "
            f"absent={len(inspection.absent_parts)}, "
            f"uncertain={len(inspection.uncertain_parts)}"
        )
        if inspection.absent_parts:
            print("   Absent:", [p.name for p in inspection.absent_parts])
        if inspection.uncertain_parts:
            print("   Uncertain:", [p.name for p in inspection.uncertain_parts])


if __name__ == "__main__":
    main()

"""Unit and integration tests for the CAD vs Real comparison pipeline."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np

from src.dataset_loader import (
    DatasetError,
    decode_mask_to_label_map,
    discover_samples,
    extract_parts_from_mask,
    load_image_checked,
    normalize_dimensions,
    parse_part_mapping,
)
from src.detector import run_comparison_from_paths


DATA_DIR = Path(__file__).resolve().parent.parent / "data"


class TestDatasetHandling(unittest.TestCase):
    def test_missing_file_raises_dataset_error(self) -> None:
        with self.assertRaises(DatasetError):
            load_image_checked(DATA_DIR / "does_not_exist.png", "CAD")

    def test_invalid_json_raises_dataset_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bad_json = Path(tmp) / "bad.json"
            bad_json.write_text("{not valid json", encoding="utf-8")
            with self.assertRaises(DatasetError):
                parse_part_mapping(bad_json)

    def test_empty_json_raises_dataset_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            empty_json = Path(tmp) / "empty.json"
            empty_json.write_text("{}", encoding="utf-8")
            with self.assertRaises(DatasetError):
                parse_part_mapping(empty_json)

    def test_flat_json_and_rgb_mask_decoding(self) -> None:
        entries = parse_part_mapping({"plate": [255, 0, 0], "bolt": [0, 255, 0]})
        mask_bgr = np.zeros((100, 100, 3), dtype=np.uint8)
        mask_bgr[10:80, 10:80] = (0, 0, 255)  # Red in BGR
        mask_bgr[30:50, 30:50] = (0, 255, 0)  # Green in BGR
        label_map, norm_entries = decode_mask_to_label_map(mask_bgr, entries)
        visible, occluded = extract_parts_from_mask(label_map, norm_entries)
        self.assertEqual(len(visible), 2)
        self.assertEqual(len(occluded), 0)

    def test_anti_aliasing_fringe_filtered(self) -> None:
        label_map = np.zeros((200, 200), dtype=np.int32)
        label_map[40:160, 40:160] = 2
        # 1-pixel border fringe with value 1 around value 2
        label_map[39, 40:160] = 1
        label_map[160, 40:160] = 1
        entries = [{"name": "fringe_part", "value": 1}, {"name": "box", "value": 2}]
        visible, occluded = extract_parts_from_mask(label_map, entries)
        self.assertEqual([p.name for p in visible], ["box"])
        self.assertEqual([p.name for p in occluded], ["fringe_part"])

    def test_dimension_mismatch_preserves_discrete_labels(self) -> None:
        cad = np.zeros((100, 150, 3), dtype=np.uint8)
        real = np.zeros((200, 300, 3), dtype=np.uint8)
        label_map = np.zeros((50, 75), dtype=np.int32)
        label_map[10:40, 20:60] = 7
        cad_n, real_n, mask_n, info = normalize_dimensions(cad, real, label_map)
        self.assertEqual(cad_n.shape[:2], (200, 300))
        self.assertEqual(mask_n.shape[:2], (200, 300))
        self.assertTrue(info["cad_resized"])
        self.assertTrue(info["mask_resized"])
        self.assertEqual(set(np.unique(mask_n).tolist()), {0, 7})


class TestDatasetIntegration(unittest.TestCase):
    def test_all_five_samples_detected_accurately(self) -> None:
        samples = discover_samples(DATA_DIR)
        if not samples:
            self.skipTest("Dataset not present under data/")
        self.assertEqual(len(samples), 5)

        by_id = {s.sample_id: s for s in samples}

        # TestCase1 - BG_00_TestImage.png: top-right washer & bolt removed
        ti1 = by_id["TestCase1/BG_00_TestImage"]
        res1 = run_comparison_from_paths(ti1.cad_path, ti1.real_path, ti1.mask_path, ti1.json_path)
        absent1 = {p.name for p in res1.absent_parts}
        self.assertIn("large_washer_1", absent1)
        self.assertIn("hex nut style 1 gradeab_iso-7_BRep_1.021", absent1)

        # TestCase1 - BG_00_TestImage2.png: top-right washer & bolt shifted but still present
        ti2 = by_id["TestCase1/BG_00_TestImage2"]
        res2 = run_comparison_from_paths(ti2.cad_path, ti2.real_path, ti2.mask_path, ti2.json_path)
        present2 = {p.name for p in res2.present_parts}
        self.assertIn("large_washer_1", present2)
        self.assertIn("hex nut style 1 gradeab_iso-7_BRep_1.021", present2)

        # TestCase1 - BG_00_TestImage3.png: top-left washer intact, scribbled bolt not Present
        ti3 = by_id["TestCase1/BG_00_TestImage3"]
        res3 = run_comparison_from_paths(ti3.cad_path, ti3.real_path, ti3.mask_path, ti3.json_path)
        present3 = {p.name for p in res3.present_parts}
        self.assertIn("large_washer_4", present3)
        self.assertNotIn("hex nut style 1 gradeab_iso-7_BRep_1.017", present3)

        # TestCase2 - BG_00.png: Bolts_M8_1 and Bolts_M8_2 missing; M8_3 and M8_4 present
        tc2 = by_id["TestCase2/BG_00"]
        res_tc2 = run_comparison_from_paths(tc2.cad_path, tc2.real_path, tc2.mask_path, tc2.json_path)
        absent_tc2 = {p.name for p in res_tc2.absent_parts}
        present_tc2 = {p.name for p in res_tc2.present_parts}
        self.assertEqual(absent_tc2, {"Bolts_M8_1", "Bolts_M8_2"})
        self.assertTrue({"Box", "Side cover-1", "Bolts_M8_3", "Bolts_M8_4", "Bolts_M10_1", "Bolts_M10_5"}.issubset(present_tc2))


if __name__ == "__main__":
    unittest.main()

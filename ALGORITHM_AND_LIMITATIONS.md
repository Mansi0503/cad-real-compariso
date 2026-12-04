# Algorithm Explanation, Dataset Findings, and Limitations

## 1. Dataset Inspection Findings

Inspecting the supplied Google Drive dataset revealed several critical properties that directly shaped the pipeline design:

1. **Actual File Layout vs. Generic Spec:**
   - The dataset contains two test folders: root (`TestCase1`) and `TestCase2/`.
   - Files use `FG_00.png` (CAD render), `Mask_00_00.bmp` (segmentation mask), `0000.json` (part-to-stencil mapping), and `BG_00*.png` (real-world photographs: `BG_00.png`, `BG_00_TestImage.png`, `BG_00_TestImage2.png`, `BG_00_TestImage3.png`).
   - Our `dataset_loader.py` supports **both** this layout and the generic `*_CAD.*`, `*_Real.*`, `*_Mask.*`, `*_PartNamesToPixelMap.json` naming convention.
2. **Resolution Differences Across Samples:**
   - `TestCase1` images are `4032 x 3024` (12 MP); `TestCase2` images are `2902 x 2176`.
3. **JSON Key & BMP Channel Encoding:**
   - In `TestCase2/0000.json`, the internal JSON key is `"0000_00.bmp"` even though the mask file on disk is `Mask_00_00.bmp`. The parser handles key mismatches gracefully.
   - `Mask_00_00.bmp` is stored as 3-channel BGR where `B == 0`, `G == 0`, and the `R` channel (`mask[:, :, 2]`) encodes `StencilValue` (`0` = background, `1..32` = part IDs).
4. **Anti-Aliasing Stencil Bleeding (Critical Discovery):**
   - `Mask_00_00.bmp` contains anti-aliased boundary pixels between adjacent parts. For instance, between background (`0`) and `box` (`2`), 1-pixel border averages produce `(0 + 2) / 2 = 1`, which collides with `side_cover` (`StencilValue = 1`, yielding 4,333 raw boundary pixels even though `side_cover` is on the occluded back face in `TestCase1`).
   - Similarly, 18 of 32 CAD parts in `TestCase1` and 24 of 32 CAD parts in `TestCase2` are occluded behind the assembly in that camera viewpoint.
   - **Solution:** Applying a `3x3` morphological opening + distance-transform thickness check (`max_radius >= 2.0 px`) + connected-component area filtering removes 100% of anti-aliasing fringes and separates **Visible CAD Parts** from **Occluded CAD Parts**.

---

## 2. Why Classical Computer Vision Was Selected

A classical OpenCV pipeline was chosen over deep learning because:
1. **Zero Training Data Requirement:** Only 2 CAD assemblies (5 real images total) are provided, with no labeled training set of missing/present parts.
2. **Appearance Invariance:** CAD renders have synthetic colors (teal box, pink cover, yellow bolts) on a black background, whereas real photos show gray-painted steel under room lighting on patterned fabric backgrounds. Gradient-based and edge-orientation cues ignore color and global illumination shifts.
3. **High Explainability:** Every prediction (`Present`, `Absent`, `Uncertain`) is backed by transparent physical measurements (boundary edge recall, gradient orientation cosine, interior 3D shading relief, local pixel shift, and flat-fill fraction).

---

## 3. Pipeline Overview (Problem Statement 1)

1. **Preprocessing & Dimension Normalization:** Resize CAD (`INTER_AREA`/`INTER_LINEAR`) and Mask (`INTER_NEAREST` to preserve discrete IDs) to a common working frame, then filter mask fringes.
2. **Global CAD-to-Real Registration (`registration.py`):**
   - Apply CLAHE + Gaussian smoothing, compute Sobel gradient magnitudes, and run `cv2.findTransformECC` (`MOTION_EUCLIDEAN`) masked to a dilated CAD foreground ROI.
   - This suppresses background clutter (bedsheet/cushion patterns) and corrects ~5–18 px camera/pose shifts.
3. **Per-Part Multi-Cue Detection (`detector.py`):**
   - **Coarse-to-Fine Local Shift Search:** Searches a small radius around the CAD mask boundary to tolerate residual perspective/pose offsets and slightly shifted parts (such as `BG_00_TestImage2.png`).
   - **Boundary Structural Alignment:** Measures Canny Chamfer edge recall (`edge_recall`), strong-edge gradient support (`grad_support`), and unsigned gradient orientation cosine similarity (`|cos(grad_cad, grad_real)|`, invariant to dark-vs-light contrast inversion).
   - **Interior 3D Relief & Texture Integrity:** Distinguishes real 3D hardware (bolts/washers with specular facets and bevel shadows) from empty bolt holes (`TestCase2` missing `Bolts_M8_1`, `Bolts_M8_2`), painted-over surfaces (`BG_00_TestImage.png`), and flat synthetic scribbles (`BG_00_TestImage3.png`).
   - **Protrusion Background Check:** For parts on the outer CAD silhouette, compares Lab color against adjacent background pixels to prevent textured backgrounds (like the floral bedsheet at `hex nut ...003`) from triggering false positives.
4. **3-Class Triage:**
   - `Present` (Green): `confidence >= 0.68`
   - `Uncertain` (Yellow): `0.52 <= confidence < 0.68`
   - `Absent` (Red): `confidence < 0.52`

---

## 4. Limitations & Cases Requiring Manual Verification

1. **Single-View Occlusion:** Parts hidden behind the assembly in the CAD viewpoint cannot be observed in the single real photograph and are reported separately as *Occluded / Non-Visible*. Multi-view capture is required for 100% assembly coverage.
2. **Large Viewpoint / Out-of-Plane Pose Differences:** Global Euclidean ECC assumes the real camera viewpoint is reasonably close (within ~10° in-plane rotation and small perspective tilt) to the CAD render. Large 3D viewpoint changes require PnP/3D pose estimation (covered in Problem Statement 2).
3. **Heavily Textured Backgrounds Along Outer Silhouettes:** Parts protruding on the outer edge of the object against busy backgrounds can introduce spurious edges; the Lab background similarity check mitigates this but extreme clutter may still produce `Uncertain` scores.
4. **Partial Damage / Corrupted Surfaces Inside Intact Neighbors:** When a bolt head is scribbled out or damaged while its surrounding washer remains intact (e.g., `BG_00_TestImage3.png`), edge energy from the washer rim and damage edges places the bolt in the `Uncertain` band (`0.63`), intentionally flagging it for human QA review.
5. **Small Recessed Hardware in Deep Shadow:** Very small nuts inside deep dark cavities (`M8_nuts_3`) have few interior pixels and low SNR, making them sensitive to lighting and pose noise.
6. **No Metric Dimensional Metrology in PS1:** PS1 verifies part *presence* with small local shift tolerance; verifying exact millimeter tolerances or detecting slightly rotated/oversized parts requires camera calibration and homography/3D metrology (Problem Statement 2).

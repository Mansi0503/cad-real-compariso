# CAD vs Real Image Comparison System for Part Presence Detection

A modular classical Computer Vision system (Python, OpenCV, NumPy, Matplotlib, Streamlit) built for the VizExperts AI Developer Intern assignment. It compares a physical assembly photograph against its corresponding CAD rendering and segmentation mask to classify each visible component as **Present**, **Absent**, or **Uncertain**, and includes a complete high-level architecture extension (Problem Statement 2) for calibrated pose and dimensional tolerance inspection.

---

## Key Features

- **Flexible Dataset Ingestion (`src/dataset_loader.py`):**
  - Supports both the provided dataset structure (`FG_00.png`, `Mask_00_00.bmp`, `0000.json`, `BG_00*.png`) and standard `*_CAD.*`, `*_Real.*`, `*_Mask.*`, `*_PartNamesToPixelMap.json` naming.
  - Handles resolution mismatches (`INTER_NEAREST` for masks), BGR red-channel BMP stencil masks, JSON internal key mismatches, and anti-aliasing stencil boundary fringes via morphological opening + distance-transform filtering.
  - Explicitly separates **Visible CAD Parts** from **Occluded CAD Parts** in the camera viewpoint.
- **Edge-Based Global Registration (`src/registration.py`):**
  - Aligns CAD and Mask onto the Real image using masked Sobel gradient-magnitude Euclidean ECC (`cv2.findTransformECC`) inside the dilated CAD foreground ROI—invariant to paint color differences and background fabric clutter.
- **Multi-Cue Classical CV Detector (`src/detector.py`):**
  - Combines constrained local boundary shift search, Chamfer edge recall, strong-gradient support, unsigned gradient orientation cosine similarity, interior 3D shading relief, and flat-fill/empty-hole texture checks.
  - Reliably catches painted-over missing bolts (`BG_00_TestImage.png`), empty bolt holes (`TestCase2/BG_00.png`), scribbled/corrupted bolts (`BG_00_TestImage3.png`), and slightly shifted parts (`BG_00_TestImage2.png`).
- **Visualizations & Reports (`src/visualizer.py`, `src/report.py`):**
  - Generates annotated CAD images, color-coded Real detection overlays (**Green = Present**, **Red = Absent**, **Yellow = Uncertain**), side-by-side comparison composites, and exportable CSV / JSON / Markdown reports.
- **Interactive Streamlit Web App (`app.py`):**
  - Select dataset samples or upload custom files, inspect raw & highlighted images, adjust confidence thresholds, filter results, download images/reports, and view the Problem Statement 2 architecture.

---

## Project Structure

```text
cad-real-comparison/
├── app.py                              # Streamlit web application
├── run_batch_samples.py                # CLI batch runner for all dataset samples
├── requirements.txt                    # Python dependencies
├── README.md                           # Project overview & instructions
├── .streamlit/config.toml              # Streamlit UI theme configuration
├── src/
│   ├── __init__.py
│   ├── dataset_loader.py               # File matching, validation, mask decoding, AA cleanup
│   ├── registration.py                 # Masked gradient-magnitude ECC registration
│   ├── detector.py                     # Multi-cue classical CV part presence detector
│   ├── visualizer.py                   # CAD, Real, and comparison image rendering
│   ├── report.py                       # DataFrame, JSON, and Markdown report builders
│   └── generate_architecture_diagram.py# Problem Statement 2 diagram generator
├── docs/
│   ├── architecture_problem2.png       # High-level PS1 vs PS2 architecture diagram
│   ├── PROBLEM2_ARCHITECTURE.md        # Detailed PS2 metrology & GD&T architecture
│   └── ALGORITHM_AND_LIMITATIONS.md    # CV methodology, dataset findings & limitations
├── tests/
│   └── test_pipeline.py                # Unit & integration tests
├── data/                               # Dataset folder (TestCase1 & TestCase2)
└── outputs/                            # Generated sample output images & reports
```

---

## Installation & Execution

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Run the Streamlit Web Application
```bash
streamlit run app.py
```

### 3. Deploy to Streamlit Community Cloud
This project is preconfigured for Streamlit Community Cloud (`opencv-python-headless` in `requirements.txt`, `.streamlit/config.toml`, `.gitignore`, and an in-app **Download dataset from Google Drive** button when `data/` is not committed to Git):
1. Push the repository to GitHub (excluding `data/` and `outputs/` via `.gitignore`, or commit sample outputs if desired).
2. Go to [share.streamlit.io](https://share.streamlit.io), click **New app**, select your repository/branch, and set **Main file path** to `app.py`.
3. Click **Deploy**.

### 4. Run Batch Verification Across All Dataset Samples
```bash
python run_batch_samples.py --data-dir data --out-dir outputs
```

### 4. Run Automated Tests
```bash
python -m unittest discover -s tests -v
```

---

## Observed Results Across Provided Dataset Samples

All 5 real test images from the dataset were evaluated without fabricating scores:

| Sample | Total CAD JSON | Visible Evaluated | Occluded | Present | Absent | Uncertain | Key Findings |
|---|---:|---:|---:|---:|---:|---:|---|
| `TestCase1 — BG_00.png` | 32 | 14 | 18 | 13 | 1 | 0 | All front/inner visible hardware detected; outer-left `...003` absent at CAD location |
| `TestCase1 — BG_00_TestImage.png` | 32 | 14 | 18 | 11 | 3 | 0 | Top-right `large_washer_1` & `...021` bolt detected **Absent** |
| `TestCase1 — BG_00_TestImage2.png` | 32 | 14 | 18 | 13 | 1 | 0 | Shifted top-right washer & bolt tracked via local shift and detected **Present** |
| `TestCase1 — BG_00_TestImage3.png` | 32 | 14 | 18 | 12 | 1 | 1 | Intact outer washer `large_washer_4` **Present**; scribbled bolt `...017` flagged **Uncertain** |
| `TestCase2 — BG_00.png` | 32 | 8 | 24 | 6 | 2 | 0 | Empty top holes `Bolts_M8_1` & `Bolts_M8_2` detected **Absent**; bottom & left bolts **Present** |

---

## Documentation

- [Algorithm Explanation & Limitations](docs/ALGORITHM_AND_LIMITATIONS.md)
- [Problem Statement 2: High-Level Architecture](docs/PROBLEM2_ARCHITECTURE.md)
- [Architecture Diagram](docs/architecture_problem2.png)

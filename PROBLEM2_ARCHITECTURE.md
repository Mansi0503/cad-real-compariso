# Problem Statement 2 — High-Level Architecture for Position, Orientation & Dimension Verification

## 1. Scope & Distinction: Problem Statement 1 vs. Problem Statement 2

| Capability | Problem Statement 1 (Implemented) | Problem Statement 2 (Proposed Extension) |
|---|---|---|
| **Primary Goal** | Detect **part presence / absence / uncertainty** in a real image relative to a CAD render | Verify **exact 2D/3D location, orientation, physical dimensions (mm), and GD&T tolerances** |
| **Coordinate Space** | Image pixel coordinates (aligned via 2D Euclidean ECC) | Calibrated metric world / CAD assembly coordinates ($\text{mm}$ and degrees) |
| **Camera Model** | Uncalibrated single RGB view | Intrinsically & extrinsically calibrated camera (optionally stereo / depth) |
| **Registration** | Masked Sobel-gradient Euclidean ECC + small per-part local shift | Precision feature + contour matching, RANSAC Homography (planar) or PnP 6-DoF pose estimation |
| **Measurement** | Heuristic multi-cue confidence ($0\text{--}1$) for presence | Sub-pixel edge/ellipse/polygon fitting, centroid offset $(\Delta x, \Delta y)$, rotation error $\Delta \theta$, size error $(\Delta w, \Delta h, \Delta d)$ |
| **Final Verdict** | `Present`, `Absent`, `Uncertain` | `Pass`, `Warn (Near Tolerance)`, `Fail (Missing / Misplaced / Rotated / Wrong Size)` |

![Architecture Diagram](architecture_problem2.png)

---

## 2. End-to-End Architecture (Proposed Extension)

### Stage A — Camera Calibration & Perspective Rectification
- **Intrinsic Calibration:** Offline calibration with a checkerboard or ChArUco target using `cv2.calibrateCamera` yields the camera matrix $K$ and lens distortion vector $(k_1, k_2, p_1, p_2, k_3)$. Every incoming real-world inspection image is undistorted via `cv2.undistort`.
- **Perspective Correction & Metric Scale Recovery:**
  - For planar faces (e.g., side plates, bolted flanges), four known CAD/fiducial reference points or an ArUco/AprilTag calibration fixture on the inspection jig define a planar **Homography** $H$ (`cv2.findHomography` with RANSAC) that warps the real face into an orthographic fronto-parallel view with a known $\text{mm/pixel}$ scale factor.
  - For general 3D assemblies viewed at arbitrary angles, a calibrated **reference gauge** or **PnP (Perspective-n-Point)** pose estimation recovers full 6-DoF camera extrinsics $(R, t)$ relative to the CAD coordinate frame.

### Stage B — CAD Model Coordinate & GD&T Extraction
- Parse the native 3D CAD assembly (`.STEP` / `.IGES` / mesh + metadata) to extract:
  - Nominal 3D bounding boxes, component centroids $(X_i, Y_i, Z_i)$, principal axes, and fastener axis vectors.
  - Nominal dimensions (bolt head across-flats width, washer outer/inner diameter, plate width/height, hole pitch).
  - Engineering tolerances ($\pm \Delta p_{\text{tol}}$ positional tolerance, $\pm \Delta \theta_{\text{tol}}$ angular tolerance, $\pm \Delta d_{\text{tol}}$ dimensional tolerance).
- Project 3D CAD geometry through the estimated camera matrix $K[R \mid t]$ onto the rectified image plane to produce exact sub-pixel nominal contours and expected locations.

### Stage C — Precision CAD-to-Real Image Registration
- **Coarse Alignment:** Structural keypoints (SIFT/AKAZE/SuperPoint on foreground-masked edges or CAD-rendered depth/normal edges) + RANSAC Homography/PnP for robustness to large viewpoint changes.
- **Fine Alignment:** Sub-pixel edge-based Iterative Closest Point (ICP) or Lucas-Kanade / ECC alignment on the primary rigid body (`Box` / chassis datum) so residual frame alignment error is $< 0.5\text{ mm}$.

### Stage D — Part Localization & Geometric Comparison
- Starting from the PS1 presence detector (only evaluating parts confirmed `Present` or `Uncertain`):
  - Extract **sub-pixel edges** (Canny + Steger/gradient-weighted parabolic interpolation or `cv2.cornerSubPix`).
  - Fit **parametric geometric primitives** matched to part type:
    - Circular washers / holes: RANSAC circle or least-squares ellipse fitting (`cv2.fitEllipse`).
    - Hex bolts / nuts: Minimum-area rotated rectangle (`cv2.minAreaRect`) + 6-sided polygon fitting (`cv2.approxPolyDP`) + inscribed/circumscribed circle radii.
    - Plates / covers: Line-segment detection (LSD) + corner intersection fitting.
  - **Optional 3D Vision Upgrade:** Where out-of-plane height matters (e.g., verifying bolt seating depth / partial thread engagement vs flush seating), pair the RGB camera with a structured-light / stereo depth sensor (`RGB-D`) to perform 3D point-cloud ICP against the CAD mesh and measure $Z$-axis protrusion in $\text{mm}$.

### Stage E — Position & Orientation Verification
- Transform fitted real part centroids $(u_{\text{real}}, v_{\text{real}})$ into CAD datum coordinates via $H^{-1}$ or ray-plane intersection:
  - **Positional Error:** $\Delta p = \sqrt{(x_{\text{real}} - x_{\text{cad}})^2 + (y_{\text{real}} - y_{\text{cad}})^2}$ in $\text{mm}$.
  - **Orientation Error:** $\Delta \theta = \min_k |\theta_{\text{real}} - \theta_{\text{cad}} + k \cdot \text{sym}|$ (accounting for $60^\circ$ rotational symmetry on hex bolts and $360^\circ$ invariance on circular washers).
- Flag **Misplaced** if $\Delta p > \Delta p_{\text{tol}}$ (note: `BG_00_TestImage2.png` in the current dataset is a real preview of a shifted bolt where PS1 marks it `Present` with a pixel shift, whereas PS2 would flag it `Fail — Misplaced`).
- Flag **Rotated** if $\Delta \theta > \Delta \theta_{\text{tol}}$ (for non-axisymmetric parts such as slanted plates, brackets, or covers).

### Stage F — Dimension Measurement & Tolerance Checking
- Measure calibrated physical dimensions from fitted contours:
  - Width / height $(W_{\text{real}}, H_{\text{real}})$, across-flats distance, or outer diameter $D_{\text{real}}$ in $\text{mm}$.
- Compare against nominal CAD dimensions and flag **Incorrectly Sized (Oversized / Undersized)** when $|D_{\text{real}} - D_{\text{cad}}| > \Delta d_{\text{tol}}$ (e.g., an M8 bolt installed in an M10 location).

### Stage G — Final Pass / Fail Inspection Reporting
- Aggregate per-part checks into a deterministic GD&T verdict:
  - `FAIL` if any critical part is Missing, Misplaced, Rotated, or Out-of-Tolerance.
  - `WARN` if within $80\%\text{--}100\%$ of tolerance limit or low edge SNR.
  - `PASS` if all evaluated parts satisfy presence, pose, and dimensional specs.
- Output structured JSON/CSV audit logs, deviation vector overlays, and dimensional tolerance charts.

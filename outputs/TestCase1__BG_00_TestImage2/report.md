# CAD vs Real Inspection Report — TestCase1 — BG_00_TestImage2.png

## Summary
- **Total parts in CAD JSON:** 32
- **Visible CAD parts evaluated:** 14
- **Occluded / not visible in CAD view:** 18
- **Present parts detected:** 13
- **Absent / missing parts:** 1
- **Uncertain detections (manual check):** 0
- **Mean detection confidence:** 0.826
- **Global ECC alignment:** applied=True (dx=9.2 px, dy=-14.37 px, rot=0.476 deg)

## Part Lists
- **Present:** box, large_washer_5, large_washer_4, large_washer_3, large_washer_2, large_washer_1, M8_nuts_3, hex nut style 1 gradeab_iso-7_BRep_1.019, hex nut style 1 gradeab_iso-7_BRep_1.020, hex nut style 1 gradeab_iso-7_BRep_1.021, hex nut style 1 gradeab_iso-7_BRep_1.017, hex nut style 1 gradeab_iso-7_BRep_1.018, hex nut style 1 gradeab_iso-7_BRep_1.028
- **Absent:** hex nut style 1 gradeab_iso-7_BRep_1.003
- **Uncertain:** None

## Detailed Part Results
| # | Part Name | Pixel Value | Status | Confidence | Shift (px) | Diagnostic Note |
|---|---|---|---|---|---|---|
| 1 | box | `2` | **Present** | 0.861 | `(-8, +5)` | Strong boundary contour alignment, gradient orientation, and 3D relief |
| 2 | large_washer_5 | `6` | **Present** | 0.860 | `(+0, +23)` | Strong structural & boundary match (detected with +0,+9 px local offset) |
| 3 | large_washer_4 | `7` | **Present** | 0.759 | `(-20, +10)` | Strong structural & boundary match (detected with -8,+4 px local offset) |
| 4 | large_washer_3 | `8` | **Present** | 0.869 | `(+20, +8)` | Strong structural & boundary match (detected with +8,+3 px local offset) |
| 5 | large_washer_2 | `9` | **Present** | 0.872 | `(+0, +10)` | Strong boundary contour alignment, gradient orientation, and 3D relief |
| 6 | large_washer_1 | `10` | **Present** | 0.799 | `(-25, -5)` | Strong structural & boundary match (detected with -10,-2 px local offset) |
| 7 | M8_nuts_3 | `16` | **Present** | 0.824 | `(+3, -18)` | Strong boundary contour alignment, gradient orientation, and 3D relief |
| 8 | hex nut style 1 gradeab_iso-7_BRep_1.019 | `22` | **Present** | 0.875 | `(-18, -13)` | Strong boundary contour alignment, gradient orientation, and 3D relief |
| 9 | hex nut style 1 gradeab_iso-7_BRep_1.020 | `23` | **Present** | 0.863 | `(-3, +0)` | Strong boundary contour alignment, gradient orientation, and 3D relief |
| 10 | hex nut style 1 gradeab_iso-7_BRep_1.021 | `24` | **Present** | 0.894 | `(+30, +15)` | Strong structural & boundary match (detected with +12,+6 px local offset) |
| 11 | hex nut style 1 gradeab_iso-7_BRep_1.017 | `25` | **Present** | 0.839 | `(-20, +23)` | Strong structural & boundary match (detected with -8,+9 px local offset) |
| 12 | hex nut style 1 gradeab_iso-7_BRep_1.018 | `26` | **Present** | 0.905 | `(-5, +15)` | Strong boundary contour alignment, gradient orientation, and 3D relief |
| 13 | hex nut style 1 gradeab_iso-7_BRep_1.003 | `27` | **Absent** | 0.426 | `(-8, +8)` | Protruding CAD region matches background appearance (no physical protrusion found) |
| 14 | hex nut style 1 gradeab_iso-7_BRep_1.028 | `32` | **Present** | 0.911 | `(-8, -3)` | Strong boundary contour alignment, gradient orientation, and 3D relief |

## Occluded / Non-Visible CAD Parts (Not Evaluated)
The following parts exist in the CAD assembly JSON but have 0 genuine pixels in this camera viewpoint's segmentation mask (excluding 1-pixel anti-aliasing fringes):

`side_cover` (ID 1), `slanted_plate` (ID 3), `small_washer_2` (ID 4), `small_washer_1` (ID 5), `M10_nuts_5` (ID 11), `M10_nuts_4` (ID 12), `M10_nuts_3` (ID 13), `M10_nuts_2` (ID 14), `M10_nuts_1` (ID 15), `M8_nuts_6` (ID 17), `M8_nuts_5` (ID 18), `M8_nuts_4` (ID 19), `M8_nuts_1` (ID 20), `M8_nuts_2` (ID 21), `hex nut style 1 gradeab_iso-7_BRep_1.004` (ID 28), `hex nut style 1 gradeab_iso-7_BRep_1.001` (ID 29), `hex nut style 1 gradeab_iso-7_BRep_1.002` (ID 30), `hex nut style 1 gradeab_iso-7_BRep_1.027` (ID 31)
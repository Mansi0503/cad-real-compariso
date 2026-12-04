# CAD vs Real Inspection Report — TestCase2 — BG_00.png

## Summary
- **Total parts in CAD JSON:** 32
- **Visible CAD parts evaluated:** 8
- **Occluded / not visible in CAD view:** 24
- **Present parts detected:** 6
- **Absent / missing parts:** 2
- **Uncertain detections (manual check):** 0
- **Mean detection confidence:** 0.746
- **Global ECC alignment:** applied=True (dx=4.66 px, dy=-16.17 px, rot=0.338 deg)

## Part Lists
- **Present:** Side cover-1, Bolts_M10_5, Bolts_M10_1, Bolts_M8_4, Bolts_M8_3, Box
- **Absent:** Bolts_M8_2, Bolts_M8_1
- **Uncertain:** None

## Detailed Part Results
| # | Part Name | Pixel Value | Status | Confidence | Shift (px) | Diagnostic Note |
|---|---|---|---|---|---|---|
| 1 | Side cover-1 | `2` | **Present** | 0.760 | `(-5, +9)` | Strong boundary contour alignment, gradient orientation, and 3D relief |
| 2 | Bolts_M10_5 | `15` | **Present** | 0.877 | `(+18, +18)` | Strong structural & boundary match (detected with +10,+10 px local offset) |
| 3 | Bolts_M10_1 | `19` | **Present** | 0.893 | `(-5, +20)` | Strong structural & boundary match (detected with -3,+11 px local offset) |
| 4 | Bolts_M8_4 | `28` | **Present** | 0.908 | `(+7, +18)` | Strong structural & boundary match (detected with +4,+10 px local offset) |
| 5 | Bolts_M8_3 | `29` | **Present** | 0.884 | `(+2, +22)` | Strong structural & boundary match (detected with +1,+12 px local offset) |
| 6 | Bolts_M8_2 | `30` | **Absent** | 0.401 | `(-2, -5)` | Low gradient support and flat interior consistent with an empty hole or missing part |
| 7 | Bolts_M8_1 | `31` | **Absent** | 0.504 | `(+18, +9)` | Low gradient support and flat interior consistent with an empty hole or missing part |
| 8 | Box | `32` | **Present** | 0.744 | `(+0, +0)` | Strong boundary contour alignment, gradient orientation, and 3D relief |

## Occluded / Non-Visible CAD Parts (Not Evaluated)
The following parts exist in the CAD assembly JSON but have 0 genuine pixels in this camera viewpoint's segmentation mask (excluding 1-pixel anti-aliasing fringes):

`Side cover 2` (ID 1), `Large_washer-2` (ID 3), `Large_washer-3` (ID 4), `Large_washer-4` (ID 5), `Large_washer-5` (ID 6), `Large_washer-1` (ID 7), `Small_Washer_2` (ID 8), `Small_Washer_1` (ID 9), `Nuts_M10_5` (ID 10), `Nuts_M10_4` (ID 11), `Nuts_M10_3` (ID 12), `Nuts_M10_2` (ID 13), `Nuts_M10_1` (ID 14), `Bolts_M10_4` (ID 16), `Bolts_M10_3` (ID 17), `Bolts_M10_2` (ID 18), `Nuts_M8_6` (ID 20), `Nuts_M8_5` (ID 21), `Nuts_M8_4` (ID 22), `Nuts_M8_3` (ID 23), `Nuts_M8_2` (ID 24), `Nuts_M8_1` (ID 25), `Bolts_M8_6` (ID 26), `Bolts_M8_5` (ID 27)
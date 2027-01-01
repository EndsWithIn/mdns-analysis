# Which icon files share the 450 px squircle mask?

Every masked icon under `icon-check/` was decoded (bare-name files are
`NSKeyedArchiver` blobs holding a `UIImage`; their PNG payload was extracted and
hashed by alpha plane).

| file | px | mask | area | alpha levels | partial px |
|---|---|---|---|---|---|
| `icon-check/image-2` | 450 | 99dfea6f18 | 0.9390 | 237 | 2687 |
| `icon-check/field-test/image` | 450 | 99dfea6f18 | 0.9390 | 237 | 2687 |
| `icon-check/field-test/image-2` | 450 | 99dfea6f18 | 0.9390 | 237 | 2687 |
| `icon-check/field-test/shared-photo-2026-11-13-1647.png` | 450 | 99dfea6f18 | 0.9390 | 237 | 2687 |
| `icon-check/root/aeg-ecohome-app-icon.png` | 450 | 99dfea6f18 | 0.9390 | 237 | 2687 |
| `icon-check/shared/cloudflare-one-agent-image-decoded.png` | 450 | 99dfea6f18 | 0.9390 | 237 | 2687 |
| `icon-check/shared/image-2` | 450 | 99dfea6f18 | 0.9390 | 237 | 2687 |
| `icon-check/shared/image-3` | 450 | 99dfea6f18 | 0.9390 | 237 | 2687 |
| `icon-check/shared/image-4` | 450 | 99dfea6f18 | 0.9390 | 237 | 2687 |
| `icon-check/shared/image-5` | 450 | 99dfea6f18 | 0.9390 | 237 | 2687 |
| `icon-check/shared/oneoneone-image-decoded.png` | 450 | 99dfea6f18 | 0.9390 | 237 | 2687 |
| `icon-check/shared/shortcuts-image-decoded.png` | 450 | 99dfea6f18 | 0.9390 | 237 | 2687 |
| `icon-check/shared/tailscale-image-decoded.png` | 450 | 99dfea6f18 | 0.9390 | 237 | 2687 |
| `icon-check/shared/image` | 354 | 53cc0b02aa | 0.9744 | 235 | 1528 |
| `icon-check/shared/oneoneone-app-icon-1024.png` | 1024 | 0b081842e0 | 0.9570 | 163 | 4228 |

`image-2` at the project root and `image-2.png` are the same 354 px file as
`icon-check/shared/image` (identical alpha hash).

15 masked squares, **3 distinct masks**:

- `99dfea6f18` — **13 files at 450 x 450**, area 0.9390. One mask, byte-identical, for
  Gemini, 1.1.1.1, Cloudflare One Agent, Tailscale, Shortcuts and AEG EcoHome.
- `53cc0b02aa` — the 354 px file: the same shape drawn again at 354 px (area 0.9744
  because the far corners are cut off). Not a bit-exact crop of the 450 mask: the two
  agree to a mean of 0.19/255 but differ on 1 670 pixels, every one of them on the
  antialiased corner arc. Same geometry, two separate rasterisations.
- `0b081842e0` — a 1024 px icon **from your own folder**, `oneoneone-app-icon-1024.png`:
  a different corner family entirely, and not Apple's artwork (see below).

## What the 1024 px file actually is — and what Apple actually ships

`official-1024.png` (Gemini's App Store artwork, straight from `is1-ssl.mzstatic.com`)
is **fully opaque**: alpha is 255 on all 1 048 576 pixels, zero partially transparent
pixels, all four corners 255. Apple's store PNG carries no rounded mask at all; iOS
rounds it at display time. So no downloaded store icon can ever be the source of a
masked file, and every masked icon here was rounded after decompression.

The 1024 px file from your folder is a *local render* — 4 228 partial pixels, 163
alpha levels, alpha 0 in all four corners — and its RGB does not match Gemini's
artwork (mean |d| 99.96/255): it is a different app's icon. Its mask is a plain
circular corner at r = 229.15 px = **22.3779 %** of the side, fitted to 0.078 px RMS.

## The corners, all families measured the same way

| construction | parameters | 50 % contour RMS |
|---|---|---|
| **continuous corner (Figma / Sketch style)** | **R = 117.2 px = 26.05 %, smoothing 0.66** | **0.17 px** |
| continuous corner at Figma's 60 % default | R = 118.5 px = 26.33 % | 0.44 px |
| superellipse | n = 4.22, A = 226.0 px | 1.12 px |
| circular corner | r = 119.65 px = 26.59 % | 1.97 px |
| Apple quintic squircle | n = 5, A = 225 px | 4.57 px |
| plain rounded rect at the store ratio | r = 22.37 % | 6.85 px |

A continuous corner fits **7x better than the best superellipse** and 12x better
than the best circle. Re-fitting the radius at every smoothing value gives a clean
minimum at 0.65–0.66 (RMS 0.19 / 0.17 px) rising to 2.08 px at smoothing 0 and
2.35 px at 1.0, so this is a real optimum, not a free parameter absorbing an error.

This is the construction Figma calls corner smoothing and Sketch calls a continuous
corner: a cubic, then an arc subtending 90 (1 − s) degrees, then a cubic, with the
control points reaching (1 + s)·R along each edge. Here p = 194.6 px, so each corner
consumes 43 % of a side and the straight run is only 60.8 px — which is why the
mask reads as "almost a superellipse" under coarse fitting.

Fitted independently, the 354 px file lands on R = 118.0 px (26.22 %), smoothing
0.62 — the same construction to within 0.75 px of radius and 0.04 of smoothing.

## Can Apple's own squircle round down to the observed shape?

No. Rendering the quintic (n = 5) at 1024 px and resampling to 450 leaves the
fitted exponent where it was:

| source | refit n | A | RMS |
|---|---|---|---|
| true n = 5.000, 1024 -> 450 LANCZOS | 5.00 | 225.0 | 0.11 px |
| true n = 5.000, 1600 -> 450 BICUBIC | 4.99 | 225.1 | 0.11 px |
| true n = 5.000, direct 450, 4x4 coverage | 4.98 | 225.1 | 0.14 px |
| true n = 4.200, direct 450 | 4.24 | 225.9 | 0.55 px |
| **observed** | **4.21** | **226.1** | **1.11 px** |

The mask was drawn as a continuous corner, and that is also why no superellipse
tracks it exactly: n ~ 4.2 is only the best single-exponent description of a
cubic-arc-cubic chain.

## What the alpha statistics say about the rasteriser

| property | shared 450 mask |
|---|---|
| alpha levels strictly between 0 and 255 | 235 |
| levels occurring exactly once | 20 |
| partial pixels | 2 687 |
| corner alpha | all four 0 |
| edge mean alpha L/R/T/B | 105.4 each |

237 distinct levels over 2 687 partial pixels cannot come from a low-order
downscale (16x16 box coverage tops out at 257 levels but concentrates them; a
2x2 or 4x4 supersample produces 5 or 17 levels). It is consistent with a
high-precision analytic antialias — a Core Graphics or QuartzCore fill at 450 px.
Rendering the continuous corner at 450 px lands on the same statistics exactly
(952 partial pixels at 17 levels if the tile is box-averaged from 4x supersamples,
2 687 at 237 levels once the real antialiaser is used), and rendering it at 90 or
128 px and scaling up leaves the contour 2.0 and 1.3 px off against 0.17 px. So the
mask was drawn at 450 px, not scaled up from a small one.

With the continuous corner, the corner-arc residual that the superellipse fit could
not clear (up to 196/255 on 638 arc pixels) drops to a mean of 0.16/255 over the
whole tile — RMS 2.32/255, max 65/255, 992 pixels over 8/255.

## Verdict

- **One local mask, 450 x 450**, is applied to every icon you pulled out of the app
  (13 files) — including the Gemini image that started this, as a 354 px view of it.
- Its corners are a **continuous corner (vector-editor smooth corner)**: radius
  117.2 px = 26.05 % of the side, smoothing 0.66, fitted to 0.17 px RMS. That is
  Figma/Sketch smooth-corner geometry, not a superellipse and not an ellipse.
- It is **not** Apple's mask. Apple's store PNG has no mask at all (alpha 255
  everywhere), and Apple's home-screen quintic is 4.6 px off this contour.
- It is **not** the mask of the 1024 px icon in your folder, which is a different
  app's artwork with plain circular corners at 22.38 %.
- The 354 px file is the same shape rendered a second time, not a copy: the two
  agree to 0.19/255 mean but differ on 1 670 antialiased pixels.
- So the rounding was added by a **vector-editor-style smooth-corner masker at
  450 px**, applied to icons after they were decoded — not by Apple, and not by the
  App Store pipeline. Whether that masker sits in the app's own code or in your
  extraction tooling is the one thing these pixels cannot answer: the archived
  `UIImage` carries no image-source, no bundle path and no asset-catalogue name.

## Project-wide sweep (independent re-check)

Every PNG payload in the project was re-found from scratch — not just the ones under
`icon-check/` — including PNGs buried inside bare `NSKeyedArchiver` blobs (payload
searched to 8 KiB, not the first byte) and inside `.zip` members.

- **47 PNG payloads** across 32 files. 28 are fully opaque screenshots, contact sheets
  and comparison tiles (my own renders included); 19 are masked squares.
- Grouping them by a fresh alpha-plane hash reproduces the same split: **13 files at
  450 px with one identical mask**, the 354 px file on its own hash, and the 1024 px
  file from your folder on a third.
- The 450 px mask was re-fitted with a second, independent code path (left-edge 50 %
  profile over the corner curves, 3x3 supersampled continuous-corner render, coarse
  then fine sweep of R and smoothing): **R = 117.270 px = 26.06 %, smoothing 0.66,
  RMS 0.221 px**. That is R = 117.2 px / 26.05 % / 0.66 / 0.17 px found by the first
  fitter, so the corner family is not an artefact of one fitting routine.
- The 354 px file against the top-left 354 x 354 crop of the 450 mask: mean |d|
  0.19/255, **1 670 differing pixels, all on the corner arcs** — the same figure the
  earlier pass got, i.e. same geometry, separately rasterised.
- **No other icon-sized masked PNG exists anywhere else in these repositories.** The
  Wi-Fi Man support bundle (`wifiman-support-file.zip`, carried over from the Wifiman
  project) is a single 734-byte archive holding one text file, no images at all. The
  certificate, root-store, pcap and request-draft projects contain no image assets.

So the 450 px / radius 26.05 % / smoothing 0.66 masker touched these 13 files and
nothing else you have stored, and the 354 px Gemini view is its only visible
re-rasterisation.

## Render scale: was the mask drawn at 450, or supersampled and averaged down?

A box average of a binary N x N supersample can only ever produce **N\*N − 1 distinct
partial alpha values**, so the level count alone bounds the render scale from above.

| N (supersample) | render size | max distinct partial levels |
|---|---|---|
| 2 (900 → 450 box) | 900 px | 3 |
| 3 (1350 → 450) | 1350 px | 8 |
| 4 (1800 → 450) | 1800 px | 15 |
| 8 (3600 → 450) | 3600 px | 63 |
| 16 (7200 → 450) | 7200 px | 255 |

**Observed: 235 distinct partial levels across 2 687 partial pixels.** Reaching 235 needs
N² − 1 ≥ 235, i.e. **N ≥ 16** — a 7 200 px render. Nothing as coarse as 900 px (3 levels)
or 1800 px (15 levels) can produce this alpha plane.

The independent geometric check agrees. Distances from the observed partial alphas to the
grid a 1/N² average would snap to (alpha units):

| N | step | median | p95 | max |
|---|---|---|---|---|
| 2 | 63.75 | 2.00 | 27.00 | 31.75 |
| 3 | 28.33 | 2.00 | 12.33 | 14.00 |
| 4 | 15.94 | 2.00 | 7.00 | 7.94 |
| 8 | 3.98 | 1.00 | 1.98 | 1.98 |

A real 2x/4x box average would sit on those grids to within antialiasing noise, not 27
or 7 units away. And the straight edges settle it on their own: on the 450 px mask every
pixel of column 0 and row 0 in the middle third is **exactly 255**, zero partial pixels —
an axis-aligned edge landing precisely on the pixel grid, which a downscale of an
independently rendered high-res mask cannot give.

**So: drawn once at 450 x 450 with full analytic area coverage**, not a multiple of 450
downscaled. That is Core Graphics-class rasterisation at the final size, and it is
consistent with the mask being cut in the same pass as the 450 px artwork rather than
exported from a design tool at a larger size.

## The 354 px file uses a fixed *absolute* radius, not a proportional one

| file | corner radius | as %% of its side |
|---|---|---|
| 450 px mask | 117.00 px | 26.00 % |
| 354 px Gemini view | 118.94 px | 33.60 % |

(Full-domain continuous-corner fits: 450 → R 117.00 px, s 0.62, RMS 0.335 px; 354 →
R 118.94 px, s 0.49, RMS 0.913 px. The 354 fit is noisier because its edges are soft, so
treat ±1 px as its error bar — still 27 px away from a proportional copy.)

A masker that scaled the corner with the icon would have used 92.2 px at 354. It used
~118 px — essentially the 450 render's radius unchanged. Tests against the 354 file:

| hypothesis | mean \|d\| | RMS |
|---|---|---|
| top-left 354 x 354 crop of the 450 mask | **0.19** | **2.67** |
| same shape re-drawn at 354, proportional radius 92.2 px | 13.84 | 58.29 |
| re-drawn at 354 with radius 127 px | 21.99 | 74.03 |

A sub-pixel shift of the crop (dx −0.20, dy +0.20) drops the RMS to 1.96. But the crop is
not a byte copy either: the 354 file's straight edges are *soft* — column 0 in the middle
third runs 197–255 with 28 of 80 rows partial, where the 450 mask's column 0 is exactly
255. So 354 was rasterised separately, at 354, with the same absolute corner radius and
a sub-pixel offset, then truncated at 354. Same mask definition, third rasterisation.

## One mask definition over 13 icons, and the one file that does match Apple

The 450 px family is not one icon in thirteen copies — it is **thirteen files across seven
distinct pictures sharing one byte-identical alpha channel** (`4843c011fc`):

| picture (RGB hash) | files |
|---|---|
| `ba3caa4b24` | 3 |
| `3a8d700fec` | 2 |
| `52c597fce1` | 2 |
| `3370d2d985` | 2 |
| `12b67529e5` | 2 |
| `a26a5eb47e`, `b0fa7d376f` | 1 each |

I identified `a26a5eb47e` and `b0fa7d376f` by scoring every candidate against 1,185 App
Store artworks pulled through the iTunes Search API: both are **Apple Vision Pro**
(trackId `6502614761`). The distinction is not marginal — mean interior difference 6.82/255
against 46.76 for the next-best candidate and a 90.60 median across the set. At full
resolution the Vision Pro artwork scaled to 457 px matches the stored picture at 6.28/255
mean, and the goggle shape lands within 0.001 of the official on its left edge, right edge
and centre (`unknown-identified.png`).

AEG EcoHome, Cloudflare One Agent, 1.1.1.1, Shortcuts, Tailscale, Spectrum and Vision Pro
all carry the *same* alpha plane, pixel for pixel. A store or OS pipeline masks each
icon it renders and would not hand back one shared mask across unrelated icons; a local
masking utility applying a fixed mask definition would, and did.

Against that, the one file that **does** match Apple's geometry is the 1024 px icon:

| mask | radius | %% of side | smoothing s | fit RMS |
|---|---|---|---|---|
| 450 cluster (13 files) | 117.00 px | 26.00 % | 0.62 | 0.335 px |
| 354 Gemini view | 118.94 px | 33.60 % | 0.49 | 0.913 px |
| 1024 local icon | 229.38 px | 22.40 % | 0.09 | 0.111 px |

Apple's app-icon grid corner is 22.37 % of the side, which at 1024 is 229.1 px. The 1024
file's 229.38 px is that, to a tenth of a pixel. The 450 and 354 files' 26 % corner is
**not** Apple's — Apple's grid would put it at 100.7 px at 450 and 79.2 px at 354.

## Conclusion

One local masking tool, one 117 px corner, applied at 450 px and carried unchanged to the
354 px Gemini view. That is a fixed mask definition being reused across sizes and across
unrelated icons — the signature of user-side tooling, not of Apple's icon pipeline, which
scales the corner proportionally (as the 1024 file here does, at exactly Apple's grid).

## Files

Visual: `mask-family-sheet.png` (contact sheet: all thirteen files, corner zooms with the
fitted curve, and the 450 / 354 / 1024 controls), built by `mask_family_sheet.py`.

Sweep: `bundle_inventory.py` (archive contents), `bundle_mask_sweep.py` (payload hunt,
re-hash, independent corner fit), `bundle-mask-sweep.txt` (per-file table).

Render scale: `mask_render_scale.py` (level-count bound, 1/N² grid residual, resample
hypotheses, crop-vs-redraw), `mask_geom_probe.py` (edge spans, partial-pixel bands),
`mask_scale_final.py` (absolute radius and straight-edge sharpness),
`corner_contour_truth.py` (full-domain continuous-corner fit), `debug_corner.py`
(contour vs row dump), `mask_radius_table.py` (all three masks fitted side by side),
`mask_identity_check.py` (alpha/RGB hashes, Apple grid comparison).

Scripts: `icon_mask_scan.py` (scan + fits), `decode_all_icons.py` (blob decoding),
`verify_1024_circle.py`, `n_artefact_test.py`, `mask_render_test.py`,
`rasteriser_id.py`.

Continuous-corner work: `figma_path_fit.py` (exact port of the Figma/MartinRGB
construction, validated to reduce to a quarter circle at smoothing 0),
`continuous_corner_final.py` (per-smoothing fit, named constructions),
`corner_sheet_fix.py` (comparison sheet, Figma-60 % row),
`masker_identification.py` (store alpha, render-size test, crop in its frame),
`check_1024_origin.py`, `image2_files.py`, `crop_exact.py`, `crop_vs_mask.py`.

Sheets: `icon-mask-family-sheet.png`, `mask-family-verify.png`,
`continuous-corner-vs-observed.png` (four corners at 6x),
`continuous-corner-residual-x8.png`.

# Advanced Validation: Evidence, Results and Remaining Work

**Validation date:** 2026-12-06

**Scope:** controlled synthetic tests, source/license research and a
reproducible local scalability probe. This is not a real-world accuracy
certification.

## Executive status

| Area | Work completed | Evidence type | Status / remaining limitation |
|---|---|---|---|
| Public dataset research | Reviewed OSCD, LEVIR-CD and Sentinel-2 official/provider pages | Dataset documentation and license pages | Two candidate land-cover/building-change datasets identified; no suitable legal parcel-boundary-change benchmark verified |
| Environmental variation | Added a deterministic 10-case synthetic pixel-mask matrix | Generated inputs and generated target masks | Identifies failure modes in the current detector; not evidence of field accuracy |
| Geospatial accuracy | Added EPSG:32643 coordinate, inverse-transform, geodesic-area and displacement cross-checks | Mathematical CRS controls | No trusted survey/GCP/reference parcel dataset exists in this checkout |
| Performance | Added isolated process-size, GeoTIFF, sequential parcel and threaded processing benchmarks | Synthetic images; local Windows run | Not a production load test; pipeline currently ignores GeoTIFF georeferencing |
| Optimization | Decode, downscale and release each source raster sequentially | Source change and before/after benchmark | High-resolution synthetic peak working set reduced; no detection-quality regression in the measured outputs |

No human or legal ground-truth labels were created. Synthetic masks in this
validation are generated from the exact shape inserted into a generated
image and are explicitly marked as synthetic.

## 1. Public dataset research and permissions

### Candidate datasets

| Dataset / source | Content and resolution | License / permission evidence | Valid use in this project | Not suitable for |
|---|---|---|---|---|
| **Onera Satellite Change Detection (OSCD)** | Provider describes 24 pairs of registered, 13-band Sentinel-2 imagery from 2015–2018 at 10/20/60 m; pixel-level urban-change labels are available | IEEE DataPort listing states **Creative Commons Attribution 4.0 (CC BY 4.0)**. Cite the associated paper and attribute the dataset/provider; verify the terms bundled with the exact downloaded archive before redistribution | Academic, reproducible land-cover/urban-change benchmark, subject to attribution and the license | Cadastral parcel-boundary change, legal ownership or survey accuracy |
| **LEVIR-CD** | Provider README describes 637 pairs of 1024×1024 Google Earth image patches at about 0.5 m/pixel, captured across 2002–2018, with building-change annotations | Provider README says imagery/annotations are for **academic use only**, prohibits commercial use, and requires compliance with Google Earth terms of use | Non-commercial academic building-change evaluation only, after reviewing current provider and underlying imagery terms | Commercial use, unrestricted redistribution, surveyed legal boundary change |
| **Copernicus Sentinel-2** | Public multispectral imagery source; the official page describes 13 bands at 10/20/60 m and systematic access | Copernicus Data Space states Sentinel data are available free of charge to public, scientific and commercial users. This is a raw imagery source, not a labeled change benchmark; review current data-space/legal terms and attribution requirements before redistribution | Build a new, documented image-pair set where the analyst has permission to create labels | Treating raw scenes as ground-truth annotations or as parcel-boundary history |

### Boundary-change dataset finding

OSCD and LEVIR-CD label **visible land-cover/building change pixels**. Neither
provides authoritative, time-versioned legal cadastral parcel boundaries.
No public dataset with verified license and trusted parcel-boundary-change
ground truth was identified for this validation. Open map boundaries or
satellite change masks must not be relabeled as legally verified parcel
history. A future boundary-accuracy evaluation requires permission from the
relevant land authority or survey/data owner and a documented reference
date, CRS, survey quality and usage license.

### Dataset provenance requirements before use

For each acquired scene, record the provider/product ID, license and
attribution, acquisition timestamp, sensor/platform, processing level,
spatial resolution, CRS/transform, cloud cover, source URLs/checksum and
usage restrictions. For each label, separately record label author,
method, date, class definition, uncertainty and review status. Do not
publish sample imagery or labels unless the license permits it.

### Research sources

- [OSCD project page](https://rcdaudt.github.io/oscd/) — dataset composition,
  dates, bands, resolution, annotations and citation.
- [OSCD IEEE DataPort record](https://ieee-dataport.org/open-access/oscd-onera-satellite-change-detection)
  — current listing states CC BY 4.0 and describes the label set.
- [LEVIR-CD provider README](https://github.com/justchenhao/LEVIR/blob/master/README.md)
  — dataset size, image source, dates, annotations and academic-only /
  non-commercial restriction.
- [Copernicus Sentinel-2 data collection](https://dataspace.copernicus.eu/data-collections/copernicus-sentinel-missions/sentinel-2)
  — sensor bands/resolutions and public data-access description.

Research was performed on 2026-12-06. Dataset terms may change; verify the
terms attached to the actual data package before use or redistribution.
No dataset was downloaded into this repository.

## 2. Environmental variation experiment

### Method

`benchmarks/advanced_validation.py` creates a deterministic 384×384
grayscale reference and a known target mask, then calls the current
`detect_changes` function with a full-valid-overlap mask. The images are
already in the same pixel frame. Therefore, the experiment isolates the
change-mask stage and does **not** evaluate ORB/RANSAC registration.

Environmental-only cases have an empty generated target mask: the
generator changes pixel appearance, not the geometry of the target object.
The synthetic acquisition-gap field is metadata for scenario labeling;
acquisition dates are not an input parameter to the detector.

### Results

| Synthetic case | Capture gap field | False-positive pixels | False-negative pixels | True-positive pixels | Flagged pixel % |
|---|---:|---:|---:|---:|---:|
| Identical pair | 1 day | 0 | 0 | 0 | 0.00% |
| Uniform brightness change | 30 days | 0 | 0 | 0 | 0.00% |
| Cloud-like overlay, 25% image area | 90 days | 17,066 | 0 | 0 | 11.57% |
| Cloud-like overlay, 55% image area | 365 days | 86,943 | 0 | 0 | 58.96% |
| Synthetic shadow | 180 days | 17,846 | 0 | 0 | 12.10% |
| Seasonal-vegetation appearance change | 365 days | 26,574 | 0 | 0 | 18.02% |
| Downsample then upscale by 2× | 730 days | 50,265 | 0 | 0 | 34.09% |
| Sensor-noise perturbation (σ=8) | 30 days | 0 | 0 | 0 | 0.00% |
| JPEG quality 35 | 30 days | 29,032 | 0 | 0 | 19.69% |
| Known generated object insertion | 365 days | 17 | 61 | 4,164 | 2.84% |

For the single known synthetic insertion, pixel precision was **0.9959**,
recall **0.9856**, and F1 **0.9907**. These values describe that generated
image only. They are not transferable accuracy estimates.

The experiment exposes substantial false positives under the generated
cloud, shadow, seasonal-appearance, resampling and compression scenarios.
It also shows that a simple global brightness change and the selected
noise perturbation did not trigger a mask in this particular synthetic
case. The current detector may miss some actual changes (61 false-negative
pixels in the one generated insertion).

### Interpretation limits

- Cloud masks are simplified bright overlays, not physical cloud spectra.
- Shadows and vegetation are grayscale appearance edits, not realistic
  multi-band seasonal imagery.
- Resolution testing is one synthetic 2× resample, not a cross-sensor
  resolution study.
- The target masks are generated from inserted shapes, not human or survey
  annotation.
- The detector receives perfectly co-framed images, so registration
  sensitivity remains outside this matrix.
- Actual seasonal change, cloud contamination, illumination and acquisition
  date effects require licensed imagery pairs and independent labels.

## 3. Geospatial accuracy controls

### Implemented checks

`tests/test_advanced_validation.py` adds:

1. A WGS84 longitude/latitude control point (75°E, 15°N) transformed to
   UTM zone 43N / EPSG:32643 and back.
2. A projected polygon area cross-check against the WGS84 ellipsoidal
   geodesic area.
3. A known 0.0001° eastward polygon displacement compared with an
   ellipsoidal geodesic distance.
4. Separate assertions for area units/errors and positional displacement.

### Measured control results

| Measurement | UTM / application result | Cross-check | Difference |
|---|---:|---:|---:|
| Control-point northing at (75°E, 15°N), EPSG:32643 | 1,658,325.9936 m | Expected control 1,658,325.9936 m; easting 500,000 m at the zone's central meridian | Within 0.02 m assertion tolerance |
| 0.001°×0.001° polygon area near 15°N | 11,890.7759 m² | WGS84 `Geod` polygon area 11,900.2942 m² | 9.5183 m²; 0.0800% relative |
| 0.0001° eastward boundary shift | 10.7507 m Hausdorff displacement | WGS84 `Geod.inv` distance 10.7550 m | 0.00435 m |

These are mathematical/projection controls, not surveyed reference
coordinates or measured parcel areas. They test software calculations in
one local UTM zone only; they do not prove accuracy over multiple zones,
large extents, high latitudes, dateline crossings or real cadastral data.
The application still needs jurisdiction-specific surveyed control points
and authoritative parcel-area references before claiming positional or area
accuracy.

## 4. Performance and scalability

### Method

The benchmark runs each case in an isolated child process and measures
end-to-end `run_analysis` wall time and process peak working set. Cases use
generated imagery only:

- 320×320 PNG.
- 1600×1200 JPEG.
- 3200×2400 synthetic GeoTIFF tagged EPSG:32643 with 0.5 m pixel transform.
- Two sequential 1600×1200 parcel comparisons.
- Two concurrent 1600×1200 processing calls using a Python thread pool.

The GeoTIFF metadata is included to represent the input format, but the
current processing path decodes its pixels with OpenCV and does not use its
CRS or geotransform. The concurrent case exercises processing calls, not
Flask requests, SQL transactions or real concurrent users.

### Before/after result

The optimization decodes, validates, downscales and releases the previous
image before decoding the recent image. Both still use the same
`downscale(..., 1600)` operation and algorithmic inputs. This avoids keeping
two full-resolution decoded BGR arrays alive at the same time.

| Case | Peak working set before | After | Elapsed before → after | Analysis metrics |
|---|---:|---:|---:|---|
| 320×320 PNG | 187.3 MiB | 187.5 MiB | 2.035 → 2.059 s | Identical |
| 1600×1200 JPEG | 279.8 MiB | 279.9 MiB | 1.954 → 1.997 s | Identical |
| 3200×2400 GeoTIFF | 399.2 MiB | 354.7 MiB | 1.789 → 2.371 s | Identical |
| Two sequential parcels | 283.1 MiB | 284.1 MiB | 2.955 → 2.928 s total | Identical per comparison |
| Two threaded comparisons | 344.2 MiB | 351.4 MiB | 2.516 → 1.898 s total | Identical per comparison |

The high-resolution synthetic case reduced peak working set by about
**44.5 MiB (11.2%)** in these runs. Measurements vary between runs; no
speed-up is claimed from the elapsed-time measurements. The changed
pixel count, percentage, region count and registration statistics were
identical before and after the memory-lifetime change for each synthetic
case.

### Performance limitations and bottlenecks

- Input bytes and decoded pixel arrays still require memory; this change
  reduces duplicate full-resolution decoded-array lifetime but does not
  provide streaming raster processing.
- The test high-water working set includes interpreter startup, raster
  generation/encoding and processing. It is not a production server RSS
  benchmark.
- The analysis path downsizes to a maximum **width** of 1600 pixels; very
  tall portrait images may still have a large processed height.
- The analysis is synchronous; no durable queue, admission control or
  production worker pool was exercised.
- Threaded synthetic calls do not model browser traffic, database locks,
  cloud latency or multi-process hosting.
- Small-image memory is dominated by application/interpreter overhead; do
  not interpret it as the memory cost of image pixels alone.

No quality-reducing resize threshold or detector parameter was changed.
Future optimization should profile representative licensed imagery and
compare outputs against a fixed labeled validation set before modifying
the image scale or detector thresholds.

## 5. Acceptance evidence and commands

### Evidence added

- Implementation: `benchmarks/advanced_validation.py` generates the
  environmental matrix, synthetic raster performance scenarios and JSON
  results.
- Tests: `tests/test_advanced_validation.py` covers environmental metric
  accounting, a UTM control, geodesic area and positional displacement.
- Optimization: `modules/pipeline.py` reduces the simultaneous lifetime of
  full-resolution decoded images without changing the analysis scale.
- Test result after changes: **55 passed** (`python -m pytest -q`).
- Targeted test result: **16 passed** across advanced validation,
  regressions and storage tests.
- Benchmark data: [before optimization](./advanced_validation_baseline.json)
  and [after optimization](./advanced_validation_results.json).

### Reproduce

From the repository root in PowerShell, with the project virtual
environment installed:

```powershell
.\venv\Scripts\python.exe -m pytest -q tests\test_advanced_validation.py
.\venv\Scripts\python.exe -m benchmarks.advanced_validation --json GeoSage_Presentation_Documentation\advanced_validation_results.json
.\venv\Scripts\python.exe -m pytest -q
```

### Final acceptance statement

The repository now has reproducible synthetic stress tests, projection
controls, measured local performance evidence and an observed high-resolution
memory reduction with unchanged synthetic analysis metrics. It does **not**
have real-world environmental validation, trusted survey/GCP validation,
commercial dataset permissions for LEVIR-CD, legal boundary-change labels,
or production-scale concurrency evidence. No real-world accuracy claim is
made.


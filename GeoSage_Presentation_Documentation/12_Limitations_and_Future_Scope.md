# Limitations, Future Scope and Executive Summary

## 1. Current limitations

### Image analysis

- The pipeline compares pixels after feature-based alignment. It is not
  radiometrically calibrated, orthorectified or validated against a
  ground-truth change dataset.
- Shadows, seasonality, vegetation, illumination, viewpoint and image
  quality can produce false candidate differences.
- The reported percent is based on valid overlapping pixels, not cadastral
  area.
- A failed alignment does not support a reliable difference percentage.

### AI and land-use

- No trained Random Forest, deep-learning model or Landsat training
  inference path was found in the current source.
- Land-use proportions are derived from HSV and edge/brightness
  heuristics. There is no documented field accuracy or calibration.
- The in-app assistant is deterministic keyword/rule logic, not a general
  language model.

### GIS and boundaries

- Image-derived contours are pixel-space candidates, not georeferenced
  cadastral boundaries.
- Polygon metrics depend on accurate input coordinates, coordinate reference
  system and survey provenance.
- Geometry similarity cannot establish title, ownership or legal boundary
  status.
- The current workflow supports limited input formats and geographic
  assumptions; it is not a comprehensive GIS editor.
- A backend drawing endpoint exists, but an interactive drawing tool was
  not found in the user-facing interface.

### Data and operations

- The repository does not include a populated satellite imagery dataset or
  automated imagery acquisition service.
- S3-compatible storage has mock-based test evidence; live AWS/R2 operation
  was not verified.
- Local filesystem storage can be ephemeral on some hosting platforms.
- OSM tiles require network connectivity; the application does not bundle
  an offline basemap.
- Deployment configuration files exist, but no successful production
  deployment is claimed.

### Verification

- The previously recorded full test result is 52 passing tests, not an
  algorithm accuracy study.
- The map fallback was manually browser-tested; no full automated browser
  suite for that JavaScript behavior is claimed.
- One existing ownership assertion in `tests/test_parcels.py` is ineffective
  because it contains `or True`; do not cite that assertion as proof.

## 2. Recommended future scope

### Priority 1: Evaluate the current method

1. Obtain permission-cleared, representative images and boundary
   references.
2. Record capture date, source, sensor, CRS, resolution and acquisition
   conditions.
3. Label changes and non-changes using a documented annotation protocol.
4. Separate training/validation/test data by parcel and location.
5. Report precision, recall, F1, region IoU, false-positive patterns and
   uncertainty; include performance across seasons and acquisition sources.

### Priority 2: Improve geospatial rigor

- Add explicit CRS metadata and georeferenced raster support.
- Support controlled orthorectification or accept only imagery with known
  alignment and document that restriction.
- Preserve polygon holes and multipart geometries end-to-end.
- Add unit-aware measurements, CRS validation and geometry provenance.
- Provide a real, accessible boundary-editing interface only after
  implementing validation and audit behavior.

### Priority 3: Consider learned models responsibly

- Evaluate whether a learned model improves upon the existing transparent
  baseline.
- Build only from rights-cleared, representative labels.
- Add class imbalance controls, leakage-resistant geographic splits,
  explainability, model versioning and drift monitoring.
- Publish limitations, intended use and uncertainty with every model.

### Priority 4: Production readiness

- Run cloud-storage integration tests against a controlled test bucket.
- Configure durable database and object storage, backups and restoration
  exercises.
- Add structured logging, monitoring, quotas, resource limits and
  observability for processing failures.
- Perform security review, secret rotation, dependency maintenance and
  deployment hardening.
- Add automated browser tests for critical UI paths, including map fallback
  and recovery.

### Priority 5: Responsible use

- Define image provenance, consent, retention and deletion policies.
- Keep review decisions attributable and auditable.
- Make failure, uncertainty and coordinate units visible in reports.
- Require human review before decisions affecting landholders.

## 3. Executive summary for presentation or report

GeoSage – Bhoomi Vision is a Flask application that connects parcel
management, uploaded-image comparison, polygon workflows, human review and
PDF reporting. Its image pipeline uses classical computer vision: ORB
feature descriptors, Hamming matching and RANSAC alignment, followed by
overlap-aware pixel differencing, thresholding and region extraction.
Geographic polygon metrics use a shared local UTM projection, while
image-derived geometries remain in pixel space.

The current implementation is a screening prototype. It does not contain a
trained Random Forest or deep-learning model, a satellite-image acquisition
service, field-calibrated accuracy evidence, live-verified cloud storage or
survey-grade boundary determination. Land-use proportions and the assistant
are heuristic/rule-based. The prior full test run recorded 52 passed tests;
cloud workflows used mocks, and map fallback/recovery were manually
observed in a browser.

The project is most responsibly presented as a workflow that helps organize
visual review—not as an authority that determines ownership or legal
encroachment. The next steps are a rights-cleared validation dataset,
geospatial accuracy evaluation, explicit CRS/raster support and production
hardening.

## 4. Final claims checklist

### Supported statements

- The Flask application has parcel, image analysis, boundary, review and
  report workflows.
- The image comparison uses ORB/RANSAC alignment and classical
  differencing.
- Latest review selection has a deterministic timestamp/ID ordering.
- Local storage is the default; S3-compatible storage is available through
  configuration, with mock-based testing.
- The prior test run recorded 52 passing tests.

### Do not claim without new evidence

- “AI model achieves [accuracy]” or “Random Forest is used.”
- “Detects illegal encroachment” or “confirms ownership.”
- “Survey-grade” or “legally verified” boundary.
- “Works offline” as a full map service.
- “Cloud integration proven in production.”
- “Satellite data is automatically downloaded.”


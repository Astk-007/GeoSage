# Feature Inventory and Verified Status

## Status definitions

- **Implemented:** a code path exists and is wired to the application.
- **Test evidence:** a checked-in test exercises at least a relevant part.
- **Working evidence:** successful test or explicitly recorded manual check.
- **Partial / limitation:** present but not an end-to-end or validated product
  capability.
- **Not implemented:** no corresponding runtime feature found in the inspected
  project.

The repository is actively modified in the worktree; descriptions reflect
the inspected current source. Last known full test result from the preceding
validation was **52 passed** (`python -m pytest -q`). It is a software test
result, not a measure of geographic accuracy.

## Functionality matrix

| Feature | Implemented | Tested / observed | Working evidence | Important limitation |
|---|---|---|---|---|
| Registration, login, logout | Yes | Auth tests | Tests cover registration, hashed password checks, invalid login, logout and protected routes | Public accounts are analysts; use strong production secrets |
| Role and ownership checks | Yes | Auth, parcel and regression tests | Route helpers scope parcels; admin sees all; analyst checks enforce owner | Security still depends on deployment/configuration and review |
| Parcel CRUD/search | Yes | `test_parcels.py` | Create, edit, delete, coordinate validation and search tests | Parcel area/ownership certification is not provided |
| Image uploads | Yes | `test_uploads.py` and storage workflows | Pillow content sniff, allowlist, dimension and 32 MB checks | TIFF accepted as image; GeoTIFF geospatial metadata is not used in analysis |
| Saved image selection | Yes | Regression tests | Parcel image API and form selection/previews | Need previous and recent images; availability depends on storage |
| Image registration | Yes | Indirect pipeline tests | ORB descriptors, Hamming matching, Lowe ratio, RANSAC homography, diagnostics | Fails intentionally on unsupported/unreliable pairs |
| Visual change mask/regions | Yes | Regression suite / analysis workflow | Difference, Otsu threshold, morphology and connected components | Visual pixel differences can be season, light, shadow or registration noise |
| Land-use observation | Yes | Analysis workflow code | HSV ranges, neutral/edge heuristic; six stored proportions | Not a trained classifier; not calibrated or ground validated |
| GeoJSON/KML upload | Yes | Geometry parsing exercised; workflow available | UTF-8 polygon parsing, validity and coordinate checks | One polygon per uploaded file; WGS84 geographic inputs |
| Candidate boundary detection | Yes | Limited direct coverage | Canny, morphology, contours, Douglas-Peucker; saved in image pixels | Candidate edges are not legal; visual output not a legal boundary; detection can be noisy |
| Boundary polygon comparison | Yes | Unit/regression metrics | Shapely intersection, union, IoU, overlap, difference, Hausdorff displacement | Only same coordinate space; geometric disagreement is not ownership evidence |
| Dashboard / chart API | Yes | HTTP regression tests | Database-backed counts/trends and review-pending count | Chart behavior depends on local vendor JS and successful API response |
| Dashboard map | Yes | API test and manual browser test | Points and saved geographic polygons; fallback appears on tile failure and clears after tile recovery | OSM tiles need network; no map tile service/offline basemap |
| History / review queue | Yes | Tie-break regression | Shared selector orders review timestamp desc, ID desc | Review is human finding-status only |
| PDF reports | Yes | Download and workflow tests | ReportLab renders source images/artifacts, metrics, review and limitations | Generated on demand; missing files become a notice; no survey-grade map |
| Offline assistant | Yes | Assistant API regression | Deterministic keyword matching over stored analysis fields | It is not an LLM; narrow question patterns, no general GIS reasoning |
| Local storage | Yes | Round-trip and end-to-end tests | Save/read/delete/exists and media/report analysis workflow | Local disk is not durable under ephemeral hosting |
| S3/R2 storage | Integrated | Mocked S3 tests | Mocked upload/read/delete/exists/presigned URL and full analysis/media/PDF path | No live AWS/R2 credentials or service were tested |
| SessionManager module | Present and repaired | Direct import/login/logout test | `modules/session.py` uses Flask-Login and typed annotations | Active auth routes use `routes/auth.py`, not SessionManager |
| Manual boundary drawing | Backend route exists | No interactive UI test found | POST endpoint accepts polygon coordinates | No user-facing drawing control found; avoid claiming an available UI tool |
| UCI Landsat / Random Forest ML | No runtime implementation found | No training/evaluation tests or dataset found | Requirements list scikit-learn; Literature Survey names a paper | Do not say it trains a Random Forest or achieved accuracy |

## Major feature inventory

### A. Authentication and users

- **Purpose:** account identity and per-user access control.
- **Flow:** `/register`, `/login`, `/logout`; password hashes use Werkzeug;
  Flask-Login stores authenticated identity in Flask session and loads user
  by ID. CSRF protection comes from Flask-WTF.
- **Validation:** email syntax, duplicate address, minimum 8-character
  password, at least one letter and digit, active-account check.
- **Authorization:** user ownership helper scopes parcel/analysis operations;
  only admins manage accounts and record verification decisions.
- **Files:** `routes/auth.py`, `routes/helpers.py`, `routes/admin.py`,
  `database/models.py`, `app.py`, templates under `templates/auth/`.
- **Demo:** register analyst, sign in/out, show an analyst-only parcel and
  admin user management. Do not show demo credentials on a public service.

### B. Parcel management

- **Purpose:** group images, comparisons, boundaries and history.
- **Inputs:** parcel name required; location text and both decimal-degree
  coordinates are optional.
- **Behavior:** missing coordinates remain missing; coordinates are range
  checked and are displayed on the dashboard map only when both exist.
- **Files:** `routes/parcels.py`, `database/models.py`,
  `templates/parcels/`, `/api/map/parcels`.
- **Test evidence:** parcel create/edit/delete/search, optional coordinates,
  invalid coordinate pairs and ownership visibility in `tests/test_parcels.py`.
- **Limitation:** a parcel's polygon area is not calculated merely from its
  point coordinates.

### C. Image upload and comparison

- **Inputs:** JPG/JPEG/PNG/TIF/TIFF, 32 MB maximum, pixel dimensions 64 to
  12,000. Previous and recent captures are selected/uploaded per parcel.
- **Pipeline:** decode, validate, downscale, grayscale, CLAHE-based contrast
  normalization, quality measurement, ORB alignment, RANSAC homography,
  valid overlap masking, absolute difference, Otsu/floor threshold,
  morphology, connected components, artifact creation.
- **Files:** `routes/analysis.py`, `routes/uploads.py`,
  `modules/preprocessing.py`, `modules/registration.py`,
  `modules/change_detection.py`, `modules/pipeline.py`, `modules/visuals.py`.
- **Outputs:** percent of valid overlap flagged, changed and valid pixel
  counts, regions, bounding boxes, centroids, mean difference intensity,
  quality/alignment statistics and images.
- **Limitation:** no satellite imagery download, orthorectification,
  radiometric calibration or ground truth validation.

### D. Boundary management and GIS

- **Input:** GeoJSON/JSON/KML, maximum 8 MB, UTF-8 and WGS84-oriented
  geographic input; valid polygon geometry is required.
- **Comparison:** recorded polygon vs candidate polygon; spaces must match.
  Geographic comparisons use pyproj to transform both polygons to a shared
  local UTM zone; pixel comparisons remain pixel-based.
- **Candidate detection:** Canny edges, morphological closing, external
  contours, Douglas-Peucker approximation. The record is explicitly tagged
  as image space.
- **Files:** `routes/boundaries.py`, `modules/boundaries.py`,
  `modules/boundary_detection.py`, `templates/boundaries/`.
- **Partial status:** backend includes a draw POST route, but the inspected
  boundary UI does not expose a drawing tool. Do not demo it as a click-ready
  feature.

### E. Dashboard and interface

- **Metrics:** parcel count, analysis count, flagged region count and current
  pending-review count.
- **Charts:** trend line and review-priority distribution via local Chart.js.
- **Map:** Leaflet with OSM tile URL; application API provides parcel points
  and saved geographic boundary polygons. Tile failures show coordinate-only
  fallback; manual browser exercise confirmed recovery after online event.
- **Theme:** local light/dark theme preference; CSS includes responsive layout.
- **Files:** `routes/main.py`, `templates/dashboard.html`,
  `static/js/dashboard.js`, `static/js/theme.js`, `static/css/style.css`,
  `static/vendor/`.

### F. Reviews, history, report, assistant

- **History:** parcel timeline and analysis comparison view.
- **Reviews:** one append-only review audit per decision; latest selection is
  timestamp descending, then ID descending. A test with tied timestamps
  verifies dashboard, history and PDF choose the same record.
- **PDF:** on-demand ReportLab PDF; includes source images and analysis
  visualizations when accessible, measurements, regions, boundary summary,
  land-use observations, review status, methodology, limitations and disclaimer.
- **Assistant:** deterministic local rule engine with a small set of
  recognized question patterns; reads only the selected analysis context.
- **Files:** `routes/history.py`, `routes/reviews.py`, `routes/reports.py`,
  `routes/assistant.py`, `modules/report.py`, `modules/assistant.py`.

## Test evidence and quality cautions

The prior verified full run was `52 passed` in pytest. The suite has specific
coverage for auth, parcel CRUD, image upload validation, storage roundtrips,
mocked S3/R2 requests, geometry projections, report downloads, latest-review
tie-breaking, and assistant authorization/errors. It is not a field trial.
The map fallback was manually checked in a browser; no automated JavaScript
test is present in the suite.

One existing ownership assertion in `tests/test_parcels.py` uses `or True`
after a condition, so that assertion does not prove the map API's ownership
filter. Do not cite that particular assertion as security evidence; other
route ownership checks and tests remain relevant.

## Reported remaining issues cross-check

| Reported concern | Source check / current status |
|---|---|
| `Dict` missing in `modules/session.py` | Fixed: imports `Dict`; module imports directly; direct SessionManager functionality test passes |
| S3/R2 not wired into application | Fixed in current code: app factory installs backend; uploads, analysis, media, boundaries and reports use storage abstraction; full mocked cloud workflow passes |
| Equal-timestamp review selection inconsistent | Fixed in current code: shared helper orders by `reviewed_at DESC, id DESC`; history/PDF use it; regression test asserts selected PDF record and UI status |
| Shapely `shapely.ops.transform` deprecation | Fixed: polygon rings transformed through pyproj coordinate arrays; full previous test run no longer showed that warning |
| OSM offline fallback | Manually browser-verified: tile failure displayed fallback, dashboard stayed present, recovery cleared fallback after an `online` event |

Cloud verification was mocked; live cloud behavior remains unverified. These
status statements refer to the current source checkout and described tests,
not any external deployment.

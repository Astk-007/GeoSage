# System Architecture and Data Flow

## 1. Architectural style

The project is a single Flask application using an application factory and
registered blueprints. Browser pages are Jinja templates. JSON endpoints
serve dashboard charts, map features, parcel-image selections, and analysis
region data. Business logic lives in `modules/`; SQLAlchemy models and
relationships live in `database/`. Files use local storage by default or an
S3-compatible backend when configured.

## 2. Component diagram

```mermaid
flowchart LR
  subgraph Client
    Browser[HTML / CSS / JavaScript]
    Leaflet[Leaflet map]
    Charts[Chart.js]
  end
  subgraph FlaskApp[Flask application]
    Factory[create_app]
    Auth[Flask-Login / CSRF]
    Routes[Blueprint routes]
    Pipeline[Image pipeline]
    GIS[Boundary geometry]
    Report[ReportLab PDF]
    Assistant[Rule-based assistant]
  end
  DB[(SQLAlchemy database)]
  Files[(Local files or S3/R2)]
  OSM[OpenStreetMap tile service]
  Browser --> Routes
  Routes --> Auth
  Routes <--> DB
  Routes <--> Files
  Routes --> Pipeline
  Routes --> GIS
  Routes --> Report
  Routes --> Assistant
  Pipeline <--> Files
  Pipeline --> DB
  GIS --> DB
  Report <--> Files
  Browser --> Leaflet
  Browser --> Charts
  Leaflet --> OSM
```

The app's own source and most features are local. OSM tiles are a remote
optional basemap. Storage can be local or cloud. There is no external LLM API.

## 3. Request/response data flow

```mermaid
sequenceDiagram
  actor U as User
  participant B as Browser
  participant F as Flask route
  participant A as Auth/ownership helper
  participant D as SQLAlchemy DB
  participant S as Storage backend
  participant M as Processing module
  U->>B: Submit parcel/image/analysis form
  B->>F: HTTP request + session cookie + CSRF token
  F->>A: Require login and check record ownership/role
  A-->>F: Authorized user context
  F->>S: Save or read authorized object bytes
  F->>M: Run image or geometry work
  M-->>F: Actual metrics, diagnostics and artifact bytes
  F->>S: Save generated artifacts
  F->>D: Persist analysis and related records
  F-->>B: Redirect/render page or JSON
```

## 4. Image comparison workflow

```mermaid
flowchart TD
  Upload[Upload or choose old and recent image]
  Validate[Extension, Pillow decode, size and dimensions]
  Store[Storage backend saves bytes; DB stores key and metadata]
  Decode[OpenCV decode, validate dimensions, downscale]
  Gray[Grayscale + CLAHE; quality stats]
  Orb[ORB keypoints and binary descriptors]
  Match[Hamming KNN match + 0.75 Lowe ratio]
  H[RANSAC homography + sanity gates]
  Warp[Warp recent image and create overlap mask]
  Diff[CLAHE + absolute difference + Gaussian blur]
  Threshold[Otsu threshold with minimum threshold 25]
  Morph[5x5 elliptical opening/closing]
  Regions[Connected components; >=40 px; largest <=50]
  Save[Store actual artifacts and analysis records]
  Fail[Persist honest failure; no percentage]
  Upload --> Validate --> Store --> Decode --> Gray --> Orb --> Match --> H
  H -->|accepted| Warp --> Diff --> Threshold --> Morph --> Regions --> Save
  H -->|rejected| Fail
```

The pipeline in `modules/registration.py` rejects low-feature, low-match,
weak-inlier, unreasonable-transform and high-reprojection-error cases. The
valid-overlap mask prevents pixels with no paired coverage from entering the
percentage denominator.

## 5. Boundary comparison workflow

```mermaid
flowchart TD
  Input[GeoJSON/KML upload or image-derived candidate]
  Parse[Parse geometry; validate polygon and coordinates]
  Space{Coordinate space}
  Geo[Geographic: WGS84 lon/lat]
  Img[Image: pixel x/y]
  Pair{Same space?}
  Project[Project both geographic rings to shared local UTM]
  Metrics[Shapely intersection, union, differences, IoU, overlap, Hausdorff]
  Screen[Outside/missing shares and screening priority]
  Save[Save comparison JSON; show in UI/PDF]
  Input --> Parse --> Space
  Space --> Geo --> Pair
  Space --> Img --> Pair
  Pair -->|No| Reject[Show incompatible-space message]
  Pair -->|Yes, geographic| Project --> Metrics
  Pair -->|Yes, image| Metrics
  Metrics --> Screen --> Save
```

Candidate extraction is classic edge/contour processing in image coordinates,
not a cadastral boundary detector. The `screen_encroachment` label is a
screening description only.

## 6. AI/ML architecture as implemented

```mermaid
flowchart LR
  Images[Two uploaded raster images]
  CV[OpenCV: ORB / RANSAC / threshold / morphology]
  Rules[Deterministic priority formulas]
  HSV[HSV and edge heuristic for land-use proportions]
  DB[(Stored facts)]
  Assistant[Keyword rules over one analysis record]
  Images --> CV --> DB
  CV --> Rules --> DB
  Images --> HSV --> DB
  DB --> Assistant
```

The codebase does not contain a model training/inference pipeline for Random
Forest, Landsat, CNN, or another learned classifier. `scikit-learn` is in the
requirements list, but a dependency declaration is not evidence that the
runtime uses it.

## 7. Database relationship diagram

```mermaid
erDiagram
  USER ||--o{ LAND_PARCEL : owns
  LAND_PARCEL ||--o{ LAND_IMAGE : contains
  LAND_PARCEL ||--o{ ANALYSIS_RESULT : analyzed
  LAND_PARCEL ||--o{ BOUNDARY_RECORD : has
  LAND_IMAGE ||--o{ ANALYSIS_RESULT : previous_capture
  LAND_IMAGE ||--o{ ANALYSIS_RESULT : recent_capture
  ANALYSIS_RESULT ||--o{ DETECTED_REGION : flags
  ANALYSIS_RESULT ||--o{ REVIEW_RECORD : reviewed
  USER ||--o{ REVIEW_RECORD : reviewer
  ANALYSIS_RESULT ||--o{ LAND_USE_OBSERVATION : records
```

The current model declarations include eight application tables (the original
seven plus `land_use_observations`). Old deployments are handled through
additive migrations. Never delete or recreate a live database to update it.

## 8. Authentication and permissions

`routes/auth.py` verifies password hash, active status, and logs in using
Flask-Login. `app.py` provides a `user_loader`. `login_required` protects
private routes. `routes/helpers.py` performs ownership-aware parcel and
analysis lookups, and admins bypass ownership scope. Flask-WTF CSRF is enabled
outside test config. JWT authentication is not implemented.

## 9. Storage and reporting

`modules/storage.py` exposes `save_bytes`, `read_bytes`, `exists`, `delete`,
and `get_url`. The factory stores the configured backend in
`app.extensions["geosage_storage"]`. Local mode roots keys under the project
directory; S3/R2 uses boto3 and environment-provided credentials. Reports
retrieve stored source/artifact bytes and build a PDF in memory with ReportLab.
Cloud tests are mocked; a live bucket was not used.

## 10. Deployment architecture

Development starts `app.py` at `127.0.0.1:5000`. `wsgi.py`, `gunicorn.conf.py`,
`render.yaml`, and `Dockerfile` provide deployment scaffolding. `render.yaml`
selects production config and Gunicorn, but the presence of files does not
prove successful deployment. SQLite/local disk persistence and resource
limits need deliberate production configuration; use durable database and
file storage for persistent hosting.

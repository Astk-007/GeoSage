# GeoSage - BHOOMI VISION: Complete Project Overview

## Executive summary

1. **What it is:** A Flask web application for storing parcel-related imagery, comparing two images, screening boundary geometry, and reviewing the stored results.
2. **Problem addressed:** It organizes visual land monitoring and boundary comparison evidence in one workflow. It does not replace official cadastral records, a licensed survey, or legal adjudication.
3. **Ten capabilities:** user accounts/roles; parcel CRUD; validated image uploads; previous-versus-recent image registration; visual difference detection; changed-region summaries; heuristic land-use proportions; GeoJSON/KML boundary intake; polygon metrics and review queue; downloadable PDF analysis reports.
4. **Actual AI component:** The implemented system is predominantly classical computer vision and deterministic rules. The "AI Assistant" is an offline keyword/rule-based response function over a selected analysis record. There is no trained deep-learning or Random Forest model in the runtime path.
5. **Key technical algorithm:** ORB feature matching plus RANSAC homography for image alignment, followed by Otsu-thresholded image differencing and morphological cleanup.
6. **Current verified status:** At the prior code-validation run, `pytest -q` returned 52 passed. Cloud object flows were tested with mocks, not a live S3/R2 account. The OpenStreetMap tile fallback and recovery were manually browser-tested.
7. **Top limitations:** pixel changes are not ground truth; classification is HSV heuristic; no trained model or measured field accuracy; no imagery acquisition service; limited/manual boundary UI and formats; live cloud deployment not verified.
8. **Demonstrate first:** Sign in, show dashboard and role-scoped parcels, run a comparison with two valid images, explain registration and pixel results, then show a boundary comparison and generated report.
9. **Never claim without evidence:** legal boundary/ownership detection, model accuracy, calibrated confidence, automated satellite ingestion, trained Random Forest, or live cloud reliability.
10. **Demo readiness:** Suitable for a controlled faculty demonstration using prepared images and local development configuration. Explain the limitations and retain a backup pair of working sample inputs.

## 1. What exactly is GeoSage?

GeoSage - BHOOMI VISION is an academic land-monitoring prototype built as a
server-rendered Flask application. A signed-in user creates a parcel record,
stores captures, compares a previous and recent capture, optionally supplies
boundary geometry, inspects results and may download a PDF report. The title
uses "AI" as product branding, but code inspection shows no deployed trained
model. Core image steps are deterministic computer vision; the land-use
module is a color/edge heuristic.

## 2. Problem and need

Land-monitoring evidence is often scattered among image files, GIS files,
spreadsheets, and narrative notes. GeoSage brings a small set of those tasks
into one traceable interface: associate images and geometries with a named
parcel, show differences, retain audit/review records, and produce a report.
It is a screening and documentation aid, not an official land-record system.

## 3. Intended users

- **Analyst:** register or sign in, manage only their own parcels, attach
  imagery, analyze, inspect history/reports, and ask the offline assistant
  questions about stored analysis values.
- **Administrator:** all analyst functions plus access to all parcel data,
  user activation/role controls, and the authority to record review decisions.
- **Faculty/demo operator:** run a controlled local demonstration with
  prepared input images and sample boundary data.

Public registration assigns the `analyst` role. The development app seeds
demo accounts only when the configured database is empty. Production disables
demo-user seeding.

## 4. End-to-end workflow

1. Flask application factory loads configuration, creates needed folders,
   configures storage and extensions, creates/migrates relational tables, and
   optionally seeds development demo accounts.
2. User registers/logs in. Flask-Login reloads the user from the database;
   CSRF protection applies to forms.
3. Analyst creates a parcel and may supply latitude/longitude. Unknown
   coordinates remain unknown and are not invented.
4. User uploads supported previous/recent/additional images. The server checks
   extension, image content, file size, and dimensions, records metadata, and
   stores bytes using the selected storage backend.
5. Analysis selects or uploads a previous and recent image. OpenCV decodes,
   downscales, normalizes contrast, measures quality, aligns with ORB plus
   RANSAC, and compares only valid overlap pixels.
6. The pipeline creates image artifacts, connected changed-region records,
   heuristic land-use observations, processing metadata, and a pending review
   record when the analysis succeeds.
7. Optional boundaries are validated and compared separately. Geographic
   geometries are projected into a local UTM CRS for metric comparisons;
   image-space polygons remain pixel-based.
8. Dashboard, analysis detail, history, review queue, and reports read stored
   database values. The PDF report is generated on demand.
9. An administrator may append a human review decision. It does not confer
   legal status on the parcel.

## 5. What makes it different from a traditional land monitoring system?

The codebase emphasizes an explainable, low-cost local workflow instead of a
large remote sensing platform: Flask screens, traceable stored inputs,
OpenCV feature registration and change masks, Shapely polygon metrics, a
human-review audit trail, and on-demand PDF reporting. This is a scope
difference, not evidence that GeoSage is more accurate or more capable than
government, commercial, or scientific platforms.

## 6. Architecture at a glance

The full diagrams are in [03_System_Architecture.md](03_System_Architecture.md).

```mermaid
flowchart LR
  Browser[Browser: templates, JS, Leaflet, Chart.js]
  Flask[Flask routes / JSON endpoints]
  Auth[Flask-Login + CSRF]
  DB[(SQLAlchemy database)]
  Storage[LocalStorage or S3-compatible Storage]
  CV[OpenCV / NumPy pipeline]
  GIS[Shapely / pyproj geometry]
  PDF[ReportLab on-demand PDF]
  Browser --> Flask
  Flask --> Auth
  Flask <--> DB
  Flask <--> Storage
  Flask --> CV
  Flask --> GIS
  Flask --> PDF
  CV --> DB
  GIS --> DB
  PDF --> Storage
```

## 7. Repository map

| Area | Responsibility |
|---|---|
| `app.py`, `wsgi.py` | Flask factory, extension setup, blueprints, CLI and WSGI entry |
| `config.py`, `.env.example` | Environment-based app/database/storage settings |
| `routes/` | Authentication, parcels, analysis, boundaries, dashboard, history, reports, reviews, assistant, admin, settings |
| `modules/` | OpenCV processing, geometry, explanations, priorities, storage and PDF construction |
| `database/` | SQLAlchemy models, database extension and additive migrations |
| `templates/`, `static/` | Jinja HTML, CSS, JS, bundled Leaflet/Chart.js/Bootstrap assets |
| `tests/` | Pytest auth, parcel, upload, regression, storage, and model checks |
| `uploads/`, `outputs/` | Default local media and artifacts |
| `render.yaml`, `Dockerfile`, `gunicorn.conf.py` | Deployment scaffolding; not proof of a production deployment |
| `Dataset/` | README describing desired inputs; not a populated satellite-image dataset in this checkout |

## 8. Database model in plain language

The ORM defines users, parcels, images, analysis results, detected regions,
boundary records, review records, and land-use observations. A user owns many
parcels. A parcel relates to images, analyses and boundary records. An analysis
references an old and recent image and has region, review, and land-use child
records. The local default is SQLite; `DATABASE_URL` can select another
SQLAlchemy-supported database.

## 9. Evidence and scope

- Dependencies are declared in `requirements.txt`; code usage is described
  separately from mere dependency presence in
  [04_Technology_Stack.md](04_Technology_Stack.md).
- Test evidence is the checked-in pytest suite and the observed 52-pass run
  referenced in [02_Feature_Inventory_and_Status.md](02_Feature_Inventory_and_Status.md).
- `Dataset/README.md` contains desired-data notes, but the inspected
  `Dataset/` contains only that README. Do not present its sample-file names
  as proof that sample imagery is actually included.
- Other reports and the literature survey may include planned or aspirational
  descriptions; source code and actual test evidence take precedence.

## 10. Presentation rule

Call the output a **visual-change screening result**, a **candidate image
feature**, or a **boundary-geometry comparison**. Never call it proof of
ownership, a survey-grade boundary, legal encroachment, or a validated
prediction. Give the examiner the input, method, measured output and limitation
for every demo step.

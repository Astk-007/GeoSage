# Project Workflow

## 1. User workflow

### A. Start and sign in

1. Launch the Flask application using the commands in the
   **Suggested application commands** section below.
2. Open `http://127.0.0.1:5000/`.
3. Register an account or sign in. Keep administrator access private.
4. Confirm the dashboard loads and note its parcel, analysis and review
   summaries.

### B. Create a parcel

1. Open the parcel section and create a parcel with a clear name.
2. Add location text and latitude/longitude only when known. Coordinates
   must be valid decimal degrees.
3. Save the parcel. The parcel is the container for its images, analyses,
   boundaries and review history.

### C. Add image captures

1. Upload a previous and a recent image, or use images already associated
   with the parcel.
2. Supported extensions are JPG/JPEG, PNG, TIF and TIFF. The current upload
   path enforces a 32 MB limit and image dimension bounds.
3. Use images of the same parcel with substantial shared visual coverage.
   Record capture dates and source details accurately.
4. Keep local storage as configured unless an administrator has set up an
   S3-compatible bucket and environment credentials.

### D. Run and inspect an analysis

1. Select the old and recent captures and submit the comparison.
2. Wait for alignment and difference processing to finish.
3. Open the analysis detail page. Inspect registration diagnostics,
   overlap, candidate percentage, regions and comparison images.
4. If registration is rejected, do not interpret a change percentage; use
   better-aligned source images and retry.
5. Treat reported differences as candidates for human review, not
   conclusive land-use or legal findings.

### E. Add or compare boundaries (where available)

1. Upload a valid GeoJSON or KML polygon in the supported geographic
   coordinate space.
2. Compare only geometries with compatible coordinate spaces.
3. Inspect the geometry metrics and confirm the source CRS and survey
   provenance independently.
4. Image-derived boundaries are pixel-space candidates. Do not represent
   them as legally surveyed property edges.

### F. Review, history and report

1. Open review/history for the parcel or analysis.
2. An authorized reviewer records a decision. Review history is retained;
   the latest record is selected by timestamp descending and record ID
   descending.
3. Generate the PDF report and check the source images, processing status,
   metrics, review state and limitation statement.
4. Download the report for the case file. A generated PDF does not certify
   the parcel or replace a surveyor or authority.

## 2. Application processing workflow

```text
Browser request
  -> Flask route checks login, role, ownership and request validity
  -> Storage abstraction saves/reads source image bytes
  -> Image pipeline validates, preprocesses and registers the pair
  -> Difference mask and candidate regions are calculated
  -> Analysis, regions and artifact keys are saved in SQLAlchemy models
  -> Dashboard/history/review/report read the same persisted records
```

For a boundary workflow, parsing and validity checks precede geometry
comparison. Geographic polygons are projected to a shared local UTM system
for measurements; image-space polygons remain pixel-based.

## 3. Data lifecycle

- Relational metadata (users, parcels, images, analysis, regions, boundaries
  and reviews) is stored in the configured SQLAlchemy database.
- Image and generated artifact bytes are stored through a common storage
  interface. Local filesystem storage is the default.
- Database fields refer to storage keys/paths; report generation retrieves
  bytes through the storage interface.
- Deleting records/files follows application route behavior; operators
  should still define backups, retention and access controls for deployments.

## 4. Review and decision lifecycle

The system performs image/GIS screening, while a human reviewer records
review status. A review decision is an audit record, not an automatic
boundary correction. When review timestamps tie, the greater database
record ID is the deterministic latest record. The dashboard, history view
and PDF use the same selection logic.

## 5. Network and failure behavior

- The application’s processing is local to the Flask service, but OSM map
  tiles require internet. If tile requests fail, the dashboard displays a
  coordinate-oriented fallback without blocking other dashboard content;
  tile retry/recovery is handled in the browser.
- Cloud storage errors are surfaced through the storage/application flow;
  the application does not promise that failed cloud operations silently
  succeed or fall back to a fake object.
- A missing or unreadable image prevents that processing/report component
  from being represented as a successful analysis.
- If an upload cannot be registered reliably, the application records the
  failure instead of inventing change metrics.

## 6. Demo workflow checklist

Before presenting:

- Start with a clean local database or a prepared test account.
- Prepare two valid, similar-view images and verify they load.
- Keep an example GeoJSON/KML file available if demonstrating boundaries.
- Confirm generated report downloads and opens.
- Have an internet-connected map available for the normal case, and be
  ready to demonstrate the offline fallback if appropriate.
- Do not show credentials, private parcel data or unverified production
  claims.

## 7. Suggested application commands

From the repository root, create and activate a virtual environment,
install dependencies, configure `.env` from `.env.example`, and then start:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python app.py
```

Run the complete test suite with:

```powershell
python -m pytest -q
```

PowerShell execution policy may prevent activation scripts on some
machines; in that case, use the project's installed Python executable
directly (for example `.venv\Scripts\python.exe -m pip install -r
requirements.txt` and `.venv\Scripts\python.exe app.py`).


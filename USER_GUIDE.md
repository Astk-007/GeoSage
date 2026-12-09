# GeoSage — BHOOMI VISION User Guide

This guide covers installing, running, and using the existing GeoSage web
application on Windows, from first login through parcel monitoring, boundary
screening, review, and PDF reports.

> **Important:** GeoSage results are preliminary screening aids. Visual
> differences, land-use estimates, candidate lines, and polygon comparisons do
> not establish legal ownership, an encroachment, or a cadastral boundary.
> Confirm decisions with authorized land surveyors or officials.

## 1. What GeoSage does

GeoSage stores parcels and their image histories, compares a previous and a
recent image, and presents measured visual differences and processing
diagnostics. It can also validate and compare boundary polygons, display
historical results, keep a human review audit trail, and create downloadable
PDF reports.

Image analysis uses local computer-vision libraries; there is no cloud AI
service. The dashboard basemap uses OpenStreetMap tiles when internet access
is available. If tile requests fail, stored coordinates and geometry remain
visible with a fallback notice.

## 2. Requirements

- Windows 10/11 and PowerShell.
- Python 3.11 or newer (the project has been exercised in its Python 3.11
  virtual environment).
- Git, if you need to clone the repository.
- Enough disk space for Python dependencies, the SQLite database, uploaded
  files, and generated artifacts. Computer-vision dependencies can be large.
- Internet access for the initial dependency installation and optional map
  tiles. The application’s image analysis and local-storage mode do not depend
  on map tiles.

## 3. Install and start locally

Open PowerShell and go to the repository root:

```powershell
cd C:\Users\Anvith\OneDrive\Documents\GeoSage_Final\GeoSage-BhoomiVision
```

### First-time setup

Create a virtual environment and install dependencies:

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

If PowerShell blocks activation, use the venv interpreter directly in the
commands below instead of changing the machine-wide execution policy.

Create your local environment file if one does not already exist:

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

For ordinary local development, keep `FLASK_CONFIG=development` and
`STORAGE_BACKEND=local` in `.env`. The default database is
`database\geosage.db`; the app creates the tables and required folders on
startup. You can initialize explicitly:

```powershell
python -m flask --app app init-db
```

Start the application:

```powershell
python app.py
```

Open <http://127.0.0.1:5000> in a browser. Keep the terminal open while using
the app; press **Ctrl+C** there to stop the development server. To check that
the server responds, visit <http://127.0.0.1:5000/health>.

### First login

In the default development configuration, an empty database is seeded with
demo accounts:

- Administrator: `admin@geosage.test` / `Admin@1234`
- Analyst: `analyst@geosage.test` / `Analyst@1234`

These are demonstration credentials only. Change passwords from **Settings**
before using the local instance with real information, and do not expose the
demo accounts to a public deployment. Public registration creates analyst
accounts. Production configuration does not seed demo users.

## 4. Accounts, roles, and profile

- **Analyst:** register or sign in, manage their own parcels and data, run
  comparisons, see their history and reports, and use the assistant.
- **Administrator:** can also view all users’ records, manage user roles and
  activation, and record review decisions.
- Each user’s parcel and analysis routes are permission-scoped. A user cannot
  access another analyst’s records by guessing an ID.

Open **Settings** to update your display name or change your password. Password
changes require the current password and a new password of at least eight
characters containing a letter and a digit. The account email cannot be
changed in the current UI. Use **Log out** in the top navigation when finished.

## 5. Recommended workflow

### Step 1 — Create a parcel

1. Sign in, then choose **Land Parcels** → **New Parcel**.
2. Enter a parcel name (at least two characters). Optionally add a location
   description such as village, ward, or survey number.
3. If known, enter both latitude and longitude in decimal degrees. Coordinates
   are optional; leave both empty rather than guessing. The map uses geographic
   longitude/latitude coordinates (normally `EPSG:4326`).
4. Save the parcel. Use **Edit** from its details page to correct its name,
   location, or coordinates later.

The dashboard only maps parcels with valid stored coordinates. It does not
invent locations for parcels without them.

### Step 2 — Add parcel images

From the parcel page, choose **Add image** and provide:

- An image file in `.jpg`, `.jpeg`, `.png`, `.tif`, or `.tiff` format.
- A capture type: **Previous**, **Recent**, or **Additional**.
- Optionally, its capture date.

Image files are checked against their actual image content, dimensions, and
size. The limit is 32 MB; the minimum dimension is 64 pixels and the maximum
dimension is 12,000 pixels. Use clear, relevant imagery of the same parcel.
Consistent coverage, season, lighting, and viewing direction generally make
comparisons easier to interpret.

Images can also be uploaded directly while creating an analysis; successful
uploads are saved to the parcel’s image history. Saved images can be selected
again in later comparisons. Additional images can be selected as either side.

### Step 3 — Run an image comparison

1. Open **New Analysis** (or **Image Comparison**).
2. Select the parcel.
3. Select a saved previous image and saved recent image, or upload either or
   both files in the form. A new upload takes precedence over a saved
   selection for that side.
4. Optionally enter capture dates and attach a GeoJSON/KML boundary file.
5. Select **Run image comparison** and keep the page open while it processes.

The application attempts to align the two images before measuring differences.
If registration fails or the files are unavailable, it stores the failure and
does not fabricate a change percentage. A successful result can include the
percentage of the valid overlap that differs, pixel counts, flagged regions,
image-quality and alignment diagnostics, visual artifacts, and heuristic
land-use observations.

Open the analysis result to inspect the original images, difference visual,
mask, heatmap, overlay, registered view, processing status, and explanations.
Review the error or warning if a measurement was not produced. A high visual
change percentage is not proof of a physical change: registration, shadows,
seasonality, and illumination can affect results.

### Step 4 — Upload and compare boundaries (optional)

1. Open **Boundary Verification**.
2. Choose a parcel and upload one `.geojson`, `.json`, or `.kml` file (maximum
   8 MB). The upload is validated as a WGS84 geographic polygon.
3. Use **Manage** beside the parcel to see its records and geographic outlines.
4. To create a candidate from an image, select **Detect Candidate Boundaries**
   on the parcel’s boundary page. Detected candidates are in image-pixel
   coordinates and are image features, not legal lines.
5. Choose a recorded polygon and candidate polygon, then **Compare Polygons**.
   The coordinate spaces must match: geographic polygons can only be compared
   with geographic polygons; pixel-space polygons only with pixel-space ones.

Geographic areas are calculated after projection to a local UTM CRS. Image
space areas/distances are in pixels. Metrics such as IoU, overlap, outside or
missing shares, area difference, displacement, and screening priority describe
geometry disagreement only. The current browser UI displays saved geographic
outlines; it does not provide an interactive boundary-drawing editor.

### Step 5 — Review and inspect history

- **Historical Timeline:** choose a parcel to see analysis dates, image dates,
  measured change, priority, and latest review status.
- **Verification Queue:** see analyses available to you and their latest
  statuses. Anyone with access can inspect an analysis and its audit trail.
- **Review decision:** administrators can record a status from an analysis
  detail page. Each decision is appended to the audit trail; earlier decisions
  are not overwritten. Review transitions include pending, verified by
  reviewer, and rejected as false detection.

A review decision is a human assessment of the finding; it does not certify a
legal boundary.

### Step 6 — Download reports and ask questions

- Open **AI Reports** and select **PDF** next to an analysis, or choose **Report**
  from the analysis list.
- A report is generated on demand. It can contain source images, generated
  artifacts, processing measurements, flagged regions, boundary comparison,
  land-use observations, latest review status, methodology, and limitations.
- Open **AI Assistant**, choose an analysis, and ask a question (up to 500
  characters) about stored changes, flagged regions, boundary metrics,
  land-use observations, or review status. Answers are drawn from that
  analysis’s stored records; missing measurements remain unavailable.

## 6. Dashboard and map behavior

Dashboard totals, trends, priorities, and parcel activity come from saved
records. The GIS map plots only recorded parcel coordinates and saved
geographic boundary geometry. OpenStreetMap tile availability does not affect
parcel data or analysis.

If tiles cannot be loaded, the map shows a notice while retaining parcel
markers/shapes. The tile layer retries and can restore the basemap when
connectivity returns. A separate map-data/API error is different from a tile
failure; check that the application server is running if the map data itself
cannot be fetched.

## 7. Storage and configuration

### Local storage (default)

`STORAGE_BACKEND=local` stores files beneath the project directory (including
the `uploads` and `outputs` folders). Back up the database and these folders
together. Local storage is suitable for development and single-machine use.
Do not delete uploaded files independently of the records that refer to them.

### S3-compatible storage, including Cloudflare R2

Set the following in a protected environment or in an untracked local `.env`
file before starting the application:

```dotenv
STORAGE_BACKEND=s3
AWS_S3_BUCKET=your-bucket-name
AWS_REGION=us-east-1
AWS_ACCESS_KEY_ID=your-access-key
AWS_SECRET_ACCESS_KEY=your-secret-key
```

For Cloudflare R2, set `STORAGE_BACKEND=r2`, `AWS_REGION=auto`, and
`S3_ENDPOINT_URL=https://<account-id>.r2.cloudflarestorage.com`, together with
the bucket and R2 access credentials. `AWS_SESSION_TOKEN` is optional for
temporary AWS credentials. An optional `S3_PUBLIC_BASE_URL` can provide a
public/CDN URL; without it, storage creates one-hour presigned URLs for file
links. The application’s permission-checked media routes retrieve files
through the configured backend.

Never commit `.env`, access keys, secret keys, or session tokens. Cloud storage
operations are not silently redirected to local disk: a failure is reported
to the relevant workflow. Automated tests use mocked cloud responses; test
your own bucket permissions and endpoint before production use.

### Database and file persistence

By default, the database is `database\geosage.db`. `DATABASE_URL` can override
it. File storage is configured separately. On ephemeral hosting, local files
may be lost during restarts/deploys; choose persistent storage and a persistent
database for retained records. See [DEPLOYMENT.md](DEPLOYMENT.md) for the
deployment-specific notes.

## 8. Data management and safety

- Use only images and boundary data you are authorized to process.
- Use **Delete parcel** or **Delete analysis** deliberately: these actions
  remove the associated records and stored files/artifacts.
- Keep backups of both the database and storage backend. Restoring only the
  database can leave records pointing at missing files; restoring only files
  leaves orphaned objects.
- Do not use the project’s demonstration accounts or development secret key
  for a public deployment. Set a strong `SECRET_KEY`, disable debug, and
  configure production database and storage credentials outside source control.
- The default development server is intended for local use, not public
  internet exposure.

## 9. Troubleshooting

| Symptom | What to check |
|---|---|
| `python` or venv command not found | Install Python, recreate `venv`, and run commands from the repository root. |
| Dependency installation fails | Read the package/build error; confirm supported Python and OS dependencies, then retry installation in the venv. |
| Login fails | Check email/password, account activation, and whether you are using the development demo database. |
| No parcels on New Analysis | Create a parcel first; analysts only see their own parcels. |
| Image rejected | Confirm extension and actual file type match; use a supported image format, no more than 32 MB, and dimensions within the stated limits. |
| Saved image list does not load | Confirm login, parcel ownership, application server health, and browser network errors. |
| Comparison failed/no percentage | Read the stored error and registration status. Try clear images with greater shared coverage and fewer lighting/viewing differences. No measurement is returned when processing cannot support one. |
| Boundary upload rejected | Use a valid single WGS84 polygon in GeoJSON/KML, valid coordinates, UTF-8 text, and a file no larger than 8 MB. |
| Boundary comparison says spaces differ | Compare two geographic records or two image-pixel records; those coordinate systems are not interchangeable. |
| Map has no basemap | Check internet access and tile requests. The fallback keeps stored shapes visible. |
| Cloud file unavailable | Check storage backend name, bucket, region, endpoint, credentials, permissions, network, and object existence. Cloud errors are not silently hidden. |
| PDF lacks an image | Check that the corresponding stored media exists and is readable by the configured backend; the report can still be generated with a missing-media notice. |
| Page redirects to login | Sign in again; protected routes require an active session. |

## 10. Run tests

From the project root, run the full suite:

```powershell
.\venv\Scripts\python.exe -m pytest -q
```

The test suite uses an isolated in-memory database for application tests and
mocked S3-compatible responses for cloud behavior. It does not validate
credentials or connectivity to a live cloud account.

## 11. Quick reference

| Task | Navigation |
|---|---|
| Create/update a parcel | **Land Parcels** |
| Add a capture to a parcel | Parcel details → **Add image** |
| Compare previous/recent imagery | **New Analysis** / **Image Comparison** |
| View analysis details/artifacts | Analysis list or dashboard → open an analysis |
| Upload/compare boundaries | **Boundary Verification** → parcel **Manage** |
| View land-use estimates | **Land-Use Monitoring** |
| Browse parcel analysis history | **Historical Timeline** |
| Inspect/record a review | **Verification Queue** → analysis |
| Download a PDF | **AI Reports** or analysis **Report** |
| Ask about stored analysis values | **AI Assistant** |
| Update profile/password | **Settings** |
| Manage accounts and roles | **Manage Users** (administrator only) |

---

GeoSage is an engineering and monitoring aid, not a land-record authority.
Always verify important findings through official records and qualified field
survey.

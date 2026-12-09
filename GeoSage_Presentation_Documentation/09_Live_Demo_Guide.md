# Live Demo Guide

## Demo objective

Show one end-to-end parcel workflow: sign in, create or open a parcel, add
two images, inspect an analysis, show the review/history/report path and
explain limitations. The demo should demonstrate real outputs from the
application, not fabricated data or success states.

## Before the session

### Environment

From the repository root in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `.env` only with local, non-production values. Never expose a real
secret, password or cloud credential on screen. Start the server:

```powershell
python app.py
```

Open `http://127.0.0.1:5000/`. If browser access is remote, configure the
server and firewall appropriately; do not bind publicly with a development
server for a real deployment.

### Prepare genuine input files

- Prepare two supported images of the same location with a reasonable
  amount of overlap. JPG/JPEG, PNG, TIF and TIFF are accepted by the current
  upload flow, subject to its size and dimension limits.
- Prefer captures with similar viewing angle and enough stable features.
- Use a small valid GeoJSON or KML polygon only if showing the boundary
  workflow.
- The repository's `Dataset/` folder does not contain a ready-to-use image
  training dataset. Bring authorized sample images; do not imply that
  sample imagery ships with the project.
- Verify the selected files open locally and contain no confidential data.

### Preflight checklist

- Confirm the database and application start without errors.
- Confirm you can sign in to a prepared demo account; avoid displaying
  credentials.
- Confirm an existing test parcel or create one in advance.
- Run one image comparison before the presentation so the expected runtime
  is known. Keep another input pair ready in case alignment fails.
- Confirm the PDF download opens.
- Check network access for the normal OSM map demonstration.
- Keep the limitation slide visible if network or image inputs fail; do not
  claim an operation succeeded if it did not.

## Suggested 6–8 minute demonstration

### 1. Dashboard (30–45 seconds)

Show the parcel/analysis/review summaries and explain that the map is an
optional external tile layer. Point out the dashboard remains useful even
when the map cannot load.

### 2. Parcel record (45 seconds)

Open a parcel and show its name and available location fields. Explain that
latitude/longitude are optional and that a point location is not a parcel
boundary.

### 3. Image comparison (2–3 minutes)

Open the image-analysis form, select the previous and recent capture and
submit. On the result page, show:

- The registration status and diagnostics.
- The source and aligned/difference visuals, when generated.
- The overlap-aware percentage and candidate region list.
- The processing failure state if registration is rejected.

Say explicitly: “These are visual candidates in image space; they are not
legal findings.” Avoid claiming that a percentage represents property area.

### 4. Boundary workflow (1 minute, optional)

Open a stored boundary comparison or upload the prepared GeoJSON/KML. Show
the coordinate-space and geometry metrics. Explain that geographic inputs
are projected for measurement and image-space results stay in pixels. Do
not present edge-derived contours as surveyed property lines.

### 5. Review and history (1 minute)

Open the review queue/history. Explain that review decisions are human
records, and the latest review selection is deterministic (timestamp then
record ID). Do not use the review status to imply official certification.

### 6. PDF report (45–60 seconds)

Generate and open the report. Point out the input context, analysis metrics,
review status and limitation/disclaimer. Confirm the PDF is based on the
actual stored result.

### 7. Offline map fallback (optional, 1 minute)

Only demonstrate this if time allows. In browser developer tools, block the
OpenStreetMap tile host or temporarily use a network environment where tile
requests fail. Show the fallback message and confirm other dashboard
sections remain usable. Restore network access or remove the block, then
allow the browser to retry and show the map again. Do not disconnect the
entire system if doing so could interrupt the live demo.

## Narration cues

- “The map is a context layer; it is not the analysis engine.”
- “A failed registration is surfaced rather than hidden.”
- “The percentage describes changed pixels within valid overlap.”
- “The current land-use summaries are heuristics, not a trained classifier.”
- “Cloud storage has mocked test coverage; this demo uses local storage
  unless a controlled bucket has been independently configured.”

## Recovery plan

| Issue | Response |
|---|---|
| Server does not start | Switch to a prepared local recording/screenshots only if allowed; state that the live demo is unavailable rather than simulating success |
| Login fails | Use a prepared account privately; do not create or reveal a production credential on stage |
| Image registration fails | Show the honest failure and explain input suitability; use the preflighted pair only if it actually works |
| Report download fails | Do not present an old PDF as newly generated; explain the issue and continue with the report page/source evidence |
| OSM tiles fail | Show the expected fallback and continue with the dashboard |
| Cloud storage unavailable | Use local storage; do not claim a live cloud operation |

## After the demo

Sign out of the account, remove sensitive sample data according to the
project's retention policy, and stop the development server with
`Ctrl+C`. Do not leave a publicly accessible development server running.


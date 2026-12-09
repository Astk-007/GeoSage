# Presentation Slides Content (15 Slides)

Suggested duration: 10–15 minutes. Keep the slide text brief and use the
speaker notes or the longer script in
[the presentation speech](./08_Complete_Presentation_Speech.md) for detail.

## Slide 1 — GeoSage: Bhoomi Vision

**Subtitle:** A web-based workflow for parcel image comparison and GIS review  
**Presented by:** *[Name / Department / Institution]*

**Speaker cue:** Introduce the project as a decision-support prototype, not
a legal land-record authority.

## Slide 2 — Problem Context

- Comparing parcel images manually can be time-consuming.
- Image alignment and visual interpretation affect comparison quality.
- Parcel context, candidate changes and review history should be accessible
  together.
- A digital result still needs human and authoritative verification.

**Visual:** Two time-separated images of the same area.

## Slide 3 — Project Objectives

- Manage users and parcel records.
- Store and compare two image captures.
- Detect and visualize candidate pixel differences.
- Support polygon import/comparison and review history.
- Generate a shareable PDF summary.

## Slide 4 — Existing Workflow Challenges

- Manual image-by-image inspection.
- Disconnected records and files.
- Unclear provenance or review status.
- Map and storage access may depend on network/deployment setup.

**Note:** Avoid claiming that every existing land or GIS system has all
these shortcomings; this slide describes the workflow problem the prototype
targets.

## Slide 5 — Proposed GeoSage Workflow

```text
Register / sign in → Create parcel → Add captures → Compare
→ Inspect candidate regions → Review → Export PDF
```

**Visual:** Simple left-to-right workflow with a human-review checkpoint.

## Slide 6 — System Architecture

- Flask application factory and modular blueprints.
- SQLAlchemy persistence for users, parcels, images, analysis, boundaries
  and reviews.
- Processing modules for image comparison and geometry.
- Local filesystem by default; optional S3-compatible storage.
- Browser UI with Leaflet map and dashboard charts.

**Visual:** Use the architecture diagram from
[System Architecture](./03_System_Architecture.md).

## Slide 7 — Image Processing Pipeline

- Validate and decode both images.
- Improve local contrast and extract ORB keypoints.
- Match binary descriptors; estimate alignment with RANSAC.
- Restrict differences to valid overlap.
- Threshold, clean and group candidate changed pixels.

## Slide 8 — Interpreting Change Results

- Percentage is based on valid image overlap.
- Output regions are pixel/image-space candidates.
- Shadows, season, lighting and residual alignment may create differences.
- Failed registration does not produce a trustworthy percentage.
- Human verification remains necessary.

## Slide 9 — GIS and Boundary Workflow

- Parse GeoJSON/KML polygons and validate geometry.
- Project geographic input to a shared local UTM space for measurements.
- Compare intersection, union, overlap and displacement.
- Keep geographic and pixel coordinate spaces separate.

**Callout:** Geometric similarity is not proof of ownership or a surveyed
boundary.

## Slide 10 — Application Features

- Authentication, parcel management and image selection.
- Dashboard, history, reviews and report generation.
- Boundary file workflows.
- Local rule-based assistant using stored analysis values.
- Responsive interface and offline map fallback.

## Slide 11 — Data, Security and Storage

- Login-protected routes and ownership checks.
- Password hashing and CSRF-protected forms.
- Storage interface supports local files and configured S3-compatible
  services.
- Credentials come from environment configuration.
- Cloud behavior was tested with mocks, not a live bucket.

## Slide 12 — Verification and Evidence

- Prior complete pytest run: **52 passed**.
- Focused coverage includes authentication, parcels, uploads, storage,
  geometry, reports and review timestamp consistency.
- Manual browser check: map fallback appears on tile failure and clears
  after network recovery.
- These are software checks, not field-accuracy validation.

## Slide 13 — Comparison with Existing Tools

- GeoSage focuses on a compact parcel-image-to-review workflow.
- Google Earth Engine offers cloud-scale geospatial datasets and analysis.
- ArcGIS Pro is a full-featured desktop GIS.
- Bhuvan is an Indian geo-platform; Planet provides satellite monitoring
  products.
- These tools have different data, scale, operational and licensing models.

**Caution:** This is a scope comparison, not a claim that GeoSage replaces
any platform.

## Slide 14 — Limitations and Future Work

- No trained ML model or field-calibrated accuracy evidence.
- No orthorectification or satellite acquisition pipeline.
- OSM tiles need network access.
- Boundary candidates are not legal/survey outputs.
- Future: labeled datasets, calibration, CRS-aware raster support, stronger
  validation and production operations.

## Slide 15 — Conclusion and Questions

- GeoSage brings parcel records, image comparison, geometry review and
  reporting into one prototype.
- It automates screening; people and authoritative data make decisions.
- Questions?

**Final takeaway:** “A useful review aid is not a substitute for verified
survey evidence.”


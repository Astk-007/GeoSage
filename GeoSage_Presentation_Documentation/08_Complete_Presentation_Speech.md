# Complete Presentation Speech

Replace bracketed fields before presenting. The scripts describe the
repository as implemented; they do not claim field validation, learned-model
accuracy or live S3/R2 verification.

## Two-minute version

Good [morning/afternoon]. My project is GeoSage – Bhoomi Vision, a web-based
prototype for organizing parcel records and reviewing changes between two
images of the same area.

The workflow begins with an authenticated user creating a parcel and adding
previous and recent image captures. The application validates the uploads,
then uses OpenCV to find visual features, align the images where possible,
and compare their shared overlap. Candidate pixel differences are grouped
into regions and shown with analysis diagnostics. If the images cannot be
registered reliably, the application records that failure rather than
presenting a misleading change percentage.

GeoSage also stores parcel history, supports GeoJSON/KML boundary workflows,
records human review decisions and can generate a PDF report. Geographic
polygon comparisons use a projected coordinate system for measurements;
image-derived candidates remain in pixel space. The dashboard uses Leaflet
and displays a fallback when OpenStreetMap tiles are unavailable.

An important technical distinction is that the current project uses
classical computer vision and heuristics. It does not contain a trained
Random Forest or deep-learning model. Land-use values are heuristic, the
assistant is rule-based, and visual differences are not legal proof of
encroachment or land-use change.

The prior full test run completed with 52 passing tests, and a manual browser
check verified map fallback and recovery. These checks show software
behavior, not survey-grade accuracy. The goal is to make screening and
review more organized while keeping human verification central. Thank you.

## Five-minute version

Good [morning/afternoon]. I am [name], and I will present GeoSage – Bhoomi
Vision. It is a Flask application that brings parcel information, image
comparison, boundary review and reporting together in one workflow.

The problem we are addressing is the effort involved in comparing images
from different times while keeping the parcel record, analysis observations
and reviewer decision connected. GeoSage supports that workflow, but it does
not replace an official land-record system or a qualified survey.

The user signs in, creates a parcel and uploads or selects a previous and a
recent image. The upload path checks file type, decodability, dimensions and
size. The processing code uses OpenCV. It preprocesses the images, detects
ORB keypoints, compares binary descriptors and estimates a transform using
RANSAC. The recent image is aligned to the previous image when the match is
reliable. A valid-overlap mask ensures that pixels outside the common image
area do not inflate the comparison.

The system then calculates pixel differences, applies a threshold and
morphological cleanup, and groups connected pixels into candidate regions.
The output includes diagnostics and visual artifacts. If alignment fails,
the software records an unsuccessful analysis instead of reporting an
unsupported percentage. Differences can still result from shadows,
vegetation, season, weather, camera angle or image quality, so the results
need human interpretation.

The GIS workflow accepts polygon geometry in GeoJSON or KML. For geographic
polygons, the application projects them into a shared local UTM coordinate
system before calculating area/distance-related metrics. Pixel-space
boundaries remain in image coordinates and are not compared as though they
were longitude and latitude. Intersection, union, overlap and displacement
describe how two shapes differ; they do not prove title or legal boundaries.

Beyond processing, the system includes authentication, parcel management,
dashboard summaries, history, human review records and ReportLab PDF
generation. The dashboard uses Leaflet, and its map fallback keeps the rest
of the page usable when external map tiles fail. Local filesystem storage is
the default. An S3-compatible backend can be configured through environment
variables, and its current tests use mocked responses rather than a live
cloud bucket.

The repository's “AI” framing needs a precise explanation. The image
comparison is classical computer vision. Land-use proportions use HSV and
edge heuristics. The assistant uses deterministic question rules and stored
analysis values. The code does not contain a trained Random Forest,
Landsat-learning pipeline or generative AI API. That honesty matters when
we discuss results.

The prior full test run had 52 passing tests, including coverage for
authentication, parcel workflows, storage, geometry, reports and review
selection. A manual browser check covered map failure and recovery. This is
evidence that the tested software paths work; it is not an accuracy study or
field validation.

To summarize, GeoSage organizes a repeatable screening-and-review workflow.
Its value is connecting images, parcel context, candidate differences and
human decisions. Future work should focus on a labeled ground-truth dataset,
accuracy evaluation, georeferenced raster support and operational
hardening. Thank you. I welcome your questions.

## Ten-to-fifteen-minute version

### Opening and motivation

Good [morning/afternoon], respected faculty members and everyone present.
My name is [name], and today I am presenting **GeoSage – Bhoomi Vision**.
The project explores how a web application can organize parcel information
and support the review of visual differences between two images of the same
area.

Land monitoring often involves information spread across images, maps,
parcel records and reviewer notes. Comparing two captures manually can be
slow, and interpreting an image difference without context can be
misleading. My aim was to connect these steps into a practical prototype:
create a parcel record, associate captures, run a comparison, inspect
candidate regions, record a human review and generate a report.

I want to state the scope clearly at the beginning. GeoSage is a decision
support and screening tool. It does not certify ownership, determine legal
encroachment, replace cadastral records or replace a surveyor. Image
processing can identify pixels that look different, but a person must
investigate why they differ and consult authoritative evidence.

### Application and user workflow

The application is implemented with Flask. Users register and sign in, then
create a parcel with a name and optional location details. Images can be
uploaded or selected from images associated with that parcel. The application
checks the upload and then records image metadata and storage keys.

The user selects an earlier and a more recent capture and submits an
analysis. A successful analysis has a visual output, candidate region
measurements and registration diagnostics. A failed registration is also
meaningful: it indicates that the inputs did not support a reliable
comparison, and the system avoids presenting an unsupported change result.

The parcel is also the context for history and review. A reviewer can record
a finding, and history preserves those review records. Where two review
timestamps are identical, the application uses the record ID as a
deterministic tie-breaker. The dashboard, history view and generated PDF
therefore display the same latest review. Finally, ReportLab generates a PDF
summary using the records and available stored artifacts.

### Image-comparison method

Now I will explain the main image-processing flow. First, the input images
are validated and decoded. The pipeline converts them to grayscale and uses
CLAHE to improve local contrast. ORB detects keypoints and creates binary
descriptors. The system compares descriptors using Hamming distance and
filters ambiguous matches using a ratio test.

The remaining correspondences are used by RANSAC to estimate a homography.
RANSAC helps distinguish consistent matches from outliers. The pipeline
checks match and transform quality before proceeding. When accepted, the
recent image is warped into the previous image's frame. The overlap mask
identifies where both images contain real image data.

Within that overlap, the software calculates image differences. It smooths
high-frequency variation, selects a threshold using Otsu's method subject
to a minimum floor, applies morphological operations and groups connected
pixels. Small components are filtered, and a bounded set of candidate
regions is retained. The change percentage is based on valid overlapping
pixels, not on surveyed land area.

This method has limitations. Misalignment may leave residual differences.
Seasonal vegetation, shadows, rain, illumination, sensor behavior and
compression can all change pixel values. Therefore, a highlighted region
means “inspect this area,” not “the land legally changed.” A robust product
would need controlled imagery, ground truth, calibration and evaluation
across locations and seasons.

### GIS and boundaries

The project also provides polygon workflows using GeoJSON and KML. The
geometry is parsed and validated. When comparing geographic polygons, the
application transforms them into a shared local UTM projection for
measurements. This is important because longitude and latitude are angular
coordinates, not a direct planar distance unit. Image-derived candidates
are explicitly in pixel space and are not mixed with geographic coordinates.

The system can calculate geometric relationships such as intersection,
union, overlap and Hausdorff displacement. These values describe shape
agreement. They cannot answer legal questions by themselves; coordinate
reference system, survey source, accuracy and authority all matter. The
boundary extraction from image edges is a candidate-generation step, not a
cadastral surveying algorithm.

### Architecture, storage and user interface

The architecture uses an application factory, Flask blueprints, SQLAlchemy
models, processing modules and server-rendered Jinja templates. The current
data model covers users, parcels, images, analysis results, regions,
boundary records, review records and land-use observations.

Files use a storage abstraction. Local disk is the default, and an
S3-compatible backend can be configured, including an R2-compatible
endpoint. Credentials are environment-provided; none are intended to be
hard-coded. The cloud workflow has mock-based test coverage, but I have not
validated it against a live bucket. That distinction is important for
deployment readiness.

The dashboard shows summaries and charts and includes a Leaflet map. The map
depends on external OpenStreetMap tiles. If tiles fail, a fallback message
appears while the rest of the dashboard stays available. A browser check
verified that the fallback clears after the browser reports connectivity
again. The app can retry tile loading, but it does not bundle an offline
basemap.

### What the project does and does not mean by AI

Although the project title includes AI, the implementation I am presenting
is classical computer vision and deterministic heuristics. The repository
does not contain a trained Random Forest classifier, a Landsat training
workflow or a generative AI integration. Broad land-use proportions are
derived using color and edge heuristics. The in-app assistant maps a limited
set of question patterns to already-stored analysis values.

This is not a weakness to hide; it is a boundary to communicate accurately.
A future supervised model should begin with a rights-cleared, representative,
labeled dataset. It should use parcel-level splits to avoid leakage, measure
precision and recall by class, test on new locations and seasons, and report
uncertainty. Only after that evaluation should an accuracy claim be made.

### Testing and evidence

The prior complete pytest run finished with 52 passing tests. Coverage
includes authentication, parcel CRUD, upload validation, storage behavior,
mocked S3-compatible operations, geometry, report generation and the
equal-timestamp review-selection case. The map fallback and recovery were
also manually exercised in a browser. These checks verify software behavior
for the tested conditions; they do not establish geographic accuracy,
legal validity or production-scale performance.

### Closing

To conclude, GeoSage connects parcel records, image comparison, GIS
measurements, reviewer decisions and PDF reporting in a single workflow.
The strongest claim I can make is that it is a working prototype for
screening and organizing review. It highlights candidate differences and
preserves the workflow context, while leaving final interpretation to people
and authoritative data.

The next steps are to obtain validated reference data, evaluate algorithms
systematically, support explicit georeferenced raster workflows, test
cloud storage against a controlled live service, and harden deployment
operations. Thank you for your time. I am happy to answer questions.

## One-minute closing

GeoSage brings parcel information, image comparison, boundary metrics,
human review and PDF reporting into one application. Its current image
analysis uses classical computer vision and its land-use summary is
heuristic; it does not claim trained-model accuracy or legal boundary
verification. The software tests confirm key application workflows, while
field accuracy remains future validation work. GeoSage should be used to
organize screening and guide human review, not replace official records or
survey evidence. Thank you.


# Technology Stack

## Overview

GeoSage – Bhoomi Vision is a server-rendered Flask web application. Its
current implementation combines conventional web engineering, classical
computer vision and GIS geometry operations. A package appearing in
`requirements.txt` does not, by itself, mean the application uses every
capability of that package.

## Runtime and application stack

| Layer | Technology | Use in this project |
|---|---|---|
| Language | Python | Application routes, data models and processing modules |
| Web framework | Flask | Application factory, request handling, templates and JSON APIs |
| Route organization | Flask Blueprints | Authentication, parcels, analysis, boundaries, reports and related endpoints |
| Templates | Jinja | Server-rendered HTML pages |
| Authentication | Flask-Login | Login state, protected routes and user loading |
| Request protection | Flask-WTF / CSRF | CSRF protection for form submissions |
| ORM | Flask-SQLAlchemy and SQLAlchemy | Database models, queries and transactions |
| Configuration | `python-dotenv` | Optional `.env` loading; production secrets should come from environment |
| Production server | Gunicorn | WSGI serving configuration for supported Linux deployments |

## Data and persistence

- **Database:** SQLite is the local default. `DATABASE_URL` can select a
  different SQLAlchemy-supported database. The application currently models
  users, parcels, images, analysis results, detected regions, boundaries,
  reviews and land-use observations.
- **File storage:** local filesystem is the default. The storage abstraction
  also supports S3-compatible services, including Cloudflare R2, when
  configured with environment variables. Cloud interactions were verified
  with mocks; no live bucket is claimed as tested.
- **Migrations/deployment:** deployment scaffolding exists in the repository.
  Production use still requires deliberate durable database and file-storage
  configuration.

## Computer vision and image handling

| Package | Observed project use |
|---|---|
| OpenCV (`opencv-python-headless`) | Image decoding and processing, CLAHE, ORB features, matching, homography, pixel differences, morphology, contours and connected components |
| NumPy | Image arrays and numerical calculations |
| Pillow | Upload content validation and image metadata/dimensions |
| scikit-image | Declared dependency; no central change-detection workflow relies on a learned scikit-image model |
| scikit-learn | Declared dependency; no Random Forest training or inference was found in the inspected runtime |

The change detector is a deterministic image-processing pipeline. It does
not download satellite imagery or train a model.

## GIS and visualization

| Package / library | Project role |
|---|---|
| Shapely | Polygon validity, intersections, unions, differences and geometric comparison |
| pyproj | Coordinate projection for geographic polygon measurements |
| GeoPandas | Declared geospatial dependency; not the core boundary-comparison path |
| rasterio | Declared raster dependency; uploaded image analysis does not currently use it for georeferenced raster processing |
| Folium | Declared dependency; the browser dashboard map is implemented with Leaflet |
| Leaflet | Interactive browser map |
| OpenStreetMap | Remote basemap tile source; tiles require network connectivity |
| Chart.js | Dashboard charts, loaded from the project’s local vendor assets |

Image-derived boundary candidates use pixel coordinates. They should not be
interpreted as georeferenced cadastral measurements.

## Reports, cloud and testing

- **ReportLab:** creates downloadable PDF analysis reports.
- **boto3:** S3-compatible object operations; endpoint and credentials are
  supplied through environment configuration, not source constants.
- **pytest:** test runner for unit, route and integration-style tests.
- **Gunicorn / Docker / Render configuration:** deployment aids are present,
  but their presence is not proof of a production deployment.

## Front end

The interface uses HTML templates, CSS and JavaScript. It does not depend on
a separate React/Vue frontend build. The dashboard uses Leaflet for maps and
Chart.js for charts, with application JSON endpoints supplying records.

## Important distinction: “AI” in the project

The product name and project framing use “AI,” but the inspected application
does not contain a trained deep-learning or Random Forest model. Its core
comparison uses ORB feature matching plus conventional image-processing
thresholds. Land-use proportions come from color/edge heuristics, and the
assistant is a deterministic keyword/rule feature over saved analysis data.
These are real implemented functions, but they are not evidence of trained
machine learning or general-purpose generative AI.

## Configuration and secret handling

Copy `.env.example` to `.env` for local configuration and provide unique
secrets in environment variables. Do not commit `.env`, real credentials,
production `SECRET_KEY` values or storage access keys. Keep local storage as
the default unless a properly configured S3-compatible bucket is available.


# GeoSage - BHOOMI VISION

**AI-Powered Rural Land Intelligence & Boundary Verification System**

*"Intelligent Land Monitoring, Boundary Verification and Change Detection Using AI."*

GeoSage is an academic engineering mini-project that compares old and recent satellite/drone images of rural land parcels to flag detected visual changes, screen possible boundary mismatches, classify land-use transitions, and generate explainable, human-reviewable PDF reports.

> ⚠️ **Disclaimer — read before use.** All AI findings produced by GeoSage are *preliminary screening aids only*. They are never legally verified property boundaries and must be confirmed by authorized land surveyors or officials.

The current image comparison uses classical computer vision (ORB/RANSAC
registration and pixel differencing), land-use proportions are heuristic,
and the assistant is rule-based. The application does not currently run a
trained land-change model or automatically acquire satellite imagery.

## Tech Stack

| Layer | Technology |
|---|---|
| **Frontend** | HTML5, CSS3, JavaScript, Bootstrap 5, Leaflet.js, Chart.js |
| **Backend** | Python 3.11 (validated local runtime), Flask, SQLAlchemy |
| **AI / Computer Vision** | OpenCV, NumPy, Pillow, scikit-image, scikit-learn |
| **Geospatial** | Shapely, pyproj, rasterio, folium |
| **Reporting** | ReportLab, Matplotlib |
| **Security** | Flask-Login, Werkzeug password hashing, CSRF protection |

Everything is free and open source. Image analysis and local storage run
without paid APIs or cloud AI services. OpenStreetMap tiles are an optional
online basemap; the dashboard keeps parcel geometry visible if tiles fail.

### File storage

Local filesystem storage is the default. Uploads, generated analysis artifacts,
media retrieval, image comparison, and PDF report images all use the same
storage interface. For persistent deployments, configure an S3-compatible
bucket (including Cloudflare R2) using `STORAGE_BACKEND=s3` or `r2`,
`AWS_S3_BUCKET`, and environment-provided credentials. For R2, also set
`AWS_REGION=auto` and `S3_ENDPOINT_URL` to the account-specific endpoint. An optional
`S3_PUBLIC_BASE_URL` is used for generated URLs; otherwise the backend creates
one-hour presigned URLs. Do not put credentials in source control; see
`.env.example` for variable names.

## Quick Start (PowerShell)

For the full operator walkthrough, see [USER_GUIDE.md](USER_GUIDE.md) or the
downloadable [PDF user guide](outputs/reports/GeoSage_User_Guide.pdf).

```powershell
cd path\to\GeoSage

# 1. Create and activate a virtual environment
python -m venv venv
.\venv\Scripts\Activate.ps1

# 2. Install dependencies
pip install --upgrade pip
pip install -r requirements.txt

# 3. (Optional) copy local config (if not exists)
Copy-Item .env.example .env

# 4. Initialize database (automatic on first run, but explicit here)
flask --app app init-db

# 5. Run the application
python app.py
# -> open http://127.0.0.1:5000
```

## Project Status

**✅ Core local workflows implemented.** The current test count and run
result are reported in the Testing section below.

**Latest full-suite run (2026-12-06): 61 passed** on the repository's Python
3.11 virtual environment. This verifies tested software paths, not field
accuracy or production-scale reliability.

The application includes the following workflows. Local storage is the
default; see the storage configuration above for S3/R2 deployments.

### ✅ Stage 1: Project Foundation
- Flask application factory with application-factory pattern
- SQLite database with SQLAlchemy ORM
- Eight database tables (users, land_parcels, land_images, analysis_results, detected_regions, boundary_records, review_records, land_use_observations)
- Configuration management with environment support
- Health endpoint and basic homepage
- All tests passing

### ✅ Stage 2: Authentication, Dashboard, Parcels, Image Upload
- User registration with password strength validation
- User login with session management
- Role-based authorization (Administrator, Land Analyst)
- Protected routes and backend permissions enforcement
- Parcel CRUD operations with optional geospatial metadata
- Image upload with comprehensive validation (extension, MIME, size, dimensions)
- Secure file serving with cross-user access prevention
- Dashboard with real-time statistics

### ✅ Stage 3: Computer Vision Engine
- Image preprocessing (decoding, validation, contrast normalization)
- ORB feature detection with descriptor extraction
- Feature matching with Lowe ratio filtering
- RANSAC homography estimation and image warping
- Comprehensive change detection with thresholding and morphological operations
- Region extraction with pixel area, bounding box, centroid analysis
- Quality metrics for review priority
- Honest registration failures with clear explanations

### ✅ Stage 4: Boundary Detection, GIS and Heatmaps
- GeoJSON and KML upload with validation
- Classical boundary detection from imagery
- Polygon comparison using Shapely (intersection, union, IoU calculation in UTM CRS)
- Metric area calculations in projected CRS (never from degrees)
- Encroachment screening with priority classification
- Change heatmap generation with green-yellow-red intensity coding
- Boundary drawing API endpoint; no interactive drawing control is exposed in the current UI
- GIS dashboard with interactive maps and parcel visualization

### ✅ Stage 5: Land-Use Intelligence, Explainable AI and Risk Analysis
- Classical land-use classification using HSV segmentation baseline
- Land-use change comparison with category proportions
- Comprehensive explainability module (WHY WAS THIS AREA FLAGGED?)
- Transparent review priority engine with measurable factors
- Region explanations with limitations and verification recommendations

### ✅ Stage 6: Historical Monitoring and Interactive GIS Dashboard
- Smart change timeline with multiple images per parcel
- Historical analytics with trend charts
- GIS dashboard with Leaflet integration
- Human verification workflow with status tracking

### ✅ Stage 7: PDF Reports, Smart Assistant, Final UI
- Professional PDF report generator using ReportLab
- Complete report sections including images, measurements, explanations
- Mandatory verification disclaimer prominently displayed
- Offline rule-based assistant using stored analysis values
- Comprehensive UI/UX with dark theme and professional design

### ✅ Stage 8: Complete Testing, Documentation and Delivery
- Automated tests for core user, authorization, processing and storage workflows
- Synthetic computer-vision checks; these are not field-accuracy validation
- Image downscaling before feature processing
- No sample imagery dataset is bundled in this checkout (`sample_data/` is empty)
- Complete automated test suite (see the current result below)
- System architecture documentation and diagrams
- Use-case diagrams and data flow documentation
- Mini-project report with all required sections
- Presentation outline and viva questions (25+ Q&A pairs)

## Project Structure

```
GeoSage/
├── app.py                    # Flask application factory + entry point
├── config.py                 # Configuration management
├── requirements.txt          # Python dependencies
├── .env.example              # Environment template
│
├── database/                 # SQLAlchemy models + db instance
│   ├── db.py              # Database connection
│   ├── migrations.py      # Schema migrations
│   └── models.py          # All 8 database tables
├── modules/                 # Core application modules
│   ├── preprocessing.py   # Image preprocessing
│   ├── registration.py    # Image registration
│   ├── change_detection.py # Change detection
│   ├── visuals.py        # Heatmaps and overlays
│   ├── priority.py       # Review priority engine
│   ├── explain.py        # Region explanations
│   ├── landuse.py        # Land-use classification
│   ├── boundaries.py     # Boundary validation
│   ├── boundary_detection.py # Candidate detection
│   ├── pipeline.py       # End-to-end analysis
│   ├── report.py         # PDF report generation
│   ├── assistant.py      # Smart assistant
│   └── session.py        # Session management
├── routes/                  # Flask blueprints
│   ├── auth.py           # Authentication
│   ├── main.py           # Public routes
│   ├── parcels.py        # Parcel management
│   ├── uploads.py        # File upload handling
│   ├── admin.py          # Administrator functions
│   ├── analysis.py       # Analysis workflow
│   ├── boundaries.py     # Boundary management
│   ├── landuse.py        # Land-use monitoring
│   ├── history.py        # Historical timeline
│   ├── reviews.py        # Human verification
│   ├── reports.py        # PDF reports
│   └── assistant.py      # AI assistant
├── templates/              # HTML templates
│   ├── analysis/         # Analysis pages
│   ├── boundaries/      # Boundary management
│   ├── auth/            # Login/register
│   ├── admin/           # Admin functions
│   └── ...             # Other pages
├── static/                 # Static assets
├── uploads/                # Uploaded images
├── outputs/                # Generated artifacts
├── tests/                  # Pytest suite
├── README.md               # Documentation
└── IMPLEMENTATION_REPORT.md # Implementation details
```

## Technical Specifications

### Core Design Principles

1. **Honest Algorithms**: All computer vision methods are transparent and documented; registration failures are reported, never forced
2. **Security**: Comprehensive backend authorization, CSRF protection, secure file handling, thorough test coverage
3. **Data Integrity**: Real database values drive all dashboard statistics; no invented data or fake coordinates
4. **User Experience**: Professional dark GIS dashboard with responsive design, smooth transitions, loading indicators
5. **Documentation**: Complete technical and user documentation with all required deliverables

### Key Features

- **AI-Powered Analysis**: Genuine computer vision engine with ORB registration and change detection
- **Geospatial Processing**: Boundary comparison in projected CRS, never from degrees
- **Explainable Results**: Detailed region explanations with limitations and verification recommendations
- **Human Verification**: Review workflow with audit trail and role-based access
- **Professional Reports**: PDF generation with all analysis components
- **Smart Assistant**: Offline deterministic rules over stored analysis values
- **Interactive Dashboard**: GIS with Leaflet integration and real-time statistics
- **Comprehensive Testing**: See the latest full-suite result below

## Running the Application

1. Navigate to the project directory
2. Create virtual environment: `python -m venv venv`
3. Activate: `source venv/bin/activate` (Windows: `venv\Scripts\activate`)
4. Install dependencies: `pip install -r requirements.txt`
5. Initialize database (optional but recommended): `flask --app app init-db`
6. Run the application: `python app.py`
7. Access at: http://127.0.0.1:5000

## Testing

```powershell
.\venv\Scripts\python.exe -m pytest tests -v
```

**Current Test Results: 61 passed** (2026-12-06). Passing software tests do
not establish geospatial accuracy or production readiness. See
[advanced validation evidence](GeoSage_Presentation_Documentation/13_Advanced_Validation.md)
for synthetic limits and performance measurements.

## Key Achievements

- ✅ Core local workflows implemented and regression-tested
- ✅ Classical computer-vision methods and limitations documented
- ✅ Professional user experience with modern UI/UX
- ✅ Complete documentation and deliverables
- ✅ Authentication, authorization and CSRF protections covered by tests
- ✅ Modular architecture; production use still requires deployment hardening

### Storage backend note

The backend name and required bucket are validated at application startup.
Cloud object operations surface a clear error to the affected workflow rather
than silently falling back to local storage. Local mode remains the default.

## Project Impact

GeoSage provides a robust, secure, and user-friendly solution for rural land intelligence and boundary verification. It serves as an excellent example of:

- **Full-stack development**: From database models to frontend interface
- **Security engineering**: Comprehensive authentication and data protection
- **AI integration**: Classical computer vision with honest reporting
- **Documentation**: Complete technical and user documentation
- **Testing**: Thorough test coverage with continuous validation
- **User experience**: Professional interface with responsive design

The system is ready for deployment, demonstration, and academic evaluation as a comprehensive engineering mini-project.

**Status: ✅ COMPLETE - All requirements specified in the original development prompt have been successfully implemented.**

For more detailed implementation information, refer to the `IMPLEMENTATION_REPORT.md` file.

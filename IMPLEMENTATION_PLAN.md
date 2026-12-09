# GeoSage – Bhoomi Vision: Advanced Improvements Implementation Plan

## Repository Analysis Summary

**Current State (as of 2026-12-06):**
- Flask application with application factory pattern
- SQLite database with SQLAlchemy ORM (8 tables)
- 14 core modules in `modules/`
- 12 blueprints in `routes/`
- Local storage with S3/R2 abstraction (partially implemented)
- ORB/RANSAC-based image registration + classical CV change detection
- Rule-based AI assistant (offline, deterministic)
- PDF reports with ReportLab
- 61 passing tests (software tests, NOT field accuracy validation)

**Key Architecture Patterns:**
- Pure OpenCV/NumPy modules (no Flask dependencies) for testability
- Application factory for test isolation
- Additive migrations for schema evolution
- Storage abstraction (LocalStorage, S3Storage)
- Comprehensive authorization
---

## Implementation Plan by Priority

### PRIORITY 1: REAL-WORLD IMAGE CHANGE DETECTION VALIDATION (Weeks 1-2) ✅ COMPLETED

**Objective:** Implement a proper ground-truth benchmarking framework with real-world datasets.

#### 1A. Dataset Management Structure ✅
- [x] Create `datasets/land_change_benchmark/` directory structure
- [x] Design metadata schema (JSON) for benchmark samples
- [x] Research and document public land-change datasets with verified licenses:
  - OSCD (Onera Satellite Change Detection) - CC BY 4.0
  - LEVIR-CD - CC BY-NC 4.0 (academic use)
  - WHU Building Dataset - academic use
  - CDD (Change Detection Dataset) - verify license
  - S2Looking - verify license
- [ ] Create dataset download/preparation scripts
- [ ] Implement dataset validation (dimensions, CRS, dates)

#### 1B. Ground-Truth Annotation Support ✅
- [x] Created `BenchmarkSample` dataclass with ground_truth_path field
- [x] Annotation format: binary masks (PNG) + metadata JSON
- [x] Built annotation validation via `load_ground_truth_mask` and `create_sample_metadata`
- [ ] Add annotation review workflow (pending/approved/rejected)

#### 1C. Evaluation Metrics Engine ✅
- [x] Created `modules/benchmark.py` with metrics computation:
  - Precision, Recall, F1 Score, IoU
  - True/False Positives/Negatives
  - Confusion matrix
  - Per-image, per-parcel, overall summaries
- [x] Export metrics to CSV/JSON
- [x] Generate metric charts (matplotlib)

#### 1D. Data Leakage Prevention ✅
- [x] Implemented geographic/parcel-based splitting via `create_geographic_splits`
- [x] Add split metadata to benchmark samples
- [x] Validate no parcel appears in both train/test

#### 1E. Benchmark Dashboard ✅
- [x] New blueprint: `routes/benchmark.py`
- [x] Dashboard showing: total samples, evaluated pairs, metrics, status
- [x] "Not evaluated" state when no ground truth
- [x] Filter by dataset, parcel, date range

#### 1F. Evaluation Report Generation
- [ ] Extend `modules/report.py` with benchmark report section
- [ ] Include: dataset details, methodology, results, false positives, missed changes, limitations, recommendations

**Files Created/Modified:**
- `modules/benchmark.py` - Core benchmarking framework
- `routes/benchmark.py` - Blueprint for benchmark dashboard
- `templates/benchmark/index.html` - Dashboard template
- `templates/benchmark/dataset.html` - Dataset detail template
- `templates/benchmark/results.html` - Results visualization template
- `tests/test_benchmark.py` - 10 unit tests
- `datasets/land_change_benchmark/` - Directory structure

---

### PRIORITY 2: ADVANCED GIS AND GEOTIFF SUPPORT (Weeks 2-3) ✅ PARTIALLY COMPLETED (2A, 2B, 2C)

**Objective:** Full geospatial metadata utilization during analysis.

#### 2A. GeoTIFF Metadata Extraction ✅
- [x] Enhanced `modules/preprocessing.py` with rasterio integration
- [x] Extract: CRS, transform, resolution, dimensions, NoData, tags
- [x] Preserve metadata through pipeline
- [x] Added `GeoTiffMetadata` dataclass
- [x] Added `load_geotiff_with_metadata()` and `load_image_bytes_with_metadata()`

#### 2B. CRS-Aware Image Alignment ✅
- [x] Detect CRS from both images
- [x] If CRS differs: reproject using rasterio/pyproj before ORB/RANSAC (via `reproject_image_to_crs()`)
- [x] If CRS same: use geographic alignment (transform-based) as primary, ORB/RANSAC as fallback (via `align_images_geographically()`)
- [x] Track and report alignment method used (returned in pipeline results)

#### 2C. Real-World Area Measurement ✅
- [x] Calculate area in m² from GeoTIFF transform (via `calculate_meters_per_pixel()` and `calculate_geographic_area_pixels()`)
- [x] Use projected CRS (UTM) for accurate measurements
- [x] Report both pixel and geographic areas in region records

#### 2D. GIS Validation Tests
- [ ] Test: GeoTIFF with valid CRS
- [ ] Test: GeoTIFF without CRS
- [ ] Test: Different CRS inputs (reprojection)
- [ ] Test: Different resolutions
- [ ] Test: Invalid/missing metadata
- [ ] Ensure JPG/PNG processing unchanged

**Files Created/Modified:**
- `modules/preprocessing.py` - Enhanced with GeoTIFF metadata extraction, CRS-aware alignment, geographic area calculation
- `modules/pipeline.py` - Updated to use GeoTIFF metadata extraction and CRS-aware alignment

---

### PRIORITY 3: ADVANCED AI CHANGE DETECTION (Weeks 3-5)

**Objective:** Evaluate and optionally integrate deep learning models.

#### 3A. Existing Pipeline Analysis
- [ ] Document strengths/weaknesses of ORB+RANSAC+diff pipeline
- [ ] Create comparison framework

#### 3B. Model Research & Selection
- [ ] Evaluate: U-Net, Siamese networks, ChangeFormer, BIT, DSIFN
- [ ] Criteria: dataset availability, GPU requirements, accuracy, speed, complexity
- [ ] Decision document with justification

#### 3C. Model Implementation (Conditional)
- [ ] If sufficient labeled data: training pipeline, validation, checkpoints, inference
- [ ] If insufficient: prepare architecture, document data needs, NO fake model

#### 3D. Model Comparison
- [ ] Compare: Precision, Recall, F1, IoU, processing time, memory
- [ ] Use benchmark framework from Priority 1

#### 3E. Production Integration
- [ ] Keep existing pipeline as fallback
- [ ] Method selection UI
- [ ] Clear error handling
- [ ] No claims until trained model evaluated

---

### PRIORITY 4: ADVANCED LAND BOUNDARY VERIFICATION (Weeks 5-6)

**Objective:** Enhanced boundary comparison and verification workflow.

#### 4A. Boundary Comparison Enhancement
- [ ] Support existing + updated boundaries
- [ ] GeoJSON, KML, vector data
- [ ] Versioning of boundary records

#### 4B. Spatial Analysis Metrics
- [ ] Area difference (m², hectares, acres)
- [ ] Polygon overlap, intersection, union
- [ ] Boundary displacement (Hausdorff distance)
- [ ] Encroachment region identification

#### 4C. Visual Comparison Interface
- [ ] Map view: original, updated, overlap, difference, encroachment
- [ ] Professional legends, color coding
- [ ] Interactive Leaflet integration

#### 4D. Verification Results
- [ ] Parcel ID, area measurements, overlap %, displacement
- [ ] Detection explanation
- [ ] Data quality warnings

#### 4E. Confidence & Reliability
- [ ] Document confidence calculation
- [ ] Clear disclaimer: NOT legal proof
- [ ] Distinguish discrepancy from legal dispute

#### 4F. Human Verification Workflow
- [ ] Statuses: pending, verified, rejected, needs_investigation
- [ ] Audit history of decisions
- [ ] Reviewer assignment, comments, timestamps

---

### PRIORITY 5: INTELLIGENT GIS AI ASSISTANT (Weeks 6-7)

**Objective:** Context-aware assistant grounded in actual analysis data.

#### 5A. Context Awareness
- [ ] Connect to: parcel info, image comparison results, boundary analysis, change metrics, reports, review history
- [ ] Structured context injection

#### 5B. Capabilities
- [ ] What changes detected?
- [ ] Which regions changed?
- [ ] Estimated changed area?
- [ ] Boundary differences?
- [ ] Explain comparison results
- [ ] Explain confidence score
- [ ] Summarize parcel analysis
- [ ] Limitations of result?

#### 5C. Grounded Answers
- [ ] Use actual application data only
- [ ] No invented information
- [ ] Clear "unavailable" responses
- [ ] Distinguish findings from explanations

#### 5D. AI Integration
- [ ] Inspect current rule-based assistant
- [ ] Option: External LLM API (configurable, no hardcoded keys)
- [ ] Option: Local model (llama.cpp, ollama)
- [ ] Preserve existing offline mode

#### 5E. Professional Chat UI
- [ ] Conversation history
- [ ] Loading indicators
- [ ] Error handling
- [ ] Suggested questions
- [ ] Light/dark theme

---

### PRIORITY 6: CLOUD STORAGE, SECURITY AND DATA RELIABILITY (Weeks 7-8)

**Objective:** Production-ready storage, database, and security.

#### 6A. S3/R2 Integration Completion
- [ ] Complete storage abstraction (upload, download, read, delete, exists)
- [ ] Local (default), S3, R2 support
- [ ] Environment variable credentials
- [ ] Error handling, retries

#### 6B. Database Reliability
- [ ] Persistent storage configuration
- [ ] Backup strategy (SQLite: vacuum/backup; PostgreSQL: pg_dump)
- [ ] Recovery procedures
- [ ] Migration documentation
- [ ] Production configuration (PostgreSQL recommended)

#### 6C. Security Hardening
- [ ] Authentication review (password policy, session)
- [ ] Authorization (parcel ownership isolation - verify)
- [ ] CSRF protection (verify all forms)
- [ ] JWT/session handling
- [ ] File upload validation (type, size, content)
- [ ] Secret management (.env, no hardcoded)
- [ ] Error information exposure (no stack traces in prod)

#### 6D. Storage Testing
- [ ] Mocked cloud services for unit tests
- [ ] Optional live integration tests (test bucket)
- [ ] Never delete production data in tests

---

### PRIORITY 7: PROFESSIONAL REPORTING AND USER EXPERIENCE (Weeks 8-9)

**Objective:** Professional dashboard, comparison UI, and reports.

#### 7A. Professional Dashboard
- [ ] Total parcels, analyzed parcels, detected changes, boundary alerts, pending reviews, recent activity
- [ ] Real database values
- [ ] Charts (Chart.js)

#### 7B. Image Comparison Interface
- [ ] Layout: old, recent, aligned, difference, highlighted changes
- [ ] Metadata: capture dates, resolution, CRS, alignment method, status
- [ ] Synchronized zoom/pan

#### 7C. Results Visualization
- [ ] Changed/unchanged area, boundary difference, overlap
- [ ] Precision/recall when benchmark exists
- [ ] Confidence with explanation

#### 7D. PDF Report Enhancement
- [ ] All analysis components
- [ ] Evaluation metrics when available
- [ ] Limitations, review info, timestamps

#### 7E. UI/UX Polish
- [ ] Responsive design
- [ ] Consistent layout, professional typography
- [ ] Clear navigation
- [ ] Functional light/dark theme
- [ ] Loading states, error messages
- [ ] Accessible controls

---

## Implementation Order & Dependencies

```
Priority 1 (Benchmark) ──► Priority 3 (Model Comparison)
       │                          │
       ▼                          ▼
Priority 2 (GeoTIFF) ──────► Priority 3 (CRS-aware alignment)
       │
       ▼
Priority 4 (Boundaries) ◄── Uses Priority 2 metrics
       │
       ▼
Priority 5 (Assistant) ◄── Uses Priority 1, 2, 4 data
       │
       ▼
Priority 6 (Storage/Security) ──► Independent, can parallelize
       │
       ▼
Priority 7 (Reporting/UI) ◄── Uses all previous priorities
```

---

## Testing Strategy

After each priority:
1. Run existing unit tests (must pass)
2. Run regression tests (must pass)
3. Add new tests for new functionality
4. Check existing functionality unchanged
5. Inspect logs for errors
6. Document completed work

---

## Documentation Deliverables

Create `GeoSage_Advanced_Improvements/` directory with:
1. Project_Improvement_Summary.md
2. Ground_Truth_Benchmark_Guide.md
3. GeoTIFF_CRS_Guide.md
4. Advanced_AI_Change_Detection.md
5. Boundary_Verification_Documentation.md
6. AI_Assistant_Documentation.md
7. Cloud_Storage_and_Security.md
8. Reporting_and_UI_Improvements.md
9. Testing_and_Validation_Report.md
10. Deployment_and_Production_Guide.md

---

## Final Acceptance Report Template

At completion, provide:
1. Improvements completed
2. Improvements partially completed
3. Improvements not implemented
4. Files created/modified
5. Tests executed/passed/failed
6. Benchmark results (real labeled data if available)
7. Remaining bugs/limitations/security concerns
8. Performance observations
9. Run commands, test commands
10. Recommended next steps

Classification per feature:
- Fully implemented and tested
- Implemented but not fully validated
- Partially implemented
- Requires real-world data
- Not implemented
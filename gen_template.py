# Generate the new survey_analysis.html template
def write_head(f):
    f.write('''{% extends "base.html" %}
{% block title %}Survey Lookup & Change Detection{% endblock %}
{% block page_title %}Survey Lookup & Change Detection{% endblock %}
{% block head %}
<link rel="stylesheet" href="{{ url_for('static', filename='vendor/leaflet/leaflet.css') }}">
<!-- Leaflet.draw CSS -->
<link rel="stylesheet" href="https://unpkg.com/leaflet-draw@1.0.4/dist/leaflet.draw.css">
<style>
  #survey-map { min-height: 420px; border-radius: 12px; }
  .survey-map-shell { background: #111827; border: 1px solid rgba(148,163,184,.18); border-radius: 14px; overflow: hidden; }
  .survey-meta-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: .75rem; }
  .survey-meta-item { border: 1px solid rgba(148,163,184,.16); border-radius: 10px; padding: .75rem; }
  .survey-meta-item span { display: block; color: #94a3b8; font-size: .75rem; text-transform: uppercase; letter-spacing: .04em; }
  .survey-meta-item strong { display: block; margin-top: .2rem; color: #e5e7eb; }
  .survey-preview { min-height: 190px; display: grid; place-items: center; background: rgba(15,23,42,.55); border: 1px dashed rgba(148,163,184,.35); border-radius: 12px; overflow: hidden; }
  .survey-preview img { max-width: 100%; max-height: 240px; object-fit: contain; }
def write_content_start(f):
    f.write('''{% block content %}
<div class="d-flex flex-wrap justify-content-between align-items-start gap-3 mb-4">
  <div>
    <h2 class="h4 mb-1">All-India Survey Lookup & Change Detection</h2>
    <p class="text-muted mb-0">Select a state, district, taluk, and village -- then pick a preloaded Karnataka survey or draw any boundary on the map for custom analysis.</p>
  </div>
</div>

<form id="survey-analysis-form" method="post" action="{{ url_for('surveys.create_and_analyze_survey') }}" enctype="multipart/form-data">
  <input type="hidden" name="csrf_token" value="{{ csrf_token() }}">
  <input type="hidden" name="boundary_geojson" id="boundary_geojson">
  <div class="row g-4">
    <div class="col-xl-7">
      <section class="card-gs h-100">
        <div class="card-header-gs">
          <h5><i class="bi bi-geo-alt"></i> Survey boundary</h5>
        </div>
        <div class="card-body-gs">
          <div class="row g-3 mb-4">
            <div class="col-md-6">
              <label class="form-label" for="state">State / UT <span class="text-danger">*</span></label>
              <select id="state" name="state" class="form-select" required>
                <option value="">Loading states...</option>
              </select>
            </div>
            <div class="col-md-6">
              <label class="form-label" for="district">District <span class="text-danger">*</span></label>
              <select id="district" name="district" class="form-select" required disabled>
                <option value="">Select state first</option>
              </select>
            </div>
            <div class="col-md-6">
              <label class="form-label" for="taluk">Taluk / Sub-district <span class="text-danger">*</span></label>
              <select id="taluk" name="taluk" class="form-select" required disabled>
                <option value="">Select district first</option>
              </select>
            </div>
            <div class="col-md-6">
              <label class="form-label" for="village">Village <span class="text-danger">*</span></label>
              <input type="text" id="village" name="village" class="form-control" placeholder="Enter village name" disabled>
            </div>
          </div>
          <div id="survey-selection" class="mb-3">
            <label class="form-label" for="survey_number">Survey Number <span class="text-danger">*</span></label>
            <div class="input-group">
              <select id="survey_number" name="survey_number" class="form-select" disabled>
                <option value="">Select village first</option>
              </select>
              <span class="input-group-text" id="preloaded-badge" hidden><i class="bi bi-database"></i> Preloaded</span>
            </div>
            <div class="form-text" id="survey-hint">Select a preloaded survey number, or switch to custom mode to enter any survey number.</div>
          </div>
          <div id="custom-survey-fields" class="custom-survey-fields hidden mt-3">
            <h6 class="mb-3"><i class="bi bi-pencil-square"></i> Custom Survey Details</h6>
            <div class="row g-3">
              <div class="col-md-6">
                <label class="form-label" for="custom_survey_number">Survey Number <span class="text-danger">*</span></label>
                <input type="text" id="custom_survey_number" name="survey_number" class="form-control" placeholder="e.g., 125">
              </div>
              <div class="col-md-6">
                <label class="form-label" for="hissa_number">Hissa Number</label>
                <input type="text" id="hissa_number" name="hissa_number" class="form-control" placeholder="e.g., 1, 2A, 3B">
              </div>
              <div class="col-md-12">
                <label class="form-label" for="owner_name">Owner Name</label>
                <input type="text" id="owner_name" name="owner_name" class="form-control" placeholder="Land owner name (optional)">
              </div>
            </div>
          </div>
          <div class="survey-map-shell mb-3 position-relative">
            <div id="survey-map" aria-label="Survey boundary map"></div>
            <div class="position-absolute top-0 end-0 m-2" style="z-index: 1000;">
              <div class="btn-group" role="group">
                <button type="button" class="btn btn-sm btn-outline-light" id="btn-draw-polygon" title="Draw polygon" disabled><i class="bi bi-vector-pen"></i> Draw</button>
                <button type="button" class="btn btn-sm btn-outline-light" id="btn-edit-polygon" title="Edit polygon" disabled hidden><i class="bi bi-pencil"></i> Edit</button>
                <button type="button" class="btn btn-sm btn-outline-light" id="btn-delete-polygon" title="Delete polygon" disabled hidden><i class="bi bi-trash"></i> Delete</button>
              </div>
            </div>
            <div class="position-absolute bottom-0 start-0 m-2" style="z-index: 1000;">
              <div class="badge bg-dark bg-opacity-75 p-2 area-display" id="area-display" hidden>
                <i class="bi bi-rulers"></i> Area: <span id="area-acres">0</span> acres
              </div>
            </div>
          </div>
          <div class="mb-3">
            <label class="form-label">Or upload boundary file (GeoJSON / KML)</label>
            <div class="boundary-upload-area" id="boundary-upload-area">
              <input type="file" id="boundary_file" name="boundary_file" class="d-none" accept=".geojson,.json,.kml">
              <i class="bi bi-cloud-upload fs-1 text-muted"></i>
              <p class="mt-2 mb-0 text-muted">Drag & drop or click to upload a GeoJSON/KML boundary file</p>
              <small class="text-muted">File will replace any drawn polygon</small>
            </div>
          </div
''')
  .survey-legend { color: #94a3b8; font-size: .82rem; }
  .draw-toolbar { z-index: 1000 !important; }
  .leaflet-draw-toolbar { background: #1e293b; border: 1px solid rgba(148,163,184,.18); }
  .leaflet-draw-toolbar a { background-color: #1e293b !important; color: #e5e7eb !important; border: 1px solid rgba(148,163,184,.18) !important; }
  .leaflet-draw-toolbar a:hover { background-color: #334155 !important; }
  .custom-survey-fields { border: 1px solid rgba(148,163,184,.18); border-radius: 10px; padding: 1rem; background: rgba(15,23,42,.55); }
  .custom-survey-fields.hidden { display: none; }
  .preloaded-badge { background: rgba(34,197,94,.15); color: #22c55e; padding: .25rem .5rem; border-radius: 4px; font-size: .75rem; }
  .boundary-upload-area { border: 2px dashed rgba(148,163,184,.35); border-radius: 10px; padding: 1.5rem; text-align: center; cursor: pointer; transition: all .2s; }
  .boundary-upload-area:hover, .boundary-upload-area.dragover { border-color: #22c55e; background: rgba(34,197,94,.05); }
  .boundary-upload-area.dragover { transform: scale(1.01); }
  .area-display { font-family: 'Monospace', monospace; font-size: 1.1rem; font-weight: 600; color: #22c55e; }
</style>
{% endblock %}
''')
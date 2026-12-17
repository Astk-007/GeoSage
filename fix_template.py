import re

with open('templates/analysis/survey_analysis.html', 'r', encoding='utf-8') as f:
    content = f.read()

# New content block - PART 1
NEW_CONTENT_1 = '''{% block content %}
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
'''
# New content block - PART 2
NEW_CONTENT_2 = '''          <div class="mb-3">
            <label class="form-label">Or upload boundary file (GeoJSON / KML)</label>
            <div class="boundary-upload-area" id="boundary-upload-area">
              <input type="file" id="boundary_file" name="boundary_file" class="d-none" accept=".geojson,.json,.kml">
              <i class="bi bi-cloud-upload fs-1 text-muted"></i>
              <p class="mt-2 mb-0 text-muted">Drag & drop or click to upload a GeoJSON/KML boundary file</p>
              <small class="text-muted">File will replace any drawn polygon</small>
            </div>
          </div>
          <div id="survey-metadata" class="survey-meta-grid" hidden>
            <div class="survey-meta-item"><span>Owner</span><strong id="meta-owner">-</strong></div>
            <div class="survey-meta-item"><span>Extent</span><strong id="meta-extent">-</strong></div>
            <div class="survey-meta-item"><span>Hobli</span><strong id="meta-hobli">-</strong></div>
            <div class="survey-meta-item"><span>Hissa</span><strong id="meta-hissa">-</strong></div>
          </div>
          <p class="survey-legend mb-0 mt-3"><i class="bi bi-info-circle"></i> The displayed polygon is a sample boundary for software demonstration, not a legal land record.</p>
        </div>
      </section>
    </div>

    <div class="col-xl-5">
      <section class="card-gs h-100">
        <div class="card-header-gs">
          <h5><i class="bi bi-images"></i> Baseline & current captures</h5>
        </div>
        <div class="card-body-gs">
          <div class="row g-3">
            <div class="col-md-6">
              <label class="form-label" for="old_image">Old Image (Baseline)</label>
              <div id="old-preview" class="survey-preview mb-3">
                <span class="text-muted small">Baseline preview</span>
              </div>
              <input id="old_image" name="old_image" type="file" class="form-control" accept=".jpg,.jpeg,.png,.tif,.tiff" required>
            </div>
            <div class="col-md-6">
              <label class="form-label" for="new_image">New Image (Current)</label>
              <div id="new-preview" class="survey-preview mb-3">
                <span class="text-muted small">Current preview</span>
              </div>
              <input id="new_image" name="new_image" type="file" class="form-control" accept=".jpg,.jpeg,.png,.tif,.tiff" required>
            </div>
          </div>

          <div id="survey-processing-status" class="alert alert-info d-flex align-items-center gap-2 mt-4" role="status" aria-live="polite" hidden>
            <span class="spinner-border spinner-border-sm" aria-hidden="true"></span>
            <span>Running registration, change detection, heatmap, land-use, and priority analysis...</span>
          </div>
          <button id="run-survey-analysis" type="submit" class="btn btn-gs w-100 mt-4" disabled>
            <i class="bi bi-play-fill"></i> Run Change & Boundary Analysis
          </button>
          <p class="small text-muted mt-3 mb-0">Uploads use the same extension, image-content, dimension, and size validation as the standard image workflow.</p>
        </div>
      </section>
    </div>
  </div>
</form>
{% endblock %}
'''
# New scripts block - PART 1
NEW_SCRIPTS_1 = '''{% block scripts %}
<script src="{{ url_for('static', filename='vendor/leaflet/leaflet.js') }}"></script>
<!-- Leaflet.draw JS -->
<script src="https://unpkg.com/leaflet-draw@1.0.4/dist/leaflet.draw.js"></script>
<script>
(() => {
  const optionsUrl = "{{ url_for('surveys.survey_options') }}";
  const lookupUrl = "{{ url_for('surveys.survey_lookup') }}";
  const selects = {
    state: document.getElementById("state"),
    district: document.getElementById("district"),
    taluk: document.getElementById("taluk"),
    village: document.getElementById("village"),
    survey_number: document.getElementById("survey_number"),
  };
  const customFields = {
    survey_number: document.getElementById("custom_survey_number"),
    hissa_number: document.getElementById("hissa_number"),
    owner_name: document.getElementById("owner_name"),
  };
  const customFieldsContainer = document.getElementById("custom-survey-fields");
  const preloadedBadge = document.getElementById("preloaded-badge");
  const surveyHint = document.getElementById("survey-hint");
  const submitBtn = document.getElementById("run-survey-analysis");
  const boundaryGeojsonInput = document.getElementById("boundary_geojson");
  const areaDisplay = document.getElementById("area-display");
  const areaAcresEl = document.getElementById("area-acres");
  const map = L.map("survey-map").setView([20.5937, 78.9629], 5);
  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", { maxZoom: 19, attribution: "&copy; OpenStreetMap contributors" }).addTo(map);
  let surveyLayer = null;
  let drawnItems = new L.FeatureGroup();
  map.addLayer(drawnItems);
  const drawControl = new L.Control.Draw({
    position: 'topleft',
    draw: { polygon: { allowIntersection: false, showArea: true, metric: true, shapeOptions: { color: '#22c55e', weight: 3, fillColor: '#22c55e', fillOpacity: 0.22 } }, polyline: false, rectangle: false, circle: false, marker: false, circlemarker: false },
    edit: { featureGroup: drawnItems, remove: true },
  });
  map.addControl(drawControl);
  const btnDraw = document.getElementById("btn-draw-polygon");
  const btnEdit = document.getElementById("btn-edit-polygon");
  const btnDelete = document.getElementById("btn-delete-polygon");
  function resetSelect(select, placeholder) { select.replaceChildren(new Option(placeholder, "")); select.value = ""; select.disabled = true; }
  function populateSelect(select, values, placeholder) { select.replaceChildren(new Option(placeholder, "")); values.forEach((v) => select.add(new Option(v, v))); select.disabled = values.length === 0; }
  async function fetchJson(url) { const r = await fetch(url, { headers: { "Accept": "application/json" } }); const d = r.headers.get("content-type")?.includes("application/json") ? await r.json() : {}; if (!r.ok) throw new Error(d.error || `Request failed (${r.status}).`); return d; }
  function clearSurvey() { if (surveyLayer) { map.removeLayer(surveyLayer); surveyLayer = null; } drawnItems.clearLayers(); document.getElementById("survey-metadata").hidden = true; areaDisplay.hidden = true; boundaryGeojsonInput.value = ""; }
  function updateSubmitButton() { const hb = boundaryGeojsonInput.value !== ""; const hi = document.getElementById("old_image").files.length > 0 && document.getElementById("new_image").files.length > 0; submitBtn.disabled = !(hb && hi); }
  function calculateAreaAcres(layer) { if (!layer) return 0; const ll = layer.getLatLngs ? layer.getLatLngs()[0] : layer.getLatLngs(); if (!ll || ll.length < 3) return 0; let a = 0; for (let i = 0, j = ll.length - 1; i < ll.length; j = i++) { const p1 = ll[i], p2 = ll[j]; a += (p2.lng - p1.lng) * (2 + Math.sin(p1.lat * Math.PI / 180) + Math.sin(p2.lat * Math.PI / 180)); } a = Math.abs(a * 6378137 * 6378137 / 2); return a / 4046.86; }
  function updateAreaDisplay(layer) { const ac = calculateAreaAcres(layer); if (ac > 0) { areaAcresEl.textContent = ac.toFixed(2); areaDisplay.hidden = false; } else { areaDisplay.hidden = true; } if (layer && layer.toGeoJSON) boundaryGeojsonInput.value = JSON.stringify(layer.toGeoJSON().geometry); updateSubmitButton(); }
  map.on(L.Draw.Event.CREATED, (e) => { drawnItems.clearLayers(); drawnItems.addLayer(e.layer); updateAreaDisplay(e.layer); btnDraw.hidden = true; btnEdit.hidden = false; btnDelete.hidden = false; customFieldsContainer.hidden = false; preloadedBadge.hidden = true; selects.survey_number.disabled = true; selects.survey_number.value = ""; surveyHint.textContent = "Custom mode: Draw a polygon or upload a boundary file. Enter survey details below."; });
  map.on(L.Draw.Event.EDITED, (e) => { e.layers.eachLayer(updateAreaDisplay); });
  map.on(L.Draw.Event.DELETED, () => { clearSurvey(); btnDraw.hidden = false; btnEdit.hidden = true; btnDelete.hidden = true; customFieldsContainer.hidden = true; preloadedBadge.hidden = false; selects.survey_number.disabled = false; surveyHint.textContent = "Select a preloaded survey number, or switch to custom mode to enter any survey number."; });
  btnDraw.addEventListener("click", () => { drawControl._toolbars.draw._modes.polygon.handler.enable(); btnDraw.hidden = true; btnEdit.hidden = false; btnDelete.hidden = false; });
  btnEdit.addEventListener("click", () => { drawControl._toolbars.edit._modes.edit.handler.enable(); });
  btnDelete.addEventListener("click", () => { drawControl._toolbars.edit._modes.remove.handler.enable(); });
'''
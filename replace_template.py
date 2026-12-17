# This script replaces the survey_analysis.html template with the new version
new_template = '''{% extends "base.html" %}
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
'''
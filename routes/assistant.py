"""Offline retrieval-based assistant for stored analysis results."""
import json
import logging

from flask import Blueprint, jsonify, render_template, request
from flask_login import current_user, login_required

from database.db import db
from database.models import AnalysisResult, LandParcel, LandUseObservation
from modules.assistant import answer_question
from routes.helpers import latest_review_records, scope_parcels

assistant_bp = Blueprint("assistant", __name__, url_prefix="/assistant")
logger = logging.getLogger(__name__)


@assistant_bp.route("/")
@login_required
def index():
    parcel_ids = [parcel.id for parcel in
                  scope_parcels(db.session.query(LandParcel)).all()]
    analyses = (db.session.query(AnalysisResult)
                .filter(AnalysisResult.parcel_id.in_(parcel_ids)
                        if parcel_ids else db.false())
                .order_by(AnalysisResult.analysis_date.desc()).all())
    return render_template("assistant/index.html", analyses=analyses)


@assistant_bp.route("/ask", methods=["POST"])
@login_required
def ask():
    analysis_id = request.form.get("analysis_id", type=int)
    question = (request.form.get("question") or "").strip()
    if not analysis_id:
        return jsonify(error="Please select an analysis."), 400
    if not question:
        return jsonify(error="Enter a question about this analysis."), 400

    analysis = db.session.get(AnalysisResult, analysis_id)
    if analysis is None:
        return jsonify(error="The selected analysis does not exist."), 404
    if analysis.parcel.user_id != current_user.id and current_user.role != "admin":
        return jsonify(error="You do not have access to this analysis."), 403

    try:
        metadata = json.loads(analysis.processing_metadata or "{}")
        boundary_summary = json.loads(analysis.boundary_summary or "null")
    except json.JSONDecodeError:
        logger.exception("Invalid stored JSON for analysis %s", analysis.id)
        return jsonify(
            error="Stored analysis data is invalid. Please contact support."
        ), 500

    review = latest_review_records([analysis.id]).get(analysis.id)
    landuse = (db.session.query(LandUseObservation)
               .filter_by(analysis_id=analysis.id).all())
    regions = [{
        "index": index,
        "pixel_area": region.pixel_area,
        "mean_intensity": region.mean_intensity,
        "priority": region.priority,
        "explanation": region.explanation,
    } for index, region in enumerate(analysis.regions, start=1)]

    record = {
        "analysis_id": analysis.id,
        "change_percentage": analysis.change_percentage,
        "review_status": review.review_status if review else None,
        "regions": regions,
        "changed_pixels": metadata.get("change", {}).get("changed_pixels"),
        "valid_pixels": metadata.get("change", {}).get("valid_pixels"),
        "processing_status": metadata.get("status"),
        "processing_error": metadata.get("error"),
        "boundary_summary": boundary_summary,
        "landuse": {
            "transitions": [{
                "label": observation.category,
                "old": observation.old_proportion,
                "new": observation.new_proportion,
                "delta": observation.delta_proportion,
            } for observation in landuse]
        },
        "priority": {"label": analysis.review_priority},
    }
    return jsonify(answer=answer_question(record, question))

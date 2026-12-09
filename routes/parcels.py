"""
Land parcel management: create / view / edit / delete / search, image
history, and permission-checked media serving.

Media files are stored under uploads/ which is NOT a static folder.
Every /media/... request re-checks ownership in the database before the
file is sent, so one user can never read another user's imagery by
guessing URLs.
"""
import json
import mimetypes
from datetime import date
from io import BytesIO
from pathlib import Path

from flask import (Blueprint, abort, current_app, flash, jsonify, redirect,
                   render_template, request, send_file, url_for)
from flask_login import current_user, login_required
from sqlalchemy import or_

from database.db import db
from database.models import (AnalysisResult, BoundaryRecord, LandImage,
                             LandParcel)
from routes.helpers import get_parcel_or_denied, scope_parcels
from routes.uploads import (UploadError, describe_image, generate_stored_name,
                            validate_image)
from modules.storage import StorageError

parcels_bp = Blueprint("parcels", __name__, url_prefix="/parcels")
media_bp = Blueprint("media", __name__)

IMAGE_TYPE_LABELS = {"old": "Previous", "recent": "Recent", "extra": "Additional"}


def _parse_coordinates(form):
    """Parse optional lat/lon. Missing values are fine; invalid ones are not."""
    lat_raw = (form.get("latitude") or "").strip()
    lon_raw = (form.get("longitude") or "").strip()
    if not lat_raw and not lon_raw:
        return None, None
    if not lat_raw or not lon_raw:
        raise ValueError("Please provide both latitude and longitude (or leave both empty).")
    try:
        lat, lon = float(lat_raw), float(lon_raw)
    except ValueError:
        raise ValueError("Latitude and longitude must be decimal numbers.")
    if not (-90 <= lat <= 90) or not (-180 <= lon <= 180):
        raise ValueError("Coordinates out of range (lat -90..90, lon -180..180).")
    return lat, lon


def _parcel_from_form(parcel=None):
    """Build/update a LandParcel from submitted form data."""
    name = (request.form.get("parcel_name") or "").strip()
    if len(name) < 2:
        raise ValueError("Please give the parcel a name (min. 2 characters).")
    lat, lon = _parse_coordinates(request.form)
    crs = (request.form.get("coordinate_reference_system") or "").strip() or None

    if parcel is None:
        parcel = LandParcel(
            owner=current_user, parcel_name=name, location=request.form.get("location"),
            latitude=lat, longitude=lon, coordinate_reference_system=crs,
        )
    else:
        parcel.parcel_name = name
        parcel.location = request.form.get("location")
        parcel.latitude = lat
        parcel.longitude = lon
        parcel.coordinate_reference_system = crs
    return parcel


@parcels_bp.route("/")
@login_required
def list_parcels():
    q = (request.args.get("q") or "").strip()
    query = scope_parcels(db.session.query(LandParcel))
    if q:
        like = f"%{q}%"
        query = query.filter(or_(LandParcel.parcel_name.ilike(like),
                                 LandParcel.location.ilike(like)))
    parcels = query.order_by(LandParcel.created_at.desc()).all()
    return render_template("parcels/list.html", parcels=parcels, q=q)


@parcels_bp.route("/new", methods=["GET", "POST"])
@login_required
def create_parcel():
    if request.method == "POST":
        try:
            parcel = _parcel_from_form()
            db.session.add(parcel)
            db.session.commit()
            flash(f"Parcel '{parcel.parcel_name}' created.", "success")
            return redirect(url_for("parcels.parcel_detail", parcel_id=parcel.id))
        except ValueError as exc:
            flash(str(exc), "danger")
    return render_template("parcels/form.html", parcel=None)


@parcels_bp.route("/<int:parcel_id>")
@login_required
def parcel_detail(parcel_id):
    parcel = get_parcel_or_denied(parcel_id)
    images = sorted(parcel.images, key=lambda i: (i.image_date or date.max, i.id))
    image_entries = []
    for image in images:
        try:
            metadata = json.loads(image.image_metadata or "{}")
        except json.JSONDecodeError:
            current_app.logger.warning("Invalid image metadata for image %s", image.id)
            metadata = {}
        image_entries.append({"image": image, "metadata": metadata})
    return render_template("parcels/detail.html", parcel=parcel,
                           image_entries=image_entries)


@parcels_bp.route("/<int:parcel_id>/edit", methods=["GET", "POST"])
@login_required
def edit_parcel(parcel_id):
    parcel = get_parcel_or_denied(parcel_id)
    if request.method == "POST":
        try:
            _parcel_from_form(parcel)
            db.session.commit()
            flash("Parcel updated.", "success")
            return redirect(url_for("parcels.parcel_detail", parcel_id=parcel.id))
        except ValueError as exc:
            flash(str(exc), "danger")
    return render_template("parcels/form.html", parcel=parcel)


@parcels_bp.route("/<int:parcel_id>/delete", methods=["POST"])
@login_required
def delete_parcel(parcel_id):
    parcel = get_parcel_or_denied(parcel_id)
    name = parcel.parcel_name
    storage = current_app.extensions["geosage_storage"]
    keys = [image.image_path for image in parcel.images]
    keys.extend(record.boundary_file for record in parcel.boundaries
                if record.boundary_file)
    for analysis in parcel.analyses:
        try:
            keys.extend(json.loads(analysis.artifacts or "{}").values())
        except (json.JSONDecodeError, AttributeError):
            current_app.logger.warning(
                "Invalid artifact metadata while deleting analysis %s", analysis.id)
    for key in keys:
        if key:
            storage.delete(key)
    db.session.delete(parcel)  # cascades to images, analyses, regions, reviews
    db.session.commit()
    flash(f"Parcel '{name}' and all its records were deleted.", "info")
    return redirect(url_for("parcels.list_parcels"))


@parcels_bp.route("/<int:parcel_id>/images", methods=["GET", "POST"])
@login_required
def add_image(parcel_id):
    """Attach an additional image to a parcel (historical monitoring)."""
    parcel = get_parcel_or_denied(parcel_id)
    if request.method == "GET":
        return render_template("parcels/images.html", parcel=parcel,
                               image_types=IMAGE_TYPE_LABELS)

    file = request.files.get("image")
    image_type = request.form.get("image_type") or "extra"
    if image_type not in IMAGE_TYPE_LABELS:
        image_type = "extra"
    if file is None or file.filename == "":
        flash("Please choose an image file.", "danger")
        return redirect(url_for("parcels.parcel_detail", parcel_id=parcel.id))
    try:
        data = file.read()
        validate_image(data, file.filename,
                       current_app.config["ALLOWED_IMAGE_EXTENSIONS"])
        ext = file.filename.rsplit(".", 1)[-1].lower()
        subfolder = "recent_images" if image_type == "recent" else "old_images"
        storage_key = f"uploads/{subfolder}/{generate_stored_name(ext)}"
        current_app.extensions["geosage_storage"].save_bytes(storage_key, data)
        image = LandImage(
            parcel=parcel, image_type=image_type,
            image_path=storage_key,
            image_metadata=describe_image(data),
        )
        date_raw = (request.form.get("image_date") or "").strip()
        if date_raw:
            try:
                image.image_date = date.fromisoformat(date_raw)
            except ValueError:
                flash("Capture date ignored (expected YYYY-MM-DD).", "warning")
        db.session.add(image)
        db.session.commit()
        flash("Image added to parcel history.", "success")
    except UploadError as exc:
        flash(str(exc), "danger")
    except StorageError:
        current_app.logger.exception("Image upload failed for parcel %s", parcel.id)
        flash("The image could not be saved to configured storage. Please try again.",
              "danger")
    return redirect(url_for("parcels.parcel_detail", parcel_id=parcel.id))


# ---------------------------------------------------------------------------
# Permission-checked media serving
# ---------------------------------------------------------------------------

def _send_stored_file(key):
    """Retrieve a database-authorized file through the configured backend."""
    try:
        data = current_app.extensions["geosage_storage"].read_bytes(key)
    except FileNotFoundError:
        abort(404)
    except StorageError:
        current_app.logger.exception("Stored file retrieval failed for key %s", key)
        abort(503, description="Stored file is temporarily unavailable.")
    return send_file(
        BytesIO(data),
        mimetype=mimetypes.guess_type(key)[0] or "application/octet-stream",
        download_name=Path(key).name,
    )


@media_bp.route("/media/file/<path:key>")
@login_required
def serve_storage_key(key):
    """Serve a storage URL only when its key belongs to the current user."""
    image = db.session.query(LandImage).filter_by(image_path=key).first()
    if image:
        if image.parcel.user_id != current_user.id and current_user.role != "admin":
            abort(403)
        return _send_stored_file(key)

    boundary = db.session.query(BoundaryRecord).filter_by(boundary_file=key).first()
    if boundary:
        if (boundary.parcel.user_id != current_user.id
                and current_user.role != "admin"):
            abort(403)
        return _send_stored_file(key)

    analyses = (db.session.query(AnalysisResult)
                .join(LandParcel, AnalysisResult.parcel_id == LandParcel.id))
    if current_user.role != "admin":
        analyses = analyses.filter(LandParcel.user_id == current_user.id)
    for analysis in analyses.all():
        try:
            artifacts = json.loads(analysis.artifacts or "{}")
        except json.JSONDecodeError:
            current_app.logger.warning(
                "Invalid artifact metadata for analysis %s", analysis.id)
            continue
        if key in artifacts.values():
            return _send_stored_file(key)
    abort(404)


@media_bp.route("/media/image/<int:image_id>")
@login_required
def serve_image(image_id):
    image = db.session.get(LandImage, image_id)
    if image is None:
        abort(404)
    if image.parcel.user_id != current_user.id and current_user.role != "admin":
        abort(403)
    return _send_stored_file(image.image_path)


@media_bp.route("/media/boundary/<int:boundary_id>")
@login_required
def serve_boundary(boundary_id):
    record = db.session.get(BoundaryRecord, boundary_id)
    if record is None:
        abort(404)
    if record.parcel.user_id != current_user.id and current_user.role != "admin":
        abort(403)
    return _send_stored_file(record.boundary_file)


@media_bp.route("/media/artifact/<int:analysis_id>/<key>")
@login_required
def serve_artifact(analysis_id, key):
    """Serve a generated output (heatmap, mask, ...) for an owned analysis."""
    from routes.helpers import get_analysis_or_denied
    analysis = get_analysis_or_denied(analysis_id)
    try:
        artifacts = json.loads(analysis.artifacts or "{}")
    except json.JSONDecodeError:
        current_app.logger.warning("Invalid artifact metadata for analysis %s",
                                   analysis.id)
        artifacts = {}
    rel_path = artifacts.get(key)
    if not rel_path:
        abort(404)
    return _send_stored_file(rel_path)

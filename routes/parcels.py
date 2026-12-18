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
import logging
from datetime import date
from functools import lru_cache
from io import BytesIO
from pathlib import Path

from flask import (Blueprint, abort, current_app, flash, jsonify, redirect,
                   render_template, request, send_file, url_for)
from flask_login import current_user, login_required
from sqlalchemy import or_

from database.db import db
from database.models import (AnalysisResult, BoundaryRecord, LandImage,
                             LandParcel)
from config import BASE_DIR
from routes.helpers import get_parcel_or_denied, scope_parcels
from routes.uploads import (UploadError, describe_image, generate_stored_name,
                            validate_image)
from modules.storage import StorageError

parcels_bp = Blueprint("parcels", __name__, url_prefix="/parcels")
media_bp = Blueprint("media", __name__)
surveys_bp = Blueprint("surveys", __name__)

IMAGE_TYPE_LABELS = {"old": "Previous", "recent": "Recent", "extra": "Additional"}
SURVEY_DATA_PATH = BASE_DIR / "sample_data" / "karnataka_surveys.geojson"
INDIA_LOCATIONS_PATH = BASE_DIR / "sample_data" / "india_locations.json"
LOGGER = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def _load_survey_features():
    """Load and validate the local Karnataka survey dataset."""
    with SURVEY_DATA_PATH.open("r", encoding="utf-8") as source:
        collection = json.load(source)
    if collection.get("type") != "FeatureCollection":
        raise ValueError("Survey dataset is not a GeoJSON FeatureCollection.")
    features = collection.get("features")
    if not isinstance(features, list):
        raise ValueError("Survey dataset features are invalid.")
    for feature in features:
        if feature.get("type") != "Feature" or feature.get("geometry", {}).get(
                "type") != "Polygon":
            raise ValueError("Survey dataset contains a non-polygon feature.")
    return features


def _survey_property(feature, name):
    return str(feature.get("properties", {}).get(name, "")).strip()


@lru_cache(maxsize=1)
def _load_india_locations():
    """Load the all-India state/district/taluk hierarchy."""
    with INDIA_LOCATIONS_PATH.open("r", encoding="utf-8") as source:
        data = json.load(source)
    if not isinstance(data, dict):
        raise ValueError("India locations dataset is invalid.")
    return data


def _matching_survey_feature(district, taluk, village, survey_number):
    """Return an exact survey feature, or None when no match exists."""
    for feature in _load_survey_features():
        properties = feature.get("properties", {})
        if (
            str(properties.get("district", "")).strip() == district
            and str(properties.get("taluk", "")).strip() == taluk
            and str(properties.get("village", "")).strip() == village
            and str(properties.get("survey_number", "")).strip() == survey_number
        ):
            return feature
    return None


def _survey_parcel(feature):
    """Create or fetch the owner's parcel represented by this survey."""
    properties = feature["properties"]
    parcel_name = (
        f"Survey {properties['survey_number']} - {properties['village']}"
    )
    parcel = (db.session.query(LandParcel)
              .filter_by(user_id=current_user.id, parcel_name=parcel_name)
              .first())
    if parcel:
        return parcel

    ring = feature["geometry"]["coordinates"][0]
    longitude = sum(point[0] for point in ring) / len(ring)
    latitude = sum(point[1] for point in ring) / len(ring)
    parcel = LandParcel(
        owner=current_user,
        parcel_name=parcel_name,
        location=", ".join([
            properties["district"], properties["taluk"], properties["village"]
        ]),
        latitude=latitude,
        longitude=longitude,
        coordinate_reference_system="EPSG:4326",
    )
    db.session.add(parcel)
    db.session.flush()
    return parcel


def _survey_boundary(parcel, feature):
    """Create or fetch the survey polygon attached to the parcel."""
    properties = feature["properties"]
    label = (
        f"{properties['district']} / {properties['taluk']} / "
        f"{properties['village']} / Survey {properties['survey_number']}"
    )
    record = (db.session.query(BoundaryRecord)
              .filter_by(parcel_id=parcel.id, source="survey", label=label)
              .first())
    if record:
        return record

    record = BoundaryRecord(
        parcel=parcel,
        boundary_file=None,
        geometry_type="Polygon",
        coordinate_reference_system="EPSG:4326",
        source="survey",
        space="geographic",
        geometry_json=json.dumps(feature["geometry"]["coordinates"][0]),
        label=label,
    )
    db.session.add(record)
    db.session.flush()
    return record


@surveys_bp.route("/api/surveys/options")
@login_required
def survey_options():
    """
    Return cascading options from the all-India locations dataset,
    plus preloaded Karnataka survey numbers when applicable.
    Query params: state, district, taluk, village
    """
    state = (request.args.get("state") or "").strip()
    district = (request.args.get("district") or "").strip()
    taluk = (request.args.get("taluk") or "").strip()
    village = (request.args.get("village") or "").strip()

    india_data = _load_india_locations()

    # States list (always returned)
    states = sorted(india_data.keys())

    # Districts for selected state
    districts = []
    if state and state in india_data:
        districts = sorted(india_data[state].get("districts", {}).keys())

    # Taluks for selected state+district
    taluks = []
    if state and district and state in india_data:
        taluks = sorted(india_data[state].get("districts", {}).get(district, []))

    # Preloaded survey numbers from karnataka_surveys.geojson (only for Karnataka)
    survey_numbers = []
    preloaded_available = False
    if state == "Karnataka" and district and taluk:
        features = _load_survey_features()
        survey_numbers = sorted({
            _survey_property(feature, "survey_number") for feature in features
            if (_survey_property(feature, "district") == district
                and _survey_property(feature, "taluk") == taluk
                and (not village or _survey_property(feature, "village") == village))
        })
        preloaded_available = len(survey_numbers) > 0

    return jsonify(
        states=states,
        districts=districts,
        taluks=taluks,
        survey_numbers=survey_numbers,
        preloaded_available=preloaded_available,
    )


@surveys_bp.route("/api/surveys/lookup")
@login_required
def survey_lookup():
    """Look up one survey feature by its cascading identifiers."""
    district = (request.args.get("district") or "").strip()
    taluk = (request.args.get("taluk") or "").strip()
    village = (request.args.get("village") or "").strip()
    survey_number = (request.args.get("survey_number") or "").strip()
    if not all((district, taluk, village, survey_number)):
        return jsonify(error="district, taluk, village and survey_number are required."), 400
    feature = _matching_survey_feature(
        district, taluk, village, survey_number)
    if feature is None:
        return jsonify(error="Survey not found."), 404
    return jsonify(feature=feature)


@surveys_bp.route("/api/surveys/parse-boundary", methods=["POST"])
@login_required
def parse_survey_boundary():
    """Parse an uploaded GeoJSON or KML boundary into canonical GeoJSON."""
    file_input = request.files.get("boundary_file")
    if file_input is None or not file_input.filename:
        return jsonify(error="Choose a GeoJSON or KML boundary file."), 400

    filename = file_input.filename
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in {"geojson", "json", "kml"}:
        return jsonify(error="Boundary must be a .geojson, .json or .kml file."), 400

    data = file_input.read()
    if len(data) > 8 * 1024 * 1024:
        return jsonify(error="Boundary file is larger than the 8 MB limit."), 400
    try:
        text = data.decode("utf-8")
        from modules.boundaries import parse_geojson, parse_kml, BoundaryError
        if ext == "kml":
            result = parse_kml(text)
            polygons = result[0]
        else:
            result = parse_geojson(text)
            polygons = result[0]
        if not polygons:
            raise BoundaryError("No valid polygon found in the boundary file.")

        from shapely.geometry import MultiPolygon, mapping
        geometry = (mapping(polygons[0]) if len(polygons) == 1
                    else mapping(MultiPolygon(polygons)))
        return jsonify(
            geometry=geometry,
            polygon_count=len(polygons),
            crs="EPSG:4326",
        )
    except UnicodeDecodeError:
        return jsonify(error="Boundary file must be UTF-8 encoded."), 400
    except Exception as exc:
        LOGGER.warning("Boundary parser rejected %s: %s", filename, exc)
        if hasattr(exc, "args") and exc.args:
            message = str(exc)
        else:
            message = "Could not parse the boundary geometry."
        return jsonify(error=message), 400


@surveys_bp.route("/api/surveys/area", methods=["POST"])
@login_required
def calculate_survey_area():
    """Return authoritative projected area values for a WGS84 geometry."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify(error="GeoJSON geometry is required."), 400
    geometry = payload.get("geometry")
    if not isinstance(geometry, dict):
        return jsonify(error="GeoJSON geometry is required."), 400
    try:
        from modules.boundaries import parse_geojson, projected_metrics
        import json
        from shapely.geometry import mapping
        polygons, _ = parse_geojson(json.dumps(geometry))
        if not polygons:
            return jsonify(error="No valid polygon found."), 400
        area_m2 = 0.0
        perimeter_m = 0.0
        epsg = None
        for polygon in polygons:
            polygon_area, polygon_perimeter, polygon_epsg = projected_metrics(polygon)
            area_m2 += polygon_area
            perimeter_m += polygon_perimeter
            epsg = polygon_epsg
        return jsonify(
            area_m2=round(float(area_m2), 3),
            perimeter_m=round(float(perimeter_m), 3),
            hectares=round(float(area_m2 / 10000.0), 6),
            acres=round(float(area_m2 / 4046.8564224), 6),
            projected_epsg=epsg,
            authoritative=True,
        )
    except Exception as exc:
        return jsonify(error=str(exc)), 400


@surveys_bp.route("/api/surveys/create-and-analyze", methods=["POST"])
@login_required
def create_and_analyze_survey():
    """
    Create survey records, save images, and run the shared analysis pipeline.

    Supports two modes:
    1. Preloaded survey: state=Karnataka + district + taluk + village + survey_number
       (looks up polygon from karnataka_surveys.geojson)
    2. Custom survey: state + district + taluk + village + survey_number +
       hissa_number + owner_name + boundary_geojson (drawn/uploaded polygon)
    """
    state = (request.form.get("state") or "").strip()
    district = (request.form.get("district") or "").strip()
    taluk = (request.form.get("taluk") or "").strip()
    village = (request.form.get("village") or "").strip()
    survey_number = (request.form.get("survey_number") or "").strip()
    hissa_number = (request.form.get("hissa_number") or "").strip()
    owner_name = (request.form.get("owner_name") or "").strip()
    boundary_geojson = (request.form.get("boundary_geojson") or "").strip()
    old_file = request.files.get("old_image")
    new_file = request.files.get("new_image")

    if (old_file is None or not old_file.filename
            or new_file is None or not new_file.filename):
        flash("Both a baseline and current image are required.", "danger")
        return redirect(url_for("analysis.survey_analysis"))

    # Try preloaded survey lookup first (Karnataka only)
    feature = None
    is_custom = False
    if state == "Karnataka" and district and taluk and village and survey_number:
        feature = _matching_survey_feature(
            district, taluk, village, survey_number)

    # If no preloaded feature, expect custom survey with boundary_geojson
    if feature is None:
        if not all((state, district, taluk, village, survey_number, boundary_geojson)):
            flash(
                "Please select a preloaded survey or provide all custom fields "
                "(state, district, taluk, village, survey number, and draw/upload a boundary).",
                "danger")
            return redirect(url_for("analysis.survey_analysis"))
        # Validate the custom GeoJSON boundary
        try:
            from modules.boundaries import parse_geojson, BoundaryError
            polygons, crs_name = parse_geojson(boundary_geojson)
            if not polygons:
                raise BoundaryError("No valid polygon found in the provided GeoJSON.")
            from shapely.geometry import MultiPolygon, mapping
            if len(polygons) == 1:
                custom_geometry = mapping(polygons[0])
            else:
                custom_geometry = mapping(MultiPolygon(polygons))
            custom_polygon = polygons[0]
            boundary_geometry = custom_geometry
        except BoundaryError as exc:
            flash(f"Invalid boundary: {exc}", "danger")
            return redirect(url_for("analysis.survey_analysis"))
        except Exception as exc:
            current_app.logger.exception("Failed to parse custom boundary GeoJSON")
            flash("Could not parse the boundary geometry. Please try again.", "danger")
            return redirect(url_for("analysis.survey_analysis"))
        is_custom = True

    try:
        from routes.analysis import _execute_analysis, _store_uploaded_image

        db.session.begin_nested()

        if is_custom:
            parcel_name = f"Survey {survey_number} - {village}"
            parcel = (db.session.query(LandParcel)
                      .filter_by(user_id=current_user.id, parcel_name=parcel_name)
                      .first())
            if not parcel:
                from shapely.geometry import shape
                poly = shape(boundary_geometry)
                centroid = poly.centroid
                longitude, latitude = centroid.x, centroid.y

                parcel = LandParcel(
                    owner=current_user,
                    parcel_name=parcel_name,
                    location=", ".join([district, taluk, village]),
                    latitude=latitude,
                    longitude=longitude,
                    coordinate_reference_system="EPSG:4326",
                )
                db.session.add(parcel)
                db.session.flush()

            label = f"{district} / {taluk} / {village} / Survey {survey_number}"
            record = BoundaryRecord(
                parcel=parcel,
                boundary_file=None,
                geometry_type=boundary_geometry["type"],
                coordinate_reference_system=crs_name or "EPSG:4326",
                source="survey",
                space="geographic",
                geometry_json=(json.dumps(boundary_geometry["coordinates"][0])
                               if boundary_geometry["type"] == "Polygon"
                               else json.dumps(boundary_geometry)),
                label=label,
            )
            db.session.add(record)
            db.session.flush()
        else:
            parcel = _survey_parcel(feature)
            _survey_boundary(parcel, feature)

        old_image_id = _store_uploaded_image(
            parcel, old_file, "old", "")
        new_image_id = _store_uploaded_image(
            parcel, new_file, "recent", "")
        analysis = AnalysisResult(
            parcel=parcel,
            old_image_id=old_image_id,
            new_image_id=new_image_id,
            processing_method="ORB registration + difference change detection",
        )
        db.session.add(analysis)
        db.session.commit()
    except UploadError as exc:
        db.session.rollback()
        flash(str(exc), "danger")
        return redirect(url_for("analysis.survey_analysis"))
    except StorageError:
        db.session.rollback()
        current_app.logger.exception(
            "Survey upload failed for %s / %s", village, survey_number)
        flash("The image could not be saved to configured storage. Please try again.",
              "danger")
        return redirect(url_for("analysis.survey_analysis"))

    status = _execute_analysis(analysis, parcel)
    if status == "ok":
        flash("Survey change analysis complete.", "success")
    elif status == "processing_error":
        flash("Image comparison failed. See the analysis details for the error.",
              "danger")
    else:
        flash("Analysis recorded with limitations - see the details.", "warning")
    return redirect(url_for(
        "analysis.analysis_detail", analysis_id=analysis.id))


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

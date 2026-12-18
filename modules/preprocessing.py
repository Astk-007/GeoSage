"""
GeoSage - Image preprocessing (Stage 3.1).

Pure NumPy/OpenCV helpers with no Flask dependency so the algorithms can
be unit-tested and reused independently of the web application.

Responsibilities:
- decode image bytes safely (Unicode-safe on Windows paths),
- dimension validation,
- downscaling for memory-efficient analysis,
- grayscale conversion and contrast normalization,
- a simple image-quality assessment (blur / brightness / contrast) whose
  values feed the review-priority engine and explanations.
- GeoTIFF metadata extraction and CRS-aware processing (Priority 2)
"""
import cv2
import numpy as np
import logging
from dataclasses import dataclass
from typing import Optional, Tuple, Dict, Any

try:
    import rasterio
    from rasterio.crs import CRS
    from rasterio.transform import Affine
    from rasterio.enums import Resampling
    from rasterio.warp import reproject, calculate_default_transform
    RASTERIO_AVAILABLE = True
except ImportError:
    RASTERIO_AVAILABLE = False
    rasterio = None
    CRS = None
    Affine = None
    Resampling = None
    reproject = None
    calculate_default_transform = None

from routes.uploads import MIN_DIMENSION

logger = logging.getLogger(__name__)


class ImageError(Exception):
    """Raised when an image cannot be decoded or is unusable."""


@dataclass
class GeoTiffMetadata:
    """Geospatial metadata extracted from a GeoTIFF file."""
    crs: Optional[str]
    transform: Optional[Affine]
    width: int
    height: int
    resolution_x: Optional[float]
    resolution_y: Optional[float]
    nodata: Optional[float]
    bounds: Optional[Tuple[float, float, float, float]]
    tags: Dict[str, Any]
    is_georeferenced: bool


def decode_bytes(data):
    """Decode raw image bytes to a BGR ndarray (raises ImageError on failure)."""
    if not data:
        raise ImageError("No image data supplied.")
    array = np.frombuffer(data, dtype=np.uint8)
    image = cv2.imdecode(array, cv2.IMREAD_COLOR)
    if image is None:
        raise ImageError("The image could not be decoded.")
    return image


def load_stored(path):
    """Load an image from a project-relative stored path."""
    try:
        with open(path, "rb") as handle:
            return decode_bytes(handle.read())
    except FileNotFoundError as exc:
        raise ImageError(f"Image file missing on disk: {path}") from exc


def validate_dimensions(image, min_dimension=MIN_DIMENSION):
    """Reject images below the useful-analysis size."""
    height, width = image.shape[:2]
    if height < min_dimension or width < min_dimension:
        raise ImageError(
            f"Image too small for analysis ({width}x{height}); minimum is "
            f"{min_dimension}x{min_dimension}."
        )
    return width, height


def downscale(image, max_width):
    """Resize so width <= max_width, keeping the aspect ratio."""
    height, width = image.shape[:2]
    if width <= max_width:
        return image
    scale = max_width / width
    new_size = (max_width, max(1, int(round(height * scale))))
    return cv2.resize(image, new_size, interpolation=cv2.INTER_AREA)


def to_grayscale(image):
    """BGR -> single-channel grayscale."""
    if image.ndim == 2:
        return image
    return cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)


def normalize_contrast(gray):
    """CLAHE contrast normalization."""
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    return clahe.apply(gray)


def assess_quality(gray):
    """Return basic quality indicators for one grayscale image."""
    blur_score = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    brightness = float(np.mean(gray))
    contrast = float(np.std(gray))
    return {
        "blur_score": round(blur_score, 2),
        "brightness": round(brightness, 2),
        "contrast": round(contrast, 2),
    }


# --- GeoTIFF / CRS-aware functions (Priority 2) ---




def load_geotiff_with_metadata(path: str):
    """Load a GeoTIFF file and extract geospatial metadata."""
    if RASTERIO_AVAILABLE:
        try:
            with rasterio.open(path) as src:
                if src.count >= 3:
                    bands = src.read([1, 2, 3]) if src.count >= 3 else src.read()
                    if bands.shape[0] == 3:
                        image = np.moveaxis(bands, 0, -1)
                        image = cv2.cvtColor(image, cv2.COLOR_RGB2BGR)
                    else:
                        image = bands[0] if bands.ndim == 3 else bands
                        image = cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
                else:
                    image = src.read(1)
                    image = cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)

                crs_str = None
                if src.crs:
                    crs_str = src.crs.to_string()

                transform = src.transform
                resolution_x = abs(transform.a) if transform else None
                resolution_y = abs(transform.e) if transform else None

                bounds = src.bounds if src.bounds else None

                metadata = GeoTiffMetadata(
                    crs=crs_str,
                    transform=transform,
                    width=src.width,
                    height=src.height,
                    resolution_x=resolution_x,
                    resolution_y=resolution_y,
                    nodata=src.nodata,
                    bounds=(bounds.left, bounds.bottom, bounds.right, bounds.top) if bounds else None,
                    tags=dict(src.tags()),
                    is_georeferenced=crs_str is not None and transform is not None
                )
                return image, metadata
        except rasterio.errors.RasterioIOError as exc:
            logger.warning("Rasterio could not open TIFF %s: %s", path, exc)
            raise ImageError(
                "The TIFF file could not be decoded or is not a valid GeoTIFF.")
        except (ValueError, TypeError, cv2.error) as exc:
            logger.warning("Rasterio TIFF metadata/image decoding failed for %s: %s",
                           path, exc)
            raise ImageError(
                "The TIFF file is invalid or has unsupported image dimensions.")

    # Fallback: OpenCV (no geospatial metadata)
    image = load_stored(path)
    metadata = GeoTiffMetadata(
        crs=None,
        transform=None,
        width=image.shape[1],
        height=image.shape[0],
        resolution_x=None,
        resolution_y=None,
        nodata=None,
        bounds=None,
        tags={},
        is_georeferenced=False
    )
    return image, metadata


def load_image_bytes_with_metadata(data: bytes):
    """Load image from bytes and extract GeoTIFF metadata if available."""
    if data[:4] in (b'II\x2a\x00', b'MM\x00\x2a'):
        import tempfile
        with tempfile.NamedTemporaryFile(suffix='.tif', delete=False) as tmp:
            tmp.write(data)
            tmp_path = tmp.name
        try:
            image, metadata = load_geotiff_with_metadata(tmp_path)
        finally:
            import os
            os.unlink(tmp_path)
        return image, metadata

    image = decode_bytes(data)
    metadata = GeoTiffMetadata(
        crs=None,
        transform=None,
        width=image.shape[1],
        height=image.shape[0],
        resolution_x=None,
        resolution_y=None,
        nodata=None,
        bounds=None,
        tags={},
        is_georeferenced=False
    )
    return image, metadata


def calculate_meters_per_pixel(metadata):
    """Calculate approximate meters per pixel from GeoTIFF metadata."""
    if metadata.resolution_x is not None and metadata.resolution_y is not None:
        return (metadata.resolution_x + metadata.resolution_y) / 2
    return None


def calculate_geographic_area_pixels(pixel_area: int, metadata):
    """Convert pixel area to square meters using GeoTIFF resolution."""
    mpp = calculate_meters_per_pixel(metadata)
    if mpp is None:
        return None
    return pixel_area * mpp * mpp




def reproject_image_to_crs(image, src_metadata, dst_crs, dst_resolution=None):
    """Reproject an image to a target CRS using rasterio."""
    if not RASTERIO_AVAILABLE:
        raise ImageError("rasterio not available for reprojection")

    if not src_metadata.is_georeferenced:
        raise ImageError("Source image is not georeferenced")

    if src_metadata.crs == dst_crs:
        return image, src_metadata

    import tempfile
    import os

    with tempfile.TemporaryDirectory() as tmpdir:
        src_path = os.path.join(tmpdir, "src.tif")
        dst_path = os.path.join(tmpdir, "dst.tif")

        height, width = image.shape[:2]
        with rasterio.open(
            src_path, 'w',
            driver='GTiff',
            height=height,
            width=width,
            count=3,
            dtype=image.dtype,
            crs=src_metadata.crs,
            transform=src_metadata.transform
        ) as dst:
            rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
            dst.write(np.moveaxis(rgb, -1, 0))

        with rasterio.open(src_path) as src:
            dst_crs_obj = CRS.from_string(dst_crs)
            transform, width, height = calculate_default_transform(
                src.crs, dst_crs_obj, src.width, src.height, *src.bounds,
                resolution=dst_resolution
            )

            kwargs = src.meta.copy()
            kwargs.update({
                'crs': dst_crs_obj,
                'transform': transform,
                'width': width,
                'height': height
            })

            with rasterio.open(dst_path, 'w', **kwargs) as dst:
                for i in range(1, src.count + 1):
                    reproject(
                        source=rasterio.band(src, i),
                        destination=rasterio.band(dst, i),
                        src_transform=src.transform,
                        src_crs=src.crs,
                        dst_transform=transform,
                        dst_crs=dst_crs_obj,
                        resampling=Resampling.bilinear
                    )

        reprojected, new_metadata = load_geotiff_with_metadata(dst_path)

    return reprojected, new_metadata


def align_images_geographically(old_image, old_metadata, new_image, new_metadata):
    """Align two georeferenced images using their geographic transforms."""
    if not RASTERIO_AVAILABLE:
        return old_image, new_image, "ORB+RANSAC (rasterio unavailable)", None

    if not (old_metadata.is_georeferenced and new_metadata.is_georeferenced):
        return old_image, new_image, "ORB+RANSAC (missing georeferencing)", None

    if old_metadata.crs != new_metadata.crs:
        try:
            new_image_reproj, new_metadata_reproj = reproject_image_to_crs(
                new_image, new_metadata, old_metadata.crs
            )
            new_image = new_image_reproj
            new_metadata = new_metadata_reproj
        except Exception as exc:
            return old_image, new_image, f"ORB+RANSAC (reprojection failed: {exc})", None

    try:
        old_transform = old_metadata.transform
        new_transform = new_metadata.transform

        if old_transform is None or new_transform is None:
            return old_image, new_image, "ORB+RANSAC (missing transforms)", None

        if (abs(old_transform.a - new_transform.a) < 1e-6 and
            abs(old_transform.e - new_transform.e) < 1e-6 and
            abs(old_transform.c - new_transform.c) < 1e-3 and
            abs(old_transform.f - new_transform.f) < 1e-3):
            return old_image, new_image, "Geographic (transforms match)", old_metadata

        return old_image, new_image, "ORB+RANSAC (geographic fallback)", old_metadata

    except Exception as exc:
        return old_image, new_image, f"ORB+RANSAC (geographic alignment failed: {exc})", None


def get_image_metadata_for_storage(image, metadata):
    """Create a metadata dict suitable for storage in the database."""
    result = {
        "width": metadata.width,
        "height": metadata.height,
        "is_georeferenced": metadata.is_georeferenced,
    }

    if metadata.crs:
        result["crs"] = metadata.crs
    if metadata.resolution_x is not None:
        result["resolution_x_m_per_px"] = metadata.resolution_x
    if metadata.resolution_y is not None:
        result["resolution_y_m_per_px"] = metadata.resolution_y
    if metadata.bounds:
        result["bounds"] = {
            "left": metadata.bounds[0],
            "bottom": metadata.bounds[1],
            "right": metadata.bounds[2],
            "top": metadata.bounds[3]
        }
    if metadata.nodata is not None:
        result["nodata"] = metadata.nodata

    return result

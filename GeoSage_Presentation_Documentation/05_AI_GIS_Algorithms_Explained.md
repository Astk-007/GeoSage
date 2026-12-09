# AI, Computer Vision and GIS Algorithms Explained

## 1. What “AI” means in the current implementation

GeoSage is best described as a GIS-enabled web application with classical
computer-vision automation and heuristic analysis. The source includes no
training loop, saved learned weights, Landsat training dataset or Random
Forest inference path. The following explanations describe what the code
does, rather than a proposed future model.

## 2. Image comparison: from two uploads to candidate changes

### Step 1: Input validation and decoding

Uploads pass file-type/content and image dimension checks. Pillow validates
that the file is a decodable image. OpenCV reads the image into an array;
large images are scaled to a processing limit to manage memory and runtime.
The images should depict the same parcel, at sufficiently similar angles and
with enough shared visual content.

### Step 2: Normalize appearance and assess quality

The pipeline converts images to grayscale and applies CLAHE (Contrast
Limited Adaptive Histogram Equalization) to improve local contrast. It
records image quality information and attempts to compensate for differences
that would otherwise dominate feature matching. It does not perform
orthorectification, sensor calibration or seasonal correction.

### Step 3: Register the images with ORB and RANSAC

ORB (Oriented FAST and Rotated BRIEF) finds keypoints and binary descriptors.
Descriptors are compared using Hamming distance. A K-nearest-neighbor match
step and Lowe ratio filter reject ambiguous matches. RANSAC estimates a
homography from plausible correspondences and identifies inliers.

A homography is a projective transform between image planes. The pipeline
checks that enough reliable matches/inliers exist and that the estimated
transform is plausible. If registration fails, the analysis records failure
instead of reporting a change percentage from misaligned images.

### Step 4: Restrict the comparison to overlap

The recent image is warped into the previous image’s coordinate frame. A
valid-overlap mask excludes pixels that do not have a corresponding source
pixel after the warp. This avoids counting empty warp borders as change.

### Step 5: Find visual differences

The aligned grayscale images are differenced pixel by pixel. A Gaussian
blur suppresses some high-frequency noise; Otsu thresholding selects a
data-dependent threshold, with a minimum threshold floor. Morphological
opening and closing remove small specks and join nearby candidate pixels.
Connected-component labeling turns the resulting binary mask into candidate
regions, subject to minimum-size and result-count limits.

### Step 6: Report metrics carefully

The changed percentage is calculated over valid overlapping pixels, not
over an asserted parcel area. Region locations and sizes are in image/pixel
space. The output is a visual screening result: shadows, vegetation cycles,
lighting, camera angle, image compression and residual misregistration can
all appear as change. It is not proof of construction, encroachment or legal
land-use change.

## 3. Heuristic land-use proportions

The land-use module classifies image pixels using HSV color ranges and
simple edge/brightness cues. It aggregates pixel counts into broad
categories and stores proportions with the analysis. It is a transparent
heuristic, not a trained classifier. No accuracy score, validation dataset
or field-verified class label is available in this repository.

Consequently, a green-looking area should not be represented as a verified
crop type, and built-up/vegetation/water estimates should be treated as
indicative visual summaries only.

## 4. Image-derived boundary candidates

Candidate contours are extracted from image edges using Canny edge
detection, morphological operations and contour approximation. The
Douglas-Peucker method reduces contour points while controlling geometric
deviation. Resulting coordinates are image pixels and depend on visible
contrast and the selected image.

This is not a cadastral boundary extraction or survey measurement. The
backend can accept boundary coordinates, but the inspected interface does
not expose an interactive drawing tool.

## 5. Polygon comparison and GIS measurements

For two valid, compatible polygons, Shapely computes operations such as
intersection, union and difference. Intersection-over-union is:

```text
IoU = area(intersection(A, B)) / area(union(A, B))
```

Overlap proportions and Hausdorff displacement provide other ways of
describing geometric agreement. For geographic longitude/latitude polygons,
the implementation projects both shapes into a shared local UTM coordinate
system before area and distance calculations. Image-space shapes remain in
pixel units. Comparing a geographic polygon to a pixel polygon is rejected
as an incompatible coordinate-space operation.

These metrics measure geometry agreement, not title, ownership or legal
boundary correctness. The input coordinate reference system and source
survey quality remain critical.

## 6. Review priority and history

Priority and risk labels are software screening aids calculated from
available analysis and boundary indicators. They are not calibrated legal
or financial risk scores. Human review records are stored separately and
the latest review is consistently selected by review timestamp descending,
then record ID descending as a tie-breaker.

## 7. Rule-based assistant

The in-app assistant recognizes a limited set of keywords/question patterns
and responds using stored values from a selected analysis. It does not
invoke an LLM, search the web, or reason beyond its implemented rules.
Users should inspect the source metrics and report rather than treating an
assistant response as expert judgment.

## 8. Proposed future ML path (not currently implemented)

A future supervised model would require, at minimum:

1. A rights-cleared and representative labeled dataset.
2. Defined classes and a consistent image acquisition protocol.
3. Parcel-level train/validation/test splits to avoid leakage.
4. Baseline models and suitable metrics, including per-class precision,
   recall, confusion matrix and geographic generalization checks.
5. Human review, uncertainty handling, monitoring and a documented model
   card.

Until that work exists, presentations should describe the current
computer-vision and heuristic methods accurately and avoid claiming model
accuracy or trained AI.


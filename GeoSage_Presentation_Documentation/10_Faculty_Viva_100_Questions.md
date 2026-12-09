# Faculty Viva: 100 Questions and Answers

Answers reflect the inspected source and existing test evidence. They
distinguish implemented behavior from assumptions and future work.

## A. Project fundamentals (1–10)

1. **What is GeoSage – Bhoomi Vision?**  
   A Flask web application that organizes parcel records, compares two
   images, supports polygon workflows, records reviews and generates PDF
   summaries.

2. **What problem does it target?**  
   It brings image-based screening and parcel review context into one
   workflow instead of leaving images, geometry and notes disconnected.

3. **Who are the intended users?**  
   Analysts who manage parcels and run comparisons, and administrators who
   can see broader data and record review decisions.

4. **What is the main input?**  
   A parcel record and two supported images of the same location at
   different times; boundary workflows can additionally use GeoJSON or KML.

5. **What is the main output?**  
   Registration diagnostics, a visual difference artifact, candidate
   regions and stored analysis/review context, with an optional PDF report.

6. **Is it an official land-record service?**  
   No. It is an academic screening prototype and does not replace official
   records, legal adjudication or professional surveying.

7. **What does the project mean by “change detection”?**  
   It flags pixel differences in aligned image overlap. It does not by
   itself determine why the pixels changed.

8. **Does it use real data?**  
   It processes user-provided image and geometry files. The repository does
   not include a populated satellite-image training dataset.

9. **What is its user-facing workflow?**  
   Sign in, create a parcel, add images, run analysis, inspect results,
   record a human review and generate a report.

10. **What is its most important limitation?**  
    Visual pixel differences and geometric comparisons are not ground truth
    or legal findings; they require independent interpretation.

## B. Architecture and technologies (11–20)

11. **Why Flask?**  
    Flask supports the project's compact server-rendered application,
    blueprint-based routes and JSON endpoints without requiring a separate
    frontend service.

12. **What is an application factory?**  
    A function that creates/configures the Flask app, extensions and
    blueprints; this makes test and deployment configurations possible.

13. **How are routes organized?**  
    Flask Blueprints separate concerns such as authentication, parcels,
    analysis, boundaries, reports and reviews.

14. **How is the UI rendered?**  
    Jinja templates produce HTML; JavaScript and CSS provide browser
    interactions. Leaflet supports the map and Chart.js supports charts.

15. **What is SQLAlchemy used for?**  
    It maps relational models and relationships and executes application
    database operations.

16. **Which database is used by default?**  
    SQLite in local configuration. `DATABASE_URL` can select another
    SQLAlchemy-supported database.

17. **How many current application models/tables are documented?**  
    Eight: users, parcels, images, analysis results, detected regions,
    boundary records, reviews and land-use observations.

18. **How is image processing separated from routing?**  
    Routes coordinate requests and persistence; reusable processing logic
    lives in modules such as registration, change detection and pipeline.

19. **How are reports generated?**  
    ReportLab builds PDFs on demand using stored data and available file
    bytes retrieved through the storage abstraction.

20. **What is the difference between a declared and used dependency?**  
    A declared package is installable; only a source call path demonstrates
    runtime use. For example, scikit-learn is declared but no Random Forest
    path was found.

## C. Computer vision and image comparison (21–35)

21. **What is ORB?**  
    Oriented FAST and Rotated BRIEF: a method that detects image keypoints
    and computes binary descriptors.

22. **Why use ORB in this project?**  
    It provides local features that can be matched between captures without
    requiring a trained model.

23. **What distance is used for ORB descriptors?**  
    Hamming distance, appropriate for comparing binary descriptor strings.

24. **What does the ratio test do?**  
    It rejects ambiguous descriptor matches by comparing the nearest and
    next-nearest candidate distances.

25. **What is RANSAC's role?**  
    It estimates a transform while identifying a consensus set of matches,
    reducing the influence of outliers.

26. **What is a homography?**  
    A 3-by-3 projective mapping between image planes, used here to align
    views when the scene and camera geometry make that approximation useful.

27. **Does homography guarantee exact alignment?**  
    No. It can fail or leave residual error, especially with parallax,
    moving objects, severe viewpoint changes or weak features.

28. **Why use a valid-overlap mask?**  
    It excludes warped border pixels without corresponding source-image
    data from the percentage denominator.

29. **How is local contrast improved?**  
    The pipeline uses CLAHE, which applies contrast-limited adaptive
    histogram equalization.

30. **How are differences found after alignment?**  
    The pipeline compares grayscale pixels, smooths some noise, thresholds
    the difference image and cleans the mask morphologically.

31. **What is Otsu thresholding?**  
    An automatic threshold-selection technique that chooses a threshold
    from image intensity distribution; this implementation also applies a
    minimum threshold floor.

32. **Why use morphology?**  
    Opening and closing operations help remove isolated specks and connect
    nearby candidate pixels.

33. **How are regions created?**  
    Connected-component labeling groups adjacent changed-mask pixels into
    region candidates.

34. **What does the changed percentage represent?**  
    The share of valid overlapping image pixels flagged by the difference
    mask, not the share of real-world parcel area.

35. **What can cause a false candidate change?**  
    Shadows, seasonal vegetation, lighting, clouds, image compression,
    camera angle or imperfect registration can all produce pixel changes.

## D. GIS and geometry (36–45)

36. **Which geometry library is used?**  
    Shapely for polygon validation and geometric operations.

37. **Why project longitude/latitude before measuring area or distance?**  
    Longitude and latitude are angular units; a suitable projected
    coordinate system provides more appropriate planar measurement units.

38. **What projection strategy is used for geographic comparisons?**  
    Both polygons are transformed into a shared local UTM coordinate system
    for measurement.

39. **Are image-derived boundaries geographic?**  
    No. They remain in image pixel coordinates and are labeled as image
    space.

40. **Can pixel and geographic polygons be directly compared?**  
    No. They use incompatible coordinate spaces and must not be mixed.

41. **What is intersection-over-union?**  
    The area of the intersection divided by the area of the union; it
    describes shape overlap.

42. **What does Hausdorff distance describe?**  
    A measure of the greatest nearest-point separation between geometries;
    it describes geometric displacement, not legal correctness.

43. **Does GeoSage prove parcel ownership?**  
    No. Geometry processing does not establish ownership, title or
    jurisdictional authority.

44. **What boundary formats are supported?**  
    GeoJSON/JSON and KML polygon workflows are present, with validation and
    limits in the application.

45. **Is edge-based contour extraction a cadastral survey?**  
    No. It finds image-space contour candidates and is not survey-grade
    boundary extraction.

## E. AI, land use and assistant (46–55)

46. **Is the image detector a trained AI model?**  
    No. It uses classical computer vision: feature matching, geometric
    alignment and image differencing.

47. **Does the code train a Random Forest?**  
    No Random Forest training or inference path was found in the runtime.

48. **Why does the requirements file list scikit-learn?**  
    It is declared as a dependency, but that alone does not establish that
    the application uses it in its analysis path.

49. **How are land-use proportions estimated?**  
    By HSV color ranges and simple edge/brightness cues aggregated into
    broad heuristic categories.

50. **Are land-use labels validated against ground truth?**  
    No such calibration dataset or accuracy evaluation was found in the
    inspected repository.

51. **What is the in-app assistant?**  
    A deterministic keyword/rule-based feature that answers a limited set
    of questions using stored analysis values.

52. **Does the assistant use an external LLM?**  
    No LLM API integration was found in the runtime.

53. **Why call the outputs “candidates”?**  
    They highlight patterns for inspection without claiming an explanation
    or ground-truth classification.

54. **What would a future ML model need?**  
    A representative labeled dataset, leakage-resistant splits, baselines,
    per-class metrics, external validation and uncertainty handling.

55. **Can we quote a model accuracy?**  
    No. The current source provides no trained model evaluation from which
    to make such a claim.

## F. Database, authentication and security (56–65)

56. **How is authentication implemented?**  
    Flask-Login manages authenticated sessions and user loading.

57. **How are passwords stored?**  
    Password hashes are handled with Werkzeug hashing utilities; plaintext
    passwords should not be stored.

58. **What is CSRF protection?**  
    It helps prevent a third-party site from causing an authenticated
    browser to submit unintended state-changing forms; Flask-WTF provides
    the project integration.

59. **How are parcel permissions enforced?**  
    Route helpers scope parcel/analysis access to the owner, with
    administrator access paths.

60. **Does the project use JWT?**  
    No JWT authentication flow was found; browser authentication uses
    Flask-Login.

61. **How are secrets managed?**  
    Through environment configuration such as `.env` for local development;
    production credentials must be provided securely outside source control.

62. **Are cloud keys hard-coded?**  
    The storage integration expects environment-provided credentials and
    endpoint configuration; real credentials must never be committed.

63. **Does mocked cloud testing prove a live bucket works?**  
    No. It verifies expected code interactions under mocked responses, not
    live credentials, permissions, network or provider configuration.

64. **What is the deterministic latest-review rule?**  
    Review timestamp descending, then database record ID descending.

65. **Why is the record ID a tie-breaker?**  
    It ensures repeatable selection when review timestamps are identical.

## G. Testing and quality assurance (66–75)

66. **What test runner is used?**  
    Pytest.

67. **What was the prior full test result?**  
    The previously observed run completed with 52 passed tests.

68. **What does that test result prove?**  
    It demonstrates that those test cases passed in that environment; it
    does not establish geographic accuracy or production reliability.

69. **How was latest-review consistency tested?**  
    A regression case creates tied timestamps and checks shared selection
    behavior across dashboard/history/PDF-facing data.

70. **How was cloud storage tested?**  
    With mocked S3-compatible responses, including object operations and
    application flows.

71. **Was map fallback automatically tested?**  
    The fallback was manually checked in a browser; the checked-in pytest
    suite does not contain a full browser JavaScript test for it.

72. **What should a test report include?**  
    The exact command, pass/fail count, environment, skipped tests and
    warnings relevant to the run.

73. **How should an image algorithm be validated scientifically?**  
    Compare against independently labeled ground truth using suitable
    precision/recall, region overlap and geographic generalization metrics.

74. **Why are failure-path tests important?**  
    They verify that invalid files, weak alignment or unavailable storage
    do not become false success results.

75. **What is a known test-suite caution?**  
    One ownership assertion in `tests/test_parcels.py` contains `or True`
    and is ineffective for proving that particular ownership condition.

## H. Storage, deployment and operations (76–85)

76. **What is the default storage backend?**  
    Local filesystem storage.

77. **What cloud storage does the abstraction support?**  
    S3-compatible storage, including an R2-compatible endpoint when
    correctly configured.

78. **What operations does the storage interface provide?**  
    Save bytes, read bytes, check existence, delete and retrieve a URL.

79. **How does a report access source images?**  
    It reads bytes through the configured storage backend using stored
    object keys/paths.

80. **What is the risk of local disk on ephemeral hosting?**  
    Files can disappear when the instance is replaced or restarted unless
    persistent storage is configured.

81. **How should production database configuration be handled?**  
    Set a durable database URL and use managed backups, migration discipline
    and least-privilege access.

82. **What is Gunicorn used for?**  
    It is the production WSGI server configuration for Linux deployment;
    `python app.py` is for local development.

83. **Does the presence of Docker/Render files prove deployment?**  
    No. Configuration scaffolding does not prove a successful live
    deployment.

84. **Why use environment variables for cloud credentials?**  
    It separates secrets from source code and allows deployment-specific
    configuration; secrets still require secure storage and rotation.

85. **What happens when OSM tiles fail?**  
    The dashboard map shows a fallback and other page features remain
    available; tile access still requires connectivity.

## I. Limitations, ethics and interpretation (86–95)

86. **Can an image difference establish illegal construction?**  
    No. It is a visual signal that needs contextual and authoritative
    investigation.

87. **Can seasonal effects be mistaken for change?**  
    Yes. Vegetation, soil moisture, shadows and lighting can change
    significantly between captures.

88. **Does a valid polygon mean it is legally correct?**  
    No. Geometric validity says nothing about title, source survey or
    jurisdictional authority.

89. **Does the app automatically fetch satellite images?**  
    No image acquisition pipeline was found; the user supplies images.

90. **Is there a formal accuracy benchmark?**  
    No field-validated accuracy benchmark was found in the current project.

91. **What is the limitation of the map?**  
    The basemap depends on external OSM tile connectivity and is not an
    offline bundled map.

92. **What is the limitation of supported raster workflows?**  
    Although TIFF can be accepted as an image, GeoTIFF georeferencing is not
    used by the current comparison workflow.

93. **What privacy concern applies to land images?**  
    Images and parcel records may be sensitive; deployments need consent,
    access control, retention, backup and secure transport policies.

94. **Could the output unfairly affect a landholder?**  
    Yes, if presented as conclusive. It must remain a review aid and
    decisions should use transparent, independently verifiable evidence.

95. **How should uncertainty be communicated?**  
    Show registration status, input provenance, measurement units,
    confidence limitations and the need for human/authoritative review.

## J. Comparison and future directions (96–100)

96. **How does GeoSage differ from Google Earth Engine?**  
    GeoSage is a small parcel-focused application using user-provided
    images; Earth Engine offers cloud-scale datasets and analysis. They
    address different scales and data workflows.

97. **How does it differ from ArcGIS Pro?**  
    ArcGIS Pro is a full-featured desktop GIS; GeoSage is a narrower web
    workflow for image screening, records and review.

98. **What is the most valuable next technical step?**  
    Build a documented, rights-cleared validation dataset and measure the
    current method before selecting a more complex model.

99. **What production improvements are needed?**  
    Durable database/object storage, backups, monitoring, rate and resource
    limits, secret rotation, security review and live cloud validation.

100. **What is your final conclusion?**  
     GeoSage is a working software prototype that connects parcel records,
     image comparison, geometry review and reporting; it supports human
     screening but does not replace official evidence.


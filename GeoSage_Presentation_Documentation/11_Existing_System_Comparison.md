# Comparison with Existing Systems

## Purpose and comparison method

This section places GeoSage in context without claiming that it replaces
government, commercial or scientific platforms. The comparison is about
scope and workflow, not a feature-by-feature benchmark. Product details,
availability, terms and features can change; consult the linked official
pages before making procurement or deployment decisions.

## High-level comparison

| System | Publicly described focus | Relationship to GeoSage |
|---|---|---|
| **GeoSage – Bhoomi Vision** | Parcel-linked user uploads, classical image alignment/differencing, polygon comparison, review records and on-demand reports | Small, focused prototype; no satellite catalog, trained model or field-accuracy claim |
| **Google Earth Engine** | Cloud platform combining a large geospatial dataset catalog with planetary-scale analysis and Python/JavaScript APIs | Better suited to large-scale remote-sensing datasets and cloud analysis; GeoSage instead provides a compact parcel workflow with user-supplied files |
| **Esri ArcGIS Pro** | Full-featured Windows desktop GIS for mapping, spatial analysis, data management and automation | Much broader professional desktop GIS environment; GeoSage provides a narrower web workflow and should not be compared as an equivalent GIS suite |
| **Bhuvan (NRSC/ISRO)** | Indian geospatial/geoportal presence and map services | Relevant national geospatial context; this comparison does not assert that GeoSage duplicates its data, authority or services |
| **Planet Monitoring** | Commercial satellite monitoring imagery and related access/monitoring services | Provides imagery acquisition/coverage offerings; GeoSage does not acquire satellite imagery and only analyzes supplied files |

## Capability matrix (scope-level, not a benchmark)

| Capability | GeoSage | Earth Engine | ArcGIS Pro | Bhuvan | Planet Monitoring |
|---|---|---|---|---|---|
| Primary interface | Flask web app | Cloud platform and APIs | Desktop GIS | Web geospatial portal/services | Commercial satellite imagery/monitoring |
| Uses imagery supplied by user | Yes | Can use user assets as part of broader platform | Yes | Depends on service/workflow | Not the primary framing of its monitoring offer |
| Built-in imagery catalog/collection | No | Yes, public catalog described by provider | Data access depends on sources/extensions | Provider-specific offerings; consult current site | Yes, provider describes satellite monitoring and imagery archive |
| Parcel workflow and review history | Included in this project | Can be built with APIs; not the same ready-made workflow | Can be configured with GIS data/workflows | Service-specific | Not the same parcel review application |
| Classical image comparison | Yes, application pipeline | Analysis can be implemented with platform tools/code | Broad GIS/imagery analysis capabilities | Depends on available service | Monitoring products may support change workflows |
| Trained model in this repository | No | Platform supports extensive analysis; this is not a GeoSage runtime feature | Product offers broader GIS capabilities; not evidence about GeoSage | Not assessed here | Product-specific; not assessed as a model benchmark |
| PDF case report | Yes, on demand | Custom implementation required for this workflow | Export/report workflows depend on configuration | Service-specific | Product-specific |
| Offline map tiles | No bundled basemap | Cloud platform requires connectivity | Local data can be used depending on setup | Web services require connectivity | Provider access requires connectivity |
| Legal authority / survey certification | No | Not inherent in platform analysis | Not inherent in software analysis | Service authority depends on official program | No legal finding implied by imagery alone |

## Interpretation

GeoSage's differentiator is the integration of a small number of tasks:
parcel records, two-image visual screening, review audit entries and PDF
reporting. Its scale and evidence base are much smaller than platforms with
large imagery catalogs, professional GIS toolboxes or commercial acquisition
services. Its intended value is an accessible workflow prototype, not
superior accuracy or coverage.

The comparison also shows a possible integration direction. A future
version could consume appropriately licensed and georeferenced imagery from
external data services, while keeping source provenance, permissions and
human review explicit. Such integration is not implemented in the current
checkout.

## Source references

- Google Earth Engine official overview:
  <https://earthengine.google.com/>
- Esri ArcGIS Pro official overview:
  <https://www.esri.com/en-us/arcgis/products/arcgis-pro/overview>
- Bhuvan official portal:
  <https://bhuvan.nrsc.gov.in/>
- Planet Monitoring official product page:
  <https://www.planet.com/products/monitoring/>

Descriptions above are limited to what those public pages describe at a
high level. Product marketing statements are not independent performance
benchmarks. No direct accuracy, cost or feature benchmark was run for this
document.


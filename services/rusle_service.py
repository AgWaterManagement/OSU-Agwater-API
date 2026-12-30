"""
rusle_services.py

Flask backend service for RUSLE/RUSLE2-style soil-loss calculations.

Inputs:
    - Either:
        latitude + longitude
      OR
        field_aoi as GeoJSON Polygon/MultiPolygon

    - slope_percent
    - slope_length_m
    - c_factor
    - p_factor
    - start_date
    - end_date

The service automatically retrieves:

    R factor:
        EPA Rainfall Erosivity Factor / LEW service

    K factor:
        USDA NRCS SSURGO / Soil Data Access

The K factor is calculated as:

    1. Component-weighted K within each SSURGO map unit
    2. Area-weighted K across the actual field AOI

RUSLE:

    A = R * K * L * S * C * P

where:

    A = estimated average annual soil loss
    R = rainfall erosivity factor
    K = soil erodibility factor
    L = slope length factor
    S = slope steepness factor
    C = cover-management factor
    P = support-practice factor

This version intentionally does NOT use DEM/raster input.
Slope and slope length are supplied as scalar field-level inputs.

Dependencies:

    pip install flask requests shapely geopandas pyproj

Run:

    python rusle_service.py

Example:

    POST http://localhost:5000/api/rusle2

Point input:

{
    "latitude": 44.564,
    "longitude": -123.275,
    "slope_percent": 5.0,
    "slope_length_m": 100,
    "c_factor": 0.20,
    "p_factor": 0.50,
    "start_date": "2026-01-01",
    "end_date": "2026-12-31"
}

AOI input:

{
    "field_aoi": {
        "type": "Polygon",
        "coordinates": [
            [
                [-123.28, 44.56],
                [-123.27, 44.56],
                [-123.27, 44.57],
                [-123.28, 44.57],
                [-123.28, 44.56]
            ]
        ]
    },
    "slope_percent": 5.0,
    "slope_length_m": 100,
    "c_factor": 0.20,
    "p_factor": 0.50,
    "start_date": "2026-01-01",
    "end_date": "2026-12-31"
}
"""

import os
import math
import io
from datetime import datetime

import requests
import geopandas as gpd

from flask import Flask, json, request, jsonify, current_app

from shapely.geometry import (
    shape,
    Point,
    mapping
)

from shapely.ops import transform
from pyproj import Transformer

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

REQUEST_TIMEOUT = int(os.getenv("REQUEST_TIMEOUT", "60"))

# USDA Soil Data Access
SDA_TABULAR_URL = os.getenv(
    "SDA_TABULAR_URL",
    "https://SDMDataAccess.sc.egov.usda.gov/Tabular/post.rest"
)

#SDA_WFS_URL = os.getenv(
#    "SDA_WFS_URL",
#    "https://SDMDataAccess.sc.egov.usda.gov/Spatial/SDMWGS84Geographic.wfs"
#)

SDA_WFS_URL = os.getenv(
    "SDA_WFS_URL",
    "https://SDMDataAccess.sc.egov.usda.gov/Spatial2/service.ows"
)



# EPA LEW R-factor service.
#
# EPA currently identifies the LEW R-factor web service through:
#
#     https://lew.epa.gov/api-docs/
#
# The web application is:
#
#     https://lew.epa.gov/
#
# The API endpoint can be supplied through the environment variable
# EPA_LEW_API_URL so that the service can be adjusted if EPA changes
# the API endpoint.
#
# Example:
#
#     set EPA_LEW_API_URL=https://lew.epa.gov/<current-api-endpoint>
#
EPA_LEW_API_URL = os.getenv(
    "EPA_LEW_API_URL",
    "https://api.epa.gov/lew/v1/rfactor"
)


# Projected CRS used for accurate area calculations.
#
# EPSG:5070 = NAD83 / Conus Albers
#
# This is appropriate for area calculations over the continental U.S.
AREA_CRS = "EPSG:5070"

WGS84_CRS = "EPSG:4326"


# ---------------------------------------------------------------------------
# Utility functions
# ---------------------------------------------------------------------------

def require_numeric(data, name, minimum=None, maximum=None):
    """
    Validate a numeric input.
    """

    if name not in data:
        raise ValueError(
            f"Missing required parameter: {name}"
        )

    try:
        value = float(data[name])
    except (TypeError, ValueError):
        raise ValueError(
            f"{name} must be numeric."
        )

    if minimum is not None and value < minimum:
        raise ValueError(
            f"{name} must be >= {minimum}."
        )

    if maximum is not None and value > maximum:
        raise ValueError(
            f"{name} must be <= {maximum}."
        )

    return value


def validate_date(value, name):
    """
    Validate YYYY-MM-DD date.
    """

    try:
        datetime.strptime(value, "%Y-%m-%d")
    except (TypeError, ValueError):
        raise ValueError(
            f"{name} must use YYYY-MM-DD format."
        )

    return value


def validate_dates(start_date, end_date):
    """
    Validate start and end dates.
    """

    validate_date(start_date, "start_date")
    validate_date(end_date, "end_date")

    start = datetime.strptime(
        start_date,
        "%Y-%m-%d"
    )

    end = datetime.strptime(
        end_date,
        "%Y-%m-%d"
    )

    if end < start:
        raise ValueError(
            "end_date must be greater than or equal to start_date."
        )


# ---------------------------------------------------------------------------
# Geometry handling
# ---------------------------------------------------------------------------

def get_input_geometry(data):
    """
    Return the requested field geometry as a Shapely geometry.

    Accepted inputs:

        latitude + longitude

    OR

        field_aoi = GeoJSON Polygon or MultiPolygon
    """

    if "field_aoi" in data:

        try:
            geom = shape(data["field_aoi"])
        except Exception as exc:
            raise ValueError(
                f"Invalid field_aoi GeoJSON: {exc}"
            )

        if geom.is_empty:
            raise ValueError(
                "field_aoi is empty."
            )

        if not geom.is_valid:
            geom = geom.buffer(0)

        if geom.is_empty:
            raise ValueError(
                "field_aoi could not be repaired."
            )

        if geom.geom_type not in (
            "Polygon",
            "MultiPolygon"
        ):
            raise ValueError(
                "field_aoi must be a Polygon or MultiPolygon."
            )

        return geom

    if "latitude" in data and "longitude" in data:

        latitude = require_numeric(
            data,
            "latitude",
            -90,
            90
        )

        longitude = require_numeric(
            data,
            "longitude",
            -180,
            180
        )

        return Point(longitude, latitude)

    raise ValueError(
        "Provide either latitude/longitude or field_aoi."
    )


def geometry_to_wgs84(geometry):
    """
    Ensure geometry is in WGS84.

    Input geometry is assumed to already be WGS84 because the
    API accepts GeoJSON or latitude/longitude.

    This function exists primarily for clarity and future extension.
    """

    return geometry


def get_centroid_wgs84(geometry):
    """
    Return centroid as longitude, latitude.

    For polygons, centroid is calculated after projection to EPSG:5070
    to avoid distortions caused by calculating a centroid directly
    in geographic coordinates.
    """

    transformer_forward = Transformer.from_crs(
        WGS84_CRS,
        AREA_CRS,
        always_xy=True
    ).transform

    transformer_reverse = Transformer.from_crs(
        AREA_CRS,
        WGS84_CRS,
        always_xy=True
    ).transform

    projected = transform(
        transformer_forward,
        geometry
    )

    centroid_projected = projected.centroid

    centroid = transform(
        transformer_reverse,
        centroid_projected
    )

    return centroid.x, centroid.y


def calculate_aoi_area_m2(geometry):
    """
    Calculate geometry area in square meters.
    """

    transformer = Transformer.from_crs(
        WGS84_CRS,
        AREA_CRS,
        always_xy=True
    ).transform

    projected = transform(
        transformer,
        geometry
    )

    return projected.area


# ---------------------------------------------------------------------------
# USDA Soil Data Access
# ---------------------------------------------------------------------------

def create_sda_aoi(geometry):
    """
    Create a USDA Soil Data Access persistent AOI.

    This is useful when a field polygon is supplied.

    SDA documentation identifies post.rest as the service for creating
    persistent areas of interest.
    """

    if geometry.geom_type == "Point":
        # A point does not need a persistent AOI.
        return None

    geojson_geometry = mapping(geometry)

    response = requests.post(
        SDA_TABULAR_URL,
        data={
            "SERVICE": "aoi",
            "REQUEST": "create",
            "AOICOORDS": str(geojson_geometry)
        },
        timeout=REQUEST_TIMEOUT
    )

    response.raise_for_status()

    text = response.text.strip()

    if not text:
        raise RuntimeError(
            "SDA returned an empty AOI response."
        )

    # SDA may return the AOI identifier as plain text.
    return text


def get_mapunit_polygons(geometry):
    """
    Retrieve SSURGO MapunitPoly polygons intersecting the input geometry.

    The request uses the USDA WFS with a bounding-box filter, then
    clips the returned map units locally to the exact field AOI.

    This is important because simply weighting the complete SSURGO
    map-unit polygons would incorrectly include soil outside the field.
    """

    if geometry.geom_type == "Point":

        lon = geometry.x
        lat = geometry.y

        params = {
            "SERVICE": "WFS",
            "VERSION": "1.1.0",
            "REQUEST": "GetFeature",
            "TYPENAME": "MapunitPoly",
            "SRSNAME": "EPSG:4326",
            "OUTPUTFORMAT": "GML2",
            "BBOX": (
                f"{lon - 0.001},{lat - 0.001},"
                f"{lon + 0.001},{lat + 0.001}"
            )
        }

    else:

        minx, miny, maxx, maxy = geometry.bounds

        # Add a small buffer around the AOI.
        # This ensures polygons touching the boundary are retrieved.
        buffer_deg = 0.001

        params = {
            "SERVICE": "WFS",
            "VERSION": "2.0.0",
            "REQUEST": "GetFeature",
            "TYPENAME": "MapunitPoly",
            "SRSNAME": "EPSG:4326",
            "OUTPUTFORMAT": "GML2",
            "BBOX": (
                f"{minx - buffer_deg},"
                f"{miny - buffer_deg},"
                f"{maxx + buffer_deg},"
                f"{maxy + buffer_deg}"
            )
        }

    response = requests.get(
        SDA_WFS_URL,
        params=params,
        timeout=REQUEST_TIMEOUT
    )

    response.raise_for_status()

    if not response.content:
        raise RuntimeError("SDA WFS returned no data.")

    try:
        content = response.content.decode("utf-8")
        gdf = gpd.read_file(io.BytesIO(response.content))

    except Exception as exc:
        raise RuntimeError(f"Unable to read SDA WFS response: {exc}")

    # The USDA GML2 response encodes EPSG:4326 coordinates as latitude,
    # longitude, while Shapely expects x=longitude and y=latitude.
    gdf["geometry"] = gdf.geometry.apply(
        lambda geometry: transform(
            lambda x, y, z=None: (y, x),
            geometry
        )
    )

    if gdf.empty:
        return gdf

    # Make sure CRS is known.
    if gdf.crs is None:
        gdf = gdf.set_crs(WGS84_CRS)
    else:
        gdf = gdf.to_crs(WGS84_CRS)

    # Normalize geometry.
    gdf["geometry"] = gdf.geometry.buffer(0)

    # ------------------------------------------------------------------
    # IMPORTANT:
    #
    # Clip map-unit polygons to the actual field AOI.
    #
    # This means area weights represent the field area rather than
    # the full SSURGO map-unit polygon.
    # ------------------------------------------------------------------

    if geometry.geom_type != "Point":

        field_gdf = gpd.GeoDataFrame(
            {"id": [1]},
            geometry=[geometry],
            crs=WGS84_CRS
        )

        gdf = gpd.overlay(
            gdf,
            field_gdf,
            how="intersection"
        )

    return gdf


# ---------------------------------------------------------------------------
# SSURGO tabular data
# ---------------------------------------------------------------------------

def run_sda_sql(sql):
    """
    Execute a SQL query through USDA Soil Data Access.

    SDA post.rest returns JSON for JSON-formatted queries.
    """

    response = requests.post(
        SDA_TABULAR_URL,
        data={
            "SERVICE": "query",
            "REQUEST": "query",
            "FORMAT": "JSON",
            "QUERY": sql
        },
        timeout=REQUEST_TIMEOUT
    )

    response.raise_for_status()

    try:
        result = response.json()
    except ValueError:
        raise RuntimeError(
            "SDA returned a non-JSON SQL response."
        )

    return result


def extract_sda_rows(result):
    """
    Extract rows from SDA JSON responses.

    SDA has used slightly different JSON wrappers over time,
    so this function handles the common forms.
    """

    if isinstance(result, list):
        return result

    if not isinstance(result, dict):
        return []

    if "Table" in result:
        return result["Table"]

    if "Rows" in result:
        return result["Rows"]

    if "rows" in result:
        return result["rows"]

    if "data" in result:
        return result["data"]

    return []


def get_components_for_mukeys(mukeys):
    """
    Retrieve SSURGO component and K-factor information.

    Returns one row per component.

    Component K is retrieved from chorizon/chfrags through
    the component/horizon relationship.

    kffact is preferred because it is the SSURGO K factor
    associated with the component/horizon.
    """

    if not mukeys:
        return []

    mukey_string = ",".join(
        str(int(x))
        for x in mukeys
    )

    sql = f"""
    SELECT
        mu.mukey,
        mu.musym,
        mu.muname,

        c.cokey,
        c.compname,
        c.comppct_r,
        c.mukey AS component_mukey,
        c.hydricrating,
        c.hydgrp,

        ch.chkey,
        ch.hzdept_r,
        ch.hzdepb_r,
        ch.kffact

    FROM mapunit mu

    INNER JOIN component c
        ON mu.mukey = c.mukey

    LEFT JOIN chorizon ch
        ON c.cokey = ch.cokey

    WHERE mu.mukey IN ({mukey_string})

    ORDER BY
        mu.mukey,
        c.cokey,
        ch.hzdept_r
    """

    result = run_sda_sql(sql)

    rows = extract_sda_rows(result)

    columns = [
        "mukey",
        "musym",
        "muname",
        "cokey",
        "compname",
        "comppct_r",
        "component_mukey",
        "hydricrating",
        "hydgrp",
        "chkey",
        "hzdept_r",
        "hzdepb_r",
        "kffact"
    ]

    return [
        row
        if isinstance(row, dict)
        else dict(zip(columns, row))
        for row in rows
    ]


def build_component_k(rows):
    """
    Calculate a single K value for each SSURGO component.

    The first valid K factor encountered for the component is used.

    For a more detailed RUSLE2 implementation, K can later be
    calculated separately by horizon/depth and integrated according
    to the RUSLE2 soil-profile methodology.
    """

    components = {}

    for row in rows:

        mukey = row.get("mukey")
        cokey = row.get("cokey")

        if mukey is None or cokey is None:
            continue

        key = (
            str(mukey),
            str(cokey)
        )

        if key not in components:

            try:
                component_pct = float(
                    row.get("comppct_r") or 0
                )
            except (TypeError, ValueError):
                component_pct = 0.0

            try:
                k_value = (
                    float(row["kffact"])
                    if row.get("kffact") is not None
                    else None
                )
            except (TypeError, ValueError):
                k_value = None

            components[key] = {
                "mukey": mukey,
                "cokey": cokey,
                "name": row.get("compname"),
                "component_percent": component_pct,
                "hydric_rating": row.get(
                    "hydricrating"
                ),
                "hydrologic_soil_group": row.get(
                    "hydgrp"
                ),
                "k_factor": k_value
            }

    return list(components.values())


def calculate_mapunit_k(components):
    """
    Calculate component-weighted K for a map unit.

        K_mu = sum(K_i * component_percent_i)
               / sum(component_percent_i)

    Only components with valid K factors are included.
    """

    valid = [
        c
        for c in components
        if c["k_factor"] is not None
        and c["component_percent"] > 0
    ]

    if not valid:
        return None

    denominator = sum(
        c["component_percent"]
        for c in valid
    )

    if denominator <= 0:
        return None

    numerator = sum(
        c["k_factor"] * c["component_percent"]
        for c in valid
    )

    return numerator / denominator


def calculate_field_weighted_k(
    mapunit_gdf,
    component_rows
):
    """
    Calculate field-wide K.

    For each map unit:

        K_mu = component-weighted K

    Then:

        K_field =
            sum(K_mu * intersection_area_mu)
            / sum(intersection_area_mu)

    where intersection_area_mu is the portion of the SSURGO
    map-unit polygon actually inside the field AOI.
    """

    if mapunit_gdf.empty:
        raise RuntimeError(
            "No SSURGO map units intersect the field."
        )

    components = build_component_k(
        component_rows
    )

    components_by_mukey = {}

    for component in components:

        mukey = str(
            component["mukey"]
        )

        components_by_mukey.setdefault(
            mukey,
            []
        ).append(component)

    # Project to an equal-area-ish CRS for area weighting.
    projected = mapunit_gdf.to_crs(
        AREA_CRS
    )

    projected["intersection_area_m2"] = (
        projected.geometry.area
    )

    mapunit_results = []

    numerator = 0.0
    denominator = 0.0

    for _, row in projected.iterrows():

        mukey = str(
            row["mukey"]
        )

        area_m2 = float(
            row["intersection_area_m2"]
        )

        if area_m2 <= 0:
            continue

        map_components = (
            components_by_mukey.get(
                mukey,
                []
            )
        )

        k_mu = calculate_mapunit_k(
            map_components
        )

        if k_mu is None:
            continue

        numerator += (
            k_mu * area_m2
        )

        denominator += area_m2

        mapunit_results.append({
            "mukey": mukey,
            "musym": row.get("musym"),
            "muname": row.get("muname"),
            "intersection_area_m2": area_m2,
            "component_weighted_k": k_mu,
            "components": map_components
        })

    if denominator <= 0:
        raise RuntimeError(
            "Unable to calculate K factor from "
            "the available SSURGO components."
        )

    field_k = (
        numerator /
        denominator
    )

    return field_k, mapunit_results


def get_point_soil_data(
    latitude,
    longitude
):
    """
    Retrieve soil data for a point.

    This is implemented by obtaining the map-unit polygons around
    the point and selecting the polygon containing the point.
    """

    point = Point(
        longitude,
        latitude
    )

    gdf = get_mapunit_polygons(point)

    if gdf.empty:
        raise RuntimeError(
            "No SSURGO map unit found near the requested point."
        )

    # Find the map unit containing the point.
    containing = gdf[
        gdf.geometry.contains(point)
    ]

    if containing.empty:

        # If the point falls exactly on a boundary, use intersects.
        containing = gdf[
            gdf.geometry.intersects(point)
        ]

    if containing.empty:
        raise RuntimeError(
            "No SSURGO map unit contains the requested point."
        )

    return containing.copy()


# ---------------------------------------------------------------------------
# EPA Rainfall Erosivity
# ---------------------------------------------------------------------------

def extract_r_factor(result):
    """
    Extract an R factor from the EPA response.

    EPA's LEW service is exposed separately from the main EPA website.
    This parser accepts several common JSON response structures.

    If EPA changes the response format, this is the primary function
    that should need adjustment.
    """
    if isinstance(result, dict):
        return result.get("rfactor")
    
    if isinstance(result, (int, float)):
        return float(result)

    if not isinstance(result, dict):
        raise RuntimeError(
            "EPA R-factor response was not a JSON object."
        )

    possible_keys = [
        "rFactor",
        "RFactor",
        "r_factor",
        "R",
        "r",
        "rainfallErosivityFactor",
        "rainfall_erosivity_factor",
        "value"
    ]

    for key in possible_keys:

        if key in result:

            try:
                return float(
                    result[key]
                )
            except (TypeError, ValueError):
                pass

    # Check nested structures.
    for value in result.values():

        if isinstance(value, dict):

            try:
                return extract_r_factor(
                    value
                )
            except RuntimeError:
                pass

    raise RuntimeError(
        "Could not identify R factor in EPA response. "
        "Inspect the EPA LEW API response and update "
        "extract_r_factor() if necessary."
    )


def get_epa_r_factor(
    latitude,
    longitude,
    start_date,
    end_date
):
    """
    Retrieve the rainfall erosivity factor from EPA.

    NOTE:

    EPA documents the LEW R-factor service at:

        https://lew.epa.gov/api-docs/

    The exact service endpoint/payload should be kept configurable
    through EPA_LEW_API_URL because EPA can change the service
    implementation independently of this Flask application.

    The default payload uses latitude/longitude and start/end dates.
    """
    #apiKey = current_app.config.get("EPA_LEW_API_KEY", None)
    apiKey = 'tqpGBQNm97kFKqB6f7FJL8btGFLwcftLtGPqj7Qm'

    if not apiKey:
        raise RuntimeError("EPA LEW API key is not configured.")

    url = EPA_LEW_API_URL  # + f"?latitude={latitude}&longitude={longitude}&startDate={start_date}&endDate={end_date}&X-Api-Key=Zho0cpfq4zfV339NQRhpQmZKHKlcG6DND3cdhh6YYOUR"

    params = {
        "start_date": start_date,
        "end_date": end_date,
        "location": json.dumps({ "geometry":{"type":"Point","coordinates":[longitude,latitude]}}),
    }

    response = requests.get(
        EPA_LEW_API_URL,
        params=params,
        headers={"X-Api-Key": apiKey},
        timeout=REQUEST_TIMEOUT,
        )
    response.raise_for_status()
    

    try:
        result = response.json()
    except ValueError:
        raise RuntimeError(
            "EPA LEW service returned a non-JSON response."
        )

    return extract_r_factor(
        result
    )


# ---------------------------------------------------------------------------
# RUSLE L and S factors
# ---------------------------------------------------------------------------

def calculate_L_factor(
    slope_length_m,
    slope_percent
):
    """
    Calculate the RUSLE slope-length factor.

    This is a simplified scalar implementation.

    RUSLE2 itself uses more detailed slope geometry and
    segmentation. This implementation is intended as a
    field-level approximation.

    Lambda is converted to feet for the conventional
    USLE/RUSLE formulation.
    """

    slope_length_ft = (
        slope_length_m * 3.28084
    )

    # RUSLE exponent m depends on slope steepness.

    slope = slope_percent / 100.0

    beta = (
        (math.sin(math.atan(slope)) / 0.0896)
        / (3.0 * (math.sin(math.atan(slope)) ** 0.8) + 0.56)
    )

    m = beta / (1.0 + beta)
    L = (slope_length_ft / 72.6) ** m
    return L


def calculate_S_factor(
    slope_percent
):
    """
    Calculate RUSLE slope-steepness factor.
    Standard RUSLE approximation for slopes <= 9%.
    """
    if slope_percent < 9.0:
        S = (
            10.8 *
            math.sin(
                math.atan(
                    slope_percent / 100.0
                )
            )
            + 0.03
        )

    else:
        S = (
            16.8 *
            math.sin(
                math.atan(
                    slope_percent / 100.0
                )
            )
            - 0.50
        )

    return S


# ---------------------------------------------------------------------------
# RUSLE calculation
# ---------------------------------------------------------------------------

def calculate_rusle(
    r_factor,
    k_factor,
    slope_length_m,
    slope_percent,
    c_factor,
    p_factor
):
    """
    Calculate RUSLE soil loss.

        A = R * K * L * S * C * P
    """

    L = calculate_L_factor(slope_length_m,slope_percent)

    S = calculate_S_factor(slope_percent)

    A = (
        r_factor
        * k_factor
        * L
        * S
        * c_factor
        * p_factor
    )

    return {
        "R": r_factor,
        "K": k_factor,
        "L": L,
        "S": S,
        "C": c_factor,
        "P": p_factor,
        "A": A
    }


# ---------------------------------------------------------------------------
# Main RUSLE calculation
# ---------------------------------------------------------------------------

def calculate_rusle2(data):
    """
    Main calculation function.

    Supports:

        1. Point:
               latitude + longitude

        2. Field polygon:
               field_aoi GeoJSON

    Returns a JSON-compatible dictionary.
    """

    # ---------------------------------------------------------------
    # Validate common inputs
    # ---------------------------------------------------------------

    slope_percent = require_numeric(
        data,
        "slope_percent",
        0,
        100
    )

    slope_length_m = require_numeric(
        data,
        "slope_length_m",
        0.1
    )

    c_factor = require_numeric(
        data,
        "c_factor",
        0,
        1
    )

    p_factor = require_numeric(
        data,
        "p_factor",
        0,
        1
    )

    start_date = data.get(
        "start_date"
    )

    end_date = data.get(
        "end_date"
    )

    if not start_date:
        raise ValueError(
            "Missing start_date."
        )

    if not end_date:
        raise ValueError(
            "Missing end_date."
        )

    validate_dates(
        start_date,
        end_date
    )

    # ---------------------------------------------------------------
    # Get geometry
    # ---------------------------------------------------------------

    geometry = get_input_geometry(
        data
    )

    is_point = (
        geometry.geom_type == "Point"
    )

    # ---------------------------------------------------------------
    # Determine EPA location
    # ---------------------------------------------------------------

    centroid_lon, centroid_lat = (
        get_centroid_wgs84(
            geometry
        )
    )

    # ---------------------------------------------------------------
    # Retrieve EPA R factor
    # ---------------------------------------------------------------

    r_factor = get_epa_r_factor(
        centroid_lat,
        centroid_lon,
        start_date,
        end_date
    )

    # ---------------------------------------------------------------
    # Retrieve SSURGO map units
    # ---------------------------------------------------------------
    if is_point:
        mapunit_gdf = get_point_soil_data(geometry.y,geometry.x)
    else:
        mapunit_gdf = get_mapunit_polygons(geometry)

    if mapunit_gdf.empty:
        raise RuntimeError("No SSURGO map units were found.")

    # ---------------------------------------------------------------
    # Get mukeys
    # ---------------------------------------------------------------
    mukeys = (
        mapunit_gdf["mukey"]
        .dropna()
        .unique()
        .tolist()
    )

    if not mukeys:
        raise RuntimeError("No SSURGO mapunit keys were returned.")

    # ---------------------------------------------------------------
    # Retrieve SSURGO components
    # ---------------------------------------------------------------

    component_rows = get_components_for_mukeys(mukeys)

    if not component_rows:
        raise RuntimeError("No SSURGO component data were returned.")

    # ---------------------------------------------------------------
    # Calculate K
    # ---------------------------------------------------------------
    field_k, mapunit_results = calculate_field_weighted_k(mapunit_gdf,component_rows)

    # ---------------------------------------------------------------
    # Calculate RUSLE
    # ---------------------------------------------------------------
    rusle = calculate_rusle(
        r_factor=r_factor,
        k_factor=field_k,
        slope_length_m=slope_length_m,
        slope_percent=slope_percent,
        c_factor=c_factor,
        p_factor=p_factor
    )

    # ---------------------------------------------------------------
    # AOI area
    # ---------------------------------------------------------------
    if is_point:
        aoi_area_m2 = None

    else:
        aoi_area_m2 = (
            calculate_aoi_area_m2(
                geometry
            )
        )

    # ---------------------------------------------------------------
    # Build response
    # ---------------------------------------------------------------
    response = {

        "location": {
            "centroid": {
                "latitude": centroid_lat,
                "longitude": centroid_lon
            },

            "input_type": (
                "point"
                if is_point
                else "polygon"
            ),

            "area_m2": aoi_area_m2
        },

        "period": {
            "start_date": start_date,
            "end_date": end_date
        },

        "rusle": {
            "R": rusle["R"],
            "K": rusle["K"],
            "L": rusle["L"],
            "S": rusle["S"],
            "C": rusle["C"],
            "P": rusle["P"],
            "A": rusle["A"]
        },

        "inputs": {
            "slope_percent": slope_percent,
            "slope_length_m": slope_length_m,
            "c_factor": c_factor,
            "p_factor": p_factor
        },

        "soil": {
            "mapunit_count": len(
                mapunit_results
            ),

            "field_weighted_k": field_k,

            "mapunits": mapunit_results
        }
    }

    return response



# ---------------------------------------------------------------------------
# Health check
# ---------------------------------------------------------------------------
'''
@app.route(
    "/api/health",
    methods=["GET"]
)
def health():
    """
    Simple service health check.
    """

    return jsonify({
        "status": "ok",
        "service": "RUSLE2"
    })
'''

# ---------------------------------------------------------------------------
# Application entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    result = calculate_rusle2({
        "slope_percent":5,
        "slope_length_m":100,
        "c_factor":0.2,
        "p_factor":0.5,
        "start_date":"2026-01-01",
        "end_date":"2026-12-31",
        "field_aoi":{
            "type":"Polygon",
            "coordinates":[[[-120.61408681627364,44.46665444454507],[-120.65070802178235,44.46142730114549],[-120.65803212877364,44.487558576930795],
                            [-120.61408681627364,44.46665444454507]]]}}
    )
        
    ''' 
        
        {
        "latitude": 44.564568,
        "longitude": -123.262047,
        "slope_percent": 5.0,
        "slope_length_m": 100,
        "c_factor": 0.20,
        "p_factor": 0.50,
        "start_date": "2026-01-01",
        "end_date": "2026-12-31"
    }) '''
    print(result)
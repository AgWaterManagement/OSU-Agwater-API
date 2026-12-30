from pathlib import Path

import numpy as np
from scipy import optimize
import pandas as pd
import requests
from typing import Any, Dict, List, Optional

from shapely.geometry import shape, box, mapping
from shapely.ops import unary_union, transform
from pyproj import Transformer

from datetime import datetime
import math
import re
import xarray as xr

from flask import request, jsonify

def get_irrigation_data(params):
    return ''


# get et summary data for a given district and crop
def get_et_summary_data(district, crop):
    ''' 
    this function takes a district and crop as input and returns the summarized, binned ET data for that district and crop as a JSON object
    '''
    
    # load the summarized, binned  ET data
    df_et = pd.read_parquet("/OR_ET/or_field/summarized_fields_binned_ET_inches.parquet")
    print(f"Loaded summarized, binned ET data with {len(df_et)} rows and columns: {df_et.columns.tolist()}")

    # load the summarized, binned  PPT data
    df_ppt = pd.read_parquet("/OR_ET/or_field/summarized_fields_binned_PPT_inches.parquet")
    print(f"Loaded summarized, binned PPT data with {len(df_ppt)} rows and columns: {df_ppt.columns.tolist()}")
    
    # filter the data for the specified district and crop
    df_et = df_et[(df_et["CROP"] == crop) & (df_et["District"] == district)].reset_index(drop=True)
    df_ppt = df_ppt[(df_ppt["CROP"] == crop) & (df_ppt["District"] == district)].reset_index(drop=True)
    print(f"...filtered data has {len(df_et)} rows")
    
    if len(df_et) == 0:
        return(f"No data found for district {district} and crop {crop}")
    
        
    # return a json object that contains the binned means and counts for each month for the specified district and crop
    # the json object should contain two arrays: one for the binned values and one for the binned counts, with each array
    # containing 12 sub-arrays (one for each month) and each sub-array containing the binned means or counts for that month
    columns = df_et.columns.tolist()[3:]  # drop the MONTH column
    cEnd = int(len(columns)/2)+2  # the first half of the columns are the binned means and the second half are the binned counts, so we can use this to separate them
    
    result = {
        "district": district,
        "crop": crop,
        "units": "inches",
        "bin_labels": df_et.columns[3:cEnd+1].tolist(),  # the bin labels are the column names for the binned means and counts
        "et_bin_values": [],  # each bin is a list of the monthly values for that bin
        "et_bin_counts": [],  # each bin is a list of the monthly counts for that bin
        "ppt_bin_values": [],  # each bin is a list of the monthly values for that bin
        "ppt_bin_counts": []  # each bin is a list of the monthly counts for that bin
    }
    
    for column in columns:
        if column.endswith("count"):
            result["et_bin_counts"].append(df_et[column].values.tolist())
            result["ppt_bin_counts"].append(df_ppt[column].values.tolist())
        else:
            result["et_bin_values"].append(df_et[column].values.tolist())
            result["ppt_bin_values"].append(df_ppt[column].values.tolist())
        
    return result


SDA_WFS_URL = (
    "https://SDMDataAccess.sc.egov.usda.gov/"
    "Spatial/SDMWGS84Geographic.wfs"
)

SDA_TABULAR_URL = (
    "https://SDMDataAccess.sc.egov.usda.gov/"
    "Tabular/post.rest"
)

def _sda_query(sql: str, timeout: int = 30) -> List[Dict[str, Any]]:
    """
    Execute a SQL query against the USDA Soil Data Access service.
    Returns:
        List of dictionaries, one dictionary per returned row.
    """
    response = requests.post(
        SDA_TABULAR_URL,
        data={
            "SERVICE": "query",
            "REQUEST": "query",
            "QUERY": sql,
            "FORMAT": "JSON+COLUMNNAME"
        },
        timeout=timeout
    )
    response.raise_for_status()
    data = response.json()
    if not data:
        return []

    if isinstance(data, dict):
        data = data.get("Table", [])
    if not data:
        return []

    # First row contains column names
    columns = data[0]

    return [
        dict(zip(columns, row))
        for row in data[1:]
    ]


def _number(value: Any) -> Optional[float]:
    """Convert SDA numeric values to float or None."""
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def get_ssurgo_soil(
    latitude: float,
    longitude: float
) -> Dict[str, Any]:
    """
    Get SSURGO soil information for a latitude/longitude.

    Parameters
    ----------
    latitude : float
        WGS84 latitude in decimal degrees.

    longitude : float
        WGS84 longitude in decimal degrees.

    Returns
    -------
    dict
        Soil information including:

        - map unit
        - dominant soil component
        - soil taxonomy
        - hydrologic soil group
        - horizons
        - sand/silt/clay
        - texture class
        - field capacity
        - permanent wilting point
        - available water capacity
        - bulk density
        - hydraulic conductivity
        - organic matter
        - pH
        - rock fragments
        - K erosion factors
        - restrictive layers
    """
    # ------------------------------------------------------------
    # Validate coordinates
    # ------------------------------------------------------------
    if not isinstance(latitude, (int, float)):
        raise ValueError("Latitude must be numeric.")

    if not isinstance(longitude, (int, float)):
        raise ValueError("Longitude must be numeric.")

    if not -90 <= latitude <= 90:
        raise ValueError("Latitude must be between -90 and 90.")

    if not -180 <= longitude <= 180:
        raise ValueError("Longitude must be between -180 and 180.")

    # ------------------------------------------------------------
    # 1. Find SSURGO map unit (MUKEY)
    # ------------------------------------------------------------
    # WKT coordinates are longitude latitude
    point_wkt = f"POINT ({longitude} {latitude})"
    mukey_sql = f"""
        SELECT
            mukey,
            muname,
            musym,
            nationalmusym,
            mukind
        FROM mapunit
        WHERE mukey IN
        (
            SELECT *
            FROM SDA_Get_Mukey_from_intersection_with_WktWgs84(
                '{point_wkt}'
            )
        )
    """
    map_units = _sda_query(mukey_sql)
    if not map_units:
        return {
            "found": False,
            "latitude": latitude,
            "longitude": longitude,
            "message": "No SSURGO map unit found at this location."
        }

    map_unit = map_units[0]
    mukey = map_unit["mukey"]
    # ------------------------------------------------------------
    # 2. Get components and horizons
    # ------------------------------------------------------------
    # chtexturegrp can contain multiple records for one horizon.
    # Aggregate it first so that the horizon query does not
    # duplicate horizons.
    soil_sql = f"""
        SELECT

            mu.mukey,
            mu.muname,
            mu.musym,
            mu.nationalmusym,

            c.cokey,
            c.compname,
            c.comppct_r,
            c.majcompflag,
            c.taxorder,
            c.taxsubgrp,
            c.taxpartsize,
            c.hydgrp,
            c.hydricrating,

            ch.chkey,
            ch.hzname,
            ch.hzdept_r,
            ch.hzdepb_r,
            ch.sandtotal_r,
            ch.silttotal_r,
            ch.claytotal_r,
            ch.wthirdbar_r,
            ch.wfifteenbar_r,
            ch.awc_r,
            ch.wsatiated_r,
            ch.dbthirdbar_r,
            ch.ksat_r,
            ch.om_r,
            ch.ph1to1h2o_r,
            ch.cec7_r,
            ch.lep_r,
            ch.kwfact,
            ch.kffact,

            chtexture.texdesc
        FROM mapunit mu
        INNER JOIN component c ON mu.mukey = c.mukey
        INNER JOIN chorizon ch ON c.cokey = ch.cokey
        LEFT JOIN
        (
            SELECT
                chkey,
                MAX(texdesc) AS texdesc
            FROM chtexturegrp
            GROUP BY chkey
        ) chtexture
            ON ch.chkey = chtexture.chkey
        WHERE mu.mukey = '{mukey}'
        ORDER BY
            c.majcompflag DESC,
            c.comppct_r DESC,
            ch.hzdept_r
    """
    soil_rows = _sda_query(soil_sql)

    # ------------------------------------------------------------
    # 3. Get restrictive layers
    # ------------------------------------------------------------
    restriction_sql = f"""
        SELECT
            c.cokey,
            cr.reskind,
            cr.reshard,
            cr.resdept_r AS resdept
        FROM component c
        INNER JOIN corestrictions cr
            ON c.cokey = cr.cokey
        WHERE c.mukey = '{mukey}'
        ORDER BY
            c.cokey,
            cr.resdept_r
    """
    restriction_rows = _sda_query(restriction_sql)
    # ------------------------------------------------------------
    # 4. Organize restrictions by component
    # ------------------------------------------------------------
    restrictions_by_component = {}
    for row in restriction_rows:
        cokey = row["cokey"]
        restrictions_by_component.setdefault(
            cokey,
            []
        )
        restrictions_by_component[cokey].append({
            "kind": row["reskind"],
            "hardness": row["reshard"],
            "depth_cm": _number(row["resdept"])
        })

    # ------------------------------------------------------------
    # 5. Organize horizons by component
    # ------------------------------------------------------------
    components = {}
    for row in soil_rows:
        cokey = row["cokey"]
        if cokey not in components:
            components[cokey] = {
                "cokey": cokey,
                "name": row["compname"],
                "component_percent": _number(row["comppct_r"]),
                "major_component":
                    str(row["majcompflag"]).lower()
                    in ("yes", "y", "1", "true"),
                "soil_taxonomy": {
                    "order": row["taxorder"],
                    "subgroup": row["taxsubgrp"],
                    "particle_size":
                        row["taxpartsize"]
                },
                "hydrologic_soil_group": row["hydgrp"],
                "hydric_rating": row["hydricrating"],
                "horizons": [],
                "restrictive_layers":
                    restrictions_by_component.get(
                        cokey,
                        []
                    )
            }
        # --------------------------------------------------------
        # Horizon
        # --------------------------------------------------------
        horizon = {
            "name": row["hzname"],
            "depth": {
                "top_cm": _number(row["hzdept_r"]),
                "bottom_cm": _number(row["hzdepb_r"])
            },

            # ----------------------------------------------------
            # Texture
            # ----------------------------------------------------
            "texture": {
                "class": row["texdesc"],
                "sand_percent": _number(row["sandtotal_r"]),
                "silt_percent": _number(row["silttotal_r"]),
                "clay_percent": _number(row["claytotal_r"])
            },

            # ----------------------------------------------------
            # Soil water
            # ----------------------------------------------------
            "water": {
                # Approximate field capacity
                # represented by 1/3 bar water content
                "field_capacity_percent": _number(row["wthirdbar_r"]),
                # Permanent wilting point
                "wilting_point_percent": _number(row["wfifteenbar_r"]),
                # Available water capacity
                "awc_cm_per_cm": _number(row["awc_r"]),
                "saturated_water_percent": _number(row["wsatiated_r"])
            },

            # ----------------------------------------------------
            # Physical properties
            # ----------------------------------------------------
            "physical": {
                "bulk_density_g_cm3": _number(row["dbthirdbar_r"]),
                "ksat_um_sec": _number(row["ksat_r"]),
                "organic_matter_percent": _number(row["om_r"]),
                "ph": _number(row["ph1to1h2o_r"]),
                "cec_meq_100g": _number(row["cec7_r"]),
                "linear_extensibility_percent": _number(row["lep_r"])
            },

            # ----------------------------------------------------
            # Erosion
            # ----------------------------------------------------
            "erodibility": {
                "kw_factor": _number(row["kwfact"]),
                "kf_factor": _number(row["kffact"])
            }
        }
        components[cokey]["horizons"].append(horizon)

    # ------------------------------------------------------------
    # 6. Create final result
    # ------------------------------------------------------------
    component_list = list(components.values())

    # Determine dominant component
    dominant_component = None
    if component_list:
        major_components = [
            c for c in component_list
            if c["major_component"]
        ]

        if major_components:
            dominant_component = max(
                major_components,
                key=lambda c:
                    c["component_percent"] or 0
            )
        else:
            dominant_component = max(
                component_list,
                key=lambda c:
                    c["component_percent"] or 0
            )
    return {
        "found": True,
        "location": {
            "latitude": latitude,
            "longitude": longitude,
            "coordinate_system": "WGS84"
        },
        "map_unit": {
            "mukey": mukey,
            "name": map_unit["muname"],
            "symbol": map_unit["musym"],
            "national_symbol": map_unit["nationalmusym"],
            "kind": map_unit["mukind"]
        },
        "dominant_component": dominant_component,
        "components": component_list
    }


def _sda_tabular_query(sql, timeout=60):
    """
    Execute a SQL query against the USDA Soil Data Access
    tabular REST service.

    Returns
    -------
    list[dict]
        Query results as a list of dictionaries.
    """

    response = requests.post(
        SDA_TABULAR_URL,
        data={
            "SERVICE": "query",
            "REQUEST": "query",
            "QUERY": sql,
            "FORMAT": "JSON+COLUMNNAME"
        },
        timeout=timeout
    )

    response.raise_for_status()

    data = response.json()

    if "Table" not in data:
        return []

    table = data["Table"]

    if len(table) < 2:
        return []

    columns = table[0]

    rows = table[1:]

    return [
        dict(zip(columns, row))
        for row in rows
    ]


def _get_mapunit_polygons(
    min_lon,
    min_lat,
    max_lon,
    max_lat,
    timeout=120
):
    """
    Retrieve SSURGO map-unit polygons from the SDA WFS.

    Returns
    -------
    dict
        Dictionary keyed by MUKEY containing Shapely geometries.
    """

    params = {
        "SERVICE": "WFS",
        "VERSION": "1.0.0",
        "REQUEST": "GetFeature",
        "TYPENAME": "MapunitPoly",
        "BBOX": (
            f"{min_lon},{min_lat},"
            f"{max_lon},{max_lat}"
        ),
        "SRSNAME": "EPSG:4326",
        "OUTPUTFORMAT": "GML2",
        "MAXFEATURES": 250000
    }

    response = requests.get(
        SDA_WFS_URL,
        params=params,
        timeout=timeout
    )

    response.raise_for_status()

    # SDA WFS returns GML rather than GeoJSON, so use
    # geopandas/fiona to read it.
    return response.content


def get_ssurgo_mapunits_geojson(
    min_lon,
    min_lat,
    max_lon,
    max_lat,
    clip=True,
    timeout=120
):
    """
    Retrieve SSURGO soil map-unit polygons and attributes
    for a WGS84 bounding box.

    Parameters
    ----------
    min_lon : float
        Minimum longitude.

    min_lat : float
        Minimum latitude.

    max_lon : float
        Maximum longitude.

    max_lat : float
        Maximum latitude.

    clip : bool, default=True
        If True, clip returned polygons to the requested
        bounding box.

    timeout : int
        HTTP timeout in seconds.

    Returns
    -------
    dict
        GeoJSON FeatureCollection.

    Example
    -------
    geojson = get_ssurgo_mapunits_geojson(
        min_lon=-123.2,
        min_lat=44.0,
        max_lon=-123.0,
        max_lat=44.2
    )
    """

    # ---------------------------------------------------------
    # Validate bounding box
    # ---------------------------------------------------------

    if not (-180 <= min_lon <= 180):
        raise ValueError("min_lon must be between -180 and 180")

    if not (-180 <= max_lon <= 180):
        raise ValueError("max_lon must be between -180 and 180")

    if not (-90 <= min_lat <= 90):
        raise ValueError("min_lat must be between -90 and 90")

    if not (-90 <= max_lat <= 90):
        raise ValueError("max_lat must be between -90 and 90")

    if min_lon >= max_lon:
        raise ValueError("min_lon must be less than max_lon")

    if min_lat >= max_lat:
        raise ValueError("min_lat must be less than max_lat")

    bbox = box(
        min_lon,
        min_lat,
        max_lon,
        max_lat
    )

    # ---------------------------------------------------------
    # Retrieve polygon geometries
    # ---------------------------------------------------------

    gml_data = _get_mapunit_polygons(
        min_lon,
        min_lat,
        max_lon,
        max_lat,
        timeout=timeout
    )

    # ---------------------------------------------------------
    # Read GML
    #
    # GeoPandas/Fiona handles the GML returned by SDA.
    # ---------------------------------------------------------

    import geopandas as gpd
    from io import BytesIO

    gdf = gpd.read_file(
        BytesIO(gml_data),
        driver="GML"
    )

    if gdf.empty:
        return {
            "type": "FeatureCollection",
            "features": []
        }

    # Make sure geometry is WGS84
    if gdf.crs is not None:
        gdf = gdf.to_crs("EPSG:4326")

    # ---------------------------------------------------------
    # Find the MUKEY field.
    #
    # SDA field names can vary slightly depending on the
    # service version, so inspect several possibilities.
    # ---------------------------------------------------------

    mukey_field = None

    for field in [
        "mukey",
        "MUKEY",
        "MapUnitKey",
        "mapunitkey"
    ]:
        if field in gdf.columns:
            mukey_field = field
            break

    if mukey_field is None:
        raise RuntimeError(
            f"Could not find MUKEY field in SDA response. "
            f"Fields returned: {list(gdf.columns)}"
        )

    gdf["mukey"] = gdf[mukey_field].astype(str)

    # ---------------------------------------------------------
    # Retrieve map-unit attributes
    # ---------------------------------------------------------

    # Use DISTINCT because there may be multiple spatial
    # polygons associated with the same map unit.
    mukeys = gdf["mukey"].unique().tolist()

    if not mukeys:
        return {
            "type": "FeatureCollection",
            "features": []
        }

    # Avoid SQL injection by constructing the list entirely
    # from MUKEY values returned by SDA.
    mukey_sql = ",".join(
        f"'{m.replace(chr(39), chr(39) + chr(39))}'"
        for m in mukeys
    )

    sql = f"""
        SELECT
            mu.mukey,
            mu.musym,
            mu.muname,

            c.cokey,
            c.compname,
            c.comppct_r,
            c.majcompflag,
            c.hydgrp,

            horizon_factors.kwfact,
            horizon_factors.kffact

        FROM mapunit AS mu

        INNER JOIN component AS c
            ON c.mukey = mu.mukey
        LEFT JOIN
        (
            SELECT
                cokey,
                MAX(kwfact) AS kwfact,
                MAX(kffact) AS kffact
            FROM chorizon
            GROUP BY cokey
        ) AS horizon_factors
            ON horizon_factors.cokey = c.cokey

        WHERE mu.mukey IN ({mukey_sql})

        ORDER BY
            mu.mukey,
            c.comppct_r DESC
    """

    component_rows = _sda_tabular_query(
        sql,
        timeout=timeout
    )

    # ---------------------------------------------------------
    # Organize component information by MUKEY
    # ---------------------------------------------------------

    attributes = {}

    for row in component_rows:

        mukey = str(row["mukey"])

        if mukey not in attributes:

            attributes[mukey] = {
                "mukey": mukey,
                "musym": row.get("musym"),
                "muname": row.get("muname"),
                "components": []
            }

        component = {
            "cokey": row.get("cokey"),
            "name": row.get("compname"),
            "percentage": row.get("comppct_r"),
            "major_component": row.get("majcompflag"),
            "hydrologic_group": row.get("hydgrp"),
            "kw_factor": row.get("kwfact"),
            "kf_factor": row.get("kffact")
        }

        attributes[mukey]["components"].append(
            component
        )

    # ---------------------------------------------------------
    # Construct GeoJSON
    # ---------------------------------------------------------

    features = []

    for _, row in gdf.iterrows():

        mukey = str(row["mukey"])

        geom = row.geometry

        if geom is None or geom.is_empty:
            continue

        # Clip polygon to requested bounding box
        if clip:
            geom = geom.intersection(bbox)

        if geom.is_empty:
            continue

        attr = attributes.get(mukey)

        if attr is None:
            continue

        components = attr["components"]

        # -----------------------------------------------------
        # Calculate component-weighted properties
        #
        # These are useful when a map unit contains several
        # components.
        # -----------------------------------------------------

        total_pct = 0.0
        weighted_kw = 0.0
        weighted_kf = 0.0

        for component in components:

            pct = component["percentage"]

            if pct is None:
                continue

            try:
                pct = float(pct)
            except (TypeError, ValueError):
                continue

            total_pct += pct

            kw = component["kw_factor"]

            if kw is not None:
                try:
                    weighted_kw += pct * float(kw)
                except (TypeError, ValueError):
                    pass

            kf = component["kf_factor"]

            if kf is not None:
                try:
                    weighted_kf += pct * float(kf)
                except (TypeError, ValueError):
                    pass

        if total_pct > 0:

            weighted_kw /= total_pct
            weighted_kf /= total_pct

        else:

            weighted_kw = None
            weighted_kf = None

        # -----------------------------------------------------
        # Determine dominant component
        # -----------------------------------------------------

        dominant = None

        if components:

            sorted_components = sorted(
                components,
                key=lambda x: (
                    float(x["percentage"])
                    if x["percentage"] is not None
                    else 0
                ),
                reverse=True
            )

            dominant = sorted_components[0]

        # -----------------------------------------------------
        # Extract hydrologic groups
        # -----------------------------------------------------

        hydrologic_groups = sorted(
            list({
                c["hydrologic_group"]
                for c in components
                if c["hydrologic_group"]
            })
        )

        # -----------------------------------------------------
        # GeoJSON properties
        # -----------------------------------------------------

        properties = {
            "mukey": attr["mukey"],
            "musym": attr["musym"],
            "muname": attr["muname"],

            # Dominant component
            "dominant_component": (
                dominant["name"]
                if dominant else None
            ),

            "dominant_component_pct": (
                dominant["percentage"]
                if dominant else None
            ),

            "dominant_hydrologic_group": (
                dominant["hydrologic_group"]
                if dominant else None
            ),

            # All hydrologic groups occurring in map unit
            "hydrologic_groups": hydrologic_groups,

            # Component-weighted erodibility factors
            "weighted_kw_factor": weighted_kw,
            "weighted_kf_factor": weighted_kf,

            # Complete component information
            "components": components
        }

        feature = {
            "type": "Feature",
            "geometry": mapping(geom),
            "properties": properties
        }

        features.append(feature)

    # ---------------------------------------------------------
    # Return GeoJSON FeatureCollection
    # ---------------------------------------------------------

    return {
        "type": "FeatureCollection",
        "features": features
    }


    try:

        min_lon = float(request.args["min_lon"])
        min_lat = float(request.args["min_lat"])
        max_lon = float(request.args["max_lon"])
        max_lat = float(request.args["max_lat"])

        geojson = get_ssurgo_mapunits_geojson(
            min_lon=min_lon,
            min_lat=min_lat,
            max_lon=max_lon,
            max_lat=max_lat
        )

        return jsonify(geojson)

    except KeyError:
        return jsonify({
            "error": (
                "Required parameters: "
                "min_lon, min_lat, max_lon, max_lat"
            )
        }), 400

    except ValueError as e:
        return jsonify({
            "error": str(e)
        }), 400

    except requests.RequestException as e:
        return jsonify({
            "error": "USDA Soil Data Access request failed",
            "details": str(e)
        }), 502

    except Exception as e:
        return jsonify({
            "error": "Unable to retrieve soil map units",
            "details": str(e)
        }), 500




def get_precip_event(lat, lng, period_years=None) -> float:
    """Return the nearest-grid period-years precipitation return level in mm.
    period_years=None means use [2,5,10,25,50,100] year return levels."""
    if period_years is None:
        period_years = [2,5,10,25,50,100]
    else:
        period_years = [period_years]

    try:
        latitude = float(lat)
        longitude = float(lng)
    except (TypeError, ValueError) as exc:
        raise ValueError("lat and lng must be numeric coordinates.") from exc

    if not math.isfinite(latitude) or not math.isfinite(longitude):
        raise ValueError("lat and lng must be finite coordinates.")

    precips = []
    
    for period in period_years:
        dataset_path = (
            Path(__file__).resolve().parent.parent
            / "ag_wqplan"
            / "data"
            / f"oregon_precip_{period}yr_return_level.nc"
        )
        variable_name = "precipitation_amount_return_level"

        with xr.open_dataset(dataset_path) as dataset:
            if variable_name not in dataset:
                raise KeyError(
                    f"NetCDF file does not contain {variable_name!r}."
                )
            if "lat" not in dataset.coords or "lon" not in dataset.coords:
                raise KeyError("NetCDF file must contain 'lat' and 'lon' coordinates.")

            latitudes = dataset["lat"]
            longitudes = dataset["lon"]
            if not (
                float(latitudes.min()) <= latitude <= float(latitudes.max())
                and float(longitudes.min()) <= longitude <= float(longitudes.max())
            ):
                raise ValueError(
                    "Coordinates are outside the precipitation dataset bounds."
                )

            value = dataset[variable_name].sel(
                lat=latitude,
                lon=longitude,
                method="nearest",
            ).item()

        if not math.isfinite(float(value)):
            raise ValueError(
                "No precipitation value is available at the nearest grid cell."
            )
        precips.append(float(value))
        
    return precips


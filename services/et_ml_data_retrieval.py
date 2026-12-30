"""
SSURGO Soil Data Retrieval Service

Retrieves soil property data from the USDA Natural Resources Conservation Service
(NRCS) Soil Survey Geographic Database (SSURGO) via the Soil Data Access (SDA)
tabular REST API.

API documentation: https://sdmdataaccess.nrcs.usda.gov/WebServiceHelp.aspx
Query help:        https://sdmdataaccess.nrcs.usda.gov/QueryHelp.aspx
"""

import requests
from datetime import datetime

# USDA Soil Data Access tabular REST endpoint
_SDA_URL = "https://SDMDataAccess.sc.egov.usda.gov/Tabular/post.rest"


def _execute_sda_query(query: str) -> list:
    """
    Execute a SQL SELECT statement against the USDA Soil Data Access REST API.

    The SDA endpoint accepts POST requests with a query body and returns JSON
    in JSON+COLUMNNAME format, where the first row contains column names and
    subsequent rows contain data.

    Args:
        query: A valid SSURGO SQL SELECT statement.

    Returns:
        A list of dicts (one per result row) with column names as keys.
        Returns an empty list if the query produces no rows.

    Raises:
        requests.HTTPError: If the SDA API returns a non-2xx HTTP status.
        ValueError: If the API response cannot be parsed as expected JSON.
    """
    payload = {"query": query, "format": "JSON+COLUMNNAME"}
    response = requests.post(_SDA_URL, data=payload, timeout=30)
    response.raise_for_status()

    data = response.json()
    if not data or "Table" not in data:
        return []

    rows = data["Table"]
    if len(rows) < 2:          # First row is column headers; no data rows follow
        return []

    columns = rows[0]
    return [dict(zip(columns, row)) for row in rows[1:]]


def get_ssurgo_soil_data(lat: float, lon: float, date: str) -> dict:
    """
    Retrieve soil data from the USDA SSURGO API for a given location and date.

    Queries the USDA Soil Data Access (SDA) tabular REST service to return:
      - The soil map unit (mukey / muname) that intersects the supplied point.
      - The dominant soil component for that map unit, including taxonomy,
        drainage class, hydrologic group, and land capability class.
      - All soil components in the map unit with their percent composition.
      - Physical and chemical properties for each soil horizon (texture, AWC,
        Ksat, bulk density, organic matter, pH, CEC, and more).
      - Representative texture class for each horizon.
      - Seasonal data (flooding frequency, ponding frequency, and water-table
        depth) for the calendar month corresponding to `date`.

    SSURGO soil properties are spatially static; `date` is used only to select
    the appropriate month's seasonal (water-table / flooding / ponding) records.

    Args:
        lat:  Latitude in decimal degrees (WGS84 / EPSG:4326). Range: -90 to 90.
        lon:  Longitude in decimal degrees (WGS84 / EPSG:4326). Range: -180 to 180.
        date: ISO 8601 date string (``YYYY-MM-DD``). The month component is used
              to retrieve seasonal soil-moisture and flooding data.

    Returns:
        A dict with the following top-level keys:

        ``query_date``          (str)  – Echoed input date.
        ``query_month``         (str)  – Full month name derived from ``date``.
        ``coordinates``         (dict) – {``latitude``, ``longitude``}.
        ``map_unit``            (dict) – ``mukey``, ``muname``, ``musym``, ``acres``.
        ``dominant_component``  (dict) – Taxonomy, drainage class, slope, capability
                                         class, hydrologic group, etc.
        ``all_components``      (list) – All components in the map unit ordered by
                                         descending percent composition.
        ``horizons``            (list) – Per-horizon physical and chemical properties:
                                         depth (cm), sand/silt/clay (%), organic matter
                                         (%), bulk density (g/cm³), Ksat (μm/s), AWC
                                         (cm/cm), field capacity and wilting point
                                         (vol. fraction), pH, CEC (meq/100 g),
                                         EC (dS/m), SAR.
        ``surface_texture``     (list) – Representative texture class per horizon
                                         (USDA texture triangle class and description).
        ``seasonal_data``       (dict) – Month-specific records with flooding frequency,
                                         ponding frequency, and water-table depth (cm
                                         below surface) from the ``comonth`` and
                                         ``cosoilmoist`` SSURGO tables.

        If no SSURGO soil data exists at the supplied coordinates (e.g., open
        water), a dict containing only an ``"error"`` key is returned instead.

    Raises:
        ValueError: If ``lat`` or ``lon`` is outside its valid range, or if
                    ``date`` is not in ``YYYY-MM-DD`` format.
        requests.HTTPError: If the SDA API returns an HTTP error response.
    """
    # ------------------------------------------------------------------ #
    #  Input validation                                                    #
    # ------------------------------------------------------------------ #
    if not (-90.0 <= lat <= 90.0):
        raise ValueError(
            f"Latitude {lat} is outside the valid range -90 to 90."
        )
    if not (-180.0 <= lon <= 180.0):
        raise ValueError(
            f"Longitude {lon} is outside the valid range -180 to 180."
        )
    try:
        query_date = datetime.strptime(date, "%Y-%m-%d")
    except ValueError:
        raise ValueError(f"Date '{date}' must be in YYYY-MM-DD format.")

    # SSURGO monthseq: 1 = January … 12 = December
    month_seq = query_date.month

    # ------------------------------------------------------------------ #
    #  Step 1 – Resolve map unit key (mukey) from the supplied point       #
    #                                                                      #
    #  SDA_Get_Mukey_from_intersection_with_WktWgs84 is a Soil Data Access #
    #  table-valued function.  WKT point format is "point(<lon> <lat>)"   #
    #  (longitude first, per the WKT/WGS84 convention).                   #
    #  lat and lon have been validated as floats → safe for SQL embedding. #
    # ------------------------------------------------------------------ #
    mukey_query = f"""
        SELECT mu.mukey, mu.muname, mu.musym, mu.muacres
        FROM   SDA_Get_Mukey_from_intersection_with_WktWgs84(
                   'point({lon} {lat})'
               ) AS sda
        INNER JOIN mapunit AS mu ON mu.mukey = sda.mukey
    """
    mukey_rows = _execute_sda_query(mukey_query)
    if not mukey_rows:
        return {
            "error": f"No SSURGO soil map unit found at ({lat}, {lon}). "
                     "The coordinates may fall on open water or outside a "
                     "mapped soil survey area."
        }

    mu     = mukey_rows[0]
    mukey  = mu["mukey"]    # numeric string returned by SDA; safe for SQL
    muname = mu.get("muname")
    musym  = mu.get("musym")

    # ------------------------------------------------------------------ #
    #  Step 2 – Dominant (and all) component(s) for the map unit          #
    # ------------------------------------------------------------------ #
    component_query = f"""
        SELECT
            co.cokey,
            co.compname,
            co.comppct_r         AS component_pct,
            co.majcompflag       AS major_component,
            co.taxclname         AS taxonomic_class,
            co.taxorder          AS soil_order,
            co.taxsuborder       AS soil_suborder,
            co.taxgrtgroup       AS great_group,
            co.taxsubgrp         AS subgroup,
            co.drainagecl        AS drainage_class,
            co.hydgrp            AS hydrologic_group,
            co.slope_l           AS slope_low_pct,
            co.slope_r           AS slope_rep_pct,
            co.slope_h           AS slope_high_pct,
            co.elev_r            AS elevation_m,
            co.aspect_r          AS aspect_deg,
            co.frostfreedd_r     AS frost_free_days,
            co.tfact             AS t_factor,
            co.wei               AS wind_erod_index,
            co.weg               AS wind_erod_group,
            co.nirrcapcl         AS non_irr_cap_class,
            co.nirrcapscl        AS non_irr_cap_subclass,
            co.irrcapcl          AS irr_cap_class,
            co.irrcapscl         AS irr_cap_subclass,
            co.runoff            AS runoff_class
        FROM component AS co
        WHERE co.mukey = '{mukey}'
        ORDER BY
            CASE co.majcompflag WHEN 'Yes' THEN 0 ELSE 1 END,
            co.comppct_r DESC
    """
    component_rows = _execute_sda_query(component_query)
    if not component_rows:
        return {
            "map_unit": {"mukey": mukey, "muname": muname, "musym": musym},
            "error": "No component data found for this map unit."
        }

    dominant = component_rows[0]
    cokey    = dominant["cokey"]    # numeric string from SDA; safe for SQL

    # ------------------------------------------------------------------ #
    #  Step 3 – Soil horizons for the dominant component                  #
    #                                                                      #
    #  Key agronomic properties: AWC (cm/cm), Ksat (μm/s), texture,      #
    #  bulk density, organic matter, pH, CEC, field capacity (wthirdbar), #
    #  and wilting point (wfifteenbar).                                   #
    # ------------------------------------------------------------------ #
    horizon_query = f"""
        SELECT
            hz.chkey,
            hz.hzname,
            hz.hzdept_r          AS top_depth_cm,
            hz.hzdepb_r          AS bottom_depth_cm,
            hz.sandtotal_r       AS sand_pct,
            hz.silttotal_r       AS silt_pct,
            hz.claytotal_r       AS clay_pct,
            hz.om_r              AS organic_matter_pct,
            hz.dbthirdbar_r      AS bulk_density_g_cm3,
            hz.ksat_r            AS ksat_um_s,
            hz.awc_r             AS awc_cm_cm,
            hz.ph1to1h2o_r       AS pH,
            hz.cec7_r            AS cec_meq_100g,
            hz.ec_r              AS ec_ds_m,
            hz.sar_r             AS sar,
            hz.wthirdbar_r       AS field_capacity_vol_frac,
            hz.wfifteenbar_r     AS wilting_point_vol_frac,
            hz.texture,
            hz.texdesc
        FROM chorizon AS hz
        WHERE hz.cokey = '{cokey}'
        ORDER BY hz.hzdept_r ASC
    """
    horizon_rows = _execute_sda_query(horizon_query)

    # ------------------------------------------------------------------ #
    #  Step 4 – Representative texture class per horizon                  #
    # ------------------------------------------------------------------ #
    texture_query = f"""
        SELECT
            hz.chkey,
            hz.hzname,
            hz.hzdept_r  AS top_depth_cm,
            tg.texture,
            tg.texdesc,
            tg.texcl     AS texture_class,
            tg.lieutex   AS lieu_texture
        FROM chorizon AS hz
        INNER JOIN chtexturegrp AS tg
            ON  tg.chkey       = hz.chkey
            AND tg.rvindicator = 'Yes'
        WHERE hz.cokey = '{cokey}'
        ORDER BY hz.hzdept_r ASC
    """
    texture_rows = _execute_sda_query(texture_query)

    # ------------------------------------------------------------------ #
    #  Step 5 – Seasonal data for the month derived from `date`           #
    #                                                                      #
    #  comonth holds flooding / ponding frequency and duration by month.  #
    #  cosoilmoist holds depth-to-saturation (water-table proxy) by month #
    #  and moisture status.  Filtering to soimoiststat = 'Wet' isolates   #
    #  the saturated (water-table) layer; the shallowest such record      #
    #  represents the seasonal high water table for that month.           #
    # ------------------------------------------------------------------ #
    seasonal_query = f"""
        SELECT
            cm.monthseq,
            cm.month,
            cm.flodfreqcl        AS flooding_frequency,
            cm.floddurcl         AS flooding_duration,
            cm.pondfreqcl        AS ponding_frequency,
            cm.ponddurcl         AS ponding_duration,
            sm.soimoistdept_l    AS watertable_min_depth_cm,
            sm.soimoistdept_r    AS watertable_depth_cm,
            sm.soimoistdept_h    AS watertable_max_depth_cm,
            sm.soimoiststat      AS moisture_status
        FROM comonth AS cm
        LEFT JOIN cosoilmoist AS sm
            ON  sm.comonthkey  = cm.comonthkey
            AND sm.soimoiststat = 'Wet'
        WHERE cm.cokey    = '{cokey}'
          AND cm.monthseq = {month_seq}
    """
    seasonal_rows = _execute_sda_query(seasonal_query)

    # ------------------------------------------------------------------ #
    #  Assemble and return result                                          #
    # ------------------------------------------------------------------ #
    return {
        "query_date":  date,
        "query_month": query_date.strftime("%B"),
        "coordinates": {
            "latitude":  lat,
            "longitude": lon
        },
        "map_unit": {
            "mukey":  mukey,
            "muname": muname,
            "musym":  musym,
            "acres":  mu.get("muacres")
        },
        "dominant_component": dominant,
        "all_components":     component_rows,
        "horizons":           horizon_rows,
        "surface_texture":    texture_rows,
        "seasonal_data": {
            "month":     query_date.strftime("%B"),
            "month_seq": month_seq,
            "records":   seasonal_rows
        }
    }


if __name__ == "__main__":
    # Example usage
    # Provide the latitude, longitude, and date for which to retrieve soil data.
    # For this example, we'll use the coordinates for Corvallis, Oregon, and a date in June to get summer seasonal data.
    lat = 44.564568
    lon = -123.262047
    date = "2024-06-15"

    print(f"Retrieving SSURGO soil data for ({lat}, {lon}) on {date}...")
    soil_data = get_ssurgo_soil_data(lat, lon, date)
    print(soil_data)
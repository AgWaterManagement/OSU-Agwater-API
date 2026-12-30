"""
wotus_stats_speed_test.py

Compares the speed of retrieving and calculating WOTUS protected-stream and
protected-wetland statistics from three sources:

  1. AgWater purpose-built API  (single pre-aggregated request)
     - Streams : https://agwater.org:5556/wotus/streams
     - Wetlands: https://agwater.org:5556/wotus/wetlands

  2. ArcGIS REST API – server-side statistics (outStatistics queries)
     - Streams : NHD_Flowlines_HW / FeatureServer / 0
     - Wetlands: WOTUS_Wetlands_States_gdb / FeatureServer / 0

  3. ArcGIS REST API – raw data download + client-side calculation
     Same endpoints but fetches every record via pagination and aggregates locally.

Protection criteria applied in all three approaches:
  Streams  : (streamorde <= STREAM_ORDER) OR (totdasqkm >= DRAINAGE_AREA_THRESHOLD)
  Wetlands : (Near_Order >= NEAR_ORDER) AND (Near_Dist <= NEAR_DISTANCE_THRESHOLD)

Note: The AgWater API additionally supports derived filter fields (Human_Impact,
Wetland_Class, State_Wetland_Protection, Water_Regime_Code, etc.) that do not
exist as standalone columns in the raw ArcGIS feature layer, so those filters
are omitted from the ArcGIS approaches for a fair comparison.
"""

import json
import statistics
import time
import urllib3

import requests

# ─── Suppress SSL warnings when hitting the self-signed AgWater cert ──────────
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# =============================================================================
# Configuration
# =============================================================================

# ── Purpose-built AgWater API ─────────────────────────────────────────────────
AGWATER_BASE_URL    = "https://agwater.org:5556"
AGWATER_STREAMS_URL = f"{AGWATER_BASE_URL}/wotus/streams"
AGWATER_WETLANDS_URL= f"{AGWATER_BASE_URL}/wotus/wetlands"

# ── ArcGIS REST API ───────────────────────────────────────────────────────────
ARCGIS_STREAMS_URL  = (
    "https://services1.arcgis.com/CD5mKowwN6nIaqd8/arcgis/rest/services"
    "/NHD_Flowlines_HW/FeatureServer/0/query"
)
ARCGIS_WETLANDS_URL = (
    "https://services1.arcgis.com/CD5mKowwN6nIaqd8/arcgis/rest/services"
    "/WOTUS_Wetlands_States_gdb/FeatureServer/0/query"
)
ARCGIS_MAX_RECORDS = 2000   # service-level maxRecordCount

# ── Test parameters ───────────────────────────────────────────────────────────
TEST_STATE               = "OR"     # Oregon; ArcGIS wetlands layer is OR-only
STREAM_ORDER             = 3        # include streams with streamorde <= this
DRAINAGE_AREA_THRESHOLD  = 1.0      # include streams with totdasqkm  >= this (km²)
NEAR_ORDER               = 3        # wetland neighbour stream order >= this
NEAR_DISTANCE_THRESHOLD  = 150.0    # wetland distance to stream     <= this (m)
NUM_RUNS                 = 3        # timed repetitions per test


# =============================================================================
# Section 1 – AgWater purpose-built API helpers
# =============================================================================

def fetch_agwater_streams(
    state: str = TEST_STATE,
    stream_order: int = STREAM_ORDER,
    drainage_area_threshold: float = DRAINAGE_AREA_THRESHOLD,
) -> dict:
    """
    One-shot call to the AgWater /wotus/streams endpoint.
    Returns the parsed JSON response.
    """
    params = {
        "state": state,
        "stream_order": stream_order,
        "drainage_area_threshold": drainage_area_threshold,
    }
    resp = requests.get(AGWATER_STREAMS_URL, params=params, verify=False, timeout=180)
    resp.raise_for_status()
    return resp.json()


def fetch_agwater_wetlands(
    state: str = TEST_STATE,
    near_order: int = NEAR_ORDER,
    near_distance_threshold: float = NEAR_DISTANCE_THRESHOLD,
) -> dict:
    """
    One-shot call to the AgWater /wotus/wetlands endpoint.
    Returns the parsed JSON response.
    """
    params = {
        "state": state,
        "near_order": near_order,
        "near_distance_threshold": near_distance_threshold,
    }
    resp = requests.get(AGWATER_WETLANDS_URL, params=params, verify=False, timeout=180)
    resp.raise_for_status()
    return resp.json()


# =============================================================================
# Section 2 – ArcGIS REST API helpers (shared)
# =============================================================================

def _arcgis_get(url: str, params: dict) -> dict:
    """Thin wrapper: performs a GET, raises on HTTP error, checks for ArcGIS errors."""
    resp = requests.get(url, params=params, timeout=180)
    resp.raise_for_status()
    data = resp.json()
    if "error" in data:
        raise RuntimeError(f"ArcGIS error {data['error'].get('code')}: {data['error'].get('message')}")
    return data


def arcgis_statistics_query(
    url: str,
    where: str,
    stat_defs: list[dict],
    group_by: str | None = None,
) -> list[dict]:
    """
    Server-side aggregation via the ArcGIS outStatistics parameter.
    Returns a list of attribute dicts (one per group row).
    """
    params: dict = {
        "where": where,
        "outStatistics": json.dumps(stat_defs),
        "returnGeometry": "false",
        "f": "json",
    }
    if group_by:
        params["groupByFieldsForStatistics"] = group_by
    data = _arcgis_get(url, params)
    return [f["attributes"] for f in data.get("features", [])]


def arcgis_fetch_all_records(
    url: str,
    where: str,
    out_fields: list[str],
) -> list[dict]:
    """
    Paginate through all matching records from an ArcGIS FeatureServer endpoint.
    Returns a flat list of attribute dicts.
    """
    all_attrs: list[dict] = []
    offset = 0

    while True:
        params = {
            "where":             where,
            "outFields":         ",".join(out_fields),
            "returnGeometry":    "false",
            "f":                 "json",
            "resultOffset":      offset,
            "resultRecordCount": ARCGIS_MAX_RECORDS,
        }
        data    = _arcgis_get(url, params)
        features = data.get("features", [])
        all_attrs.extend(f["attributes"] for f in features)

        # Stop if fewer records than the page size, or server signals no more
        exceeded = data.get("exceededTransferLimit", False)
        if len(features) < ARCGIS_MAX_RECORDS and not exceeded:
            break
        if not features:
            break
        offset += ARCGIS_MAX_RECORDS

    return all_attrs


# =============================================================================
# Section 3 – ArcGIS Streams (server-side statistics)
# =============================================================================

def fetch_arcgis_streams_via_statistics(
    state: str = TEST_STATE,
    stream_order: int = STREAM_ORDER,
    drainage_area_threshold: float = DRAINAGE_AREA_THRESHOLD,
) -> dict:
    """
    Uses ArcGIS outStatistics to calculate stream totals and protected totals.
    Makes 4 requests:
      1. Total length/count for the state (all stream orders)
      2. Protected length/count (protection filter applied as WHERE clause)
      3. Total length/count grouped by streamorde
      4. Protected length/count grouped by streamorde
    """
    base_where      = f"State = '{state}'"
    protected_where = (
        f"State = '{state}' AND "
        f"(streamorde <= {stream_order} OR totdasqkm >= {drainage_area_threshold})"
    )

    # ---  overall totals  ---
    total_rows = arcgis_statistics_query(
        ARCGIS_STREAMS_URL, base_where,
        [
            {"statisticType": "sum",   "onStatisticField": "lengthkm", "outStatisticFieldName": "total_length"},
            {"statisticType": "count", "onStatisticField": "OBJECTID", "outStatisticFieldName": "total_count"},
        ],
    )
    total_length = (total_rows[0]["total_length"] or 0.0) if total_rows else 0.0
    total_count  = (total_rows[0]["total_count"]  or 0)   if total_rows else 0

    # ---  protected totals  ---
    prot_rows = arcgis_statistics_query(
        ARCGIS_STREAMS_URL, protected_where,
        [
            {"statisticType": "sum",   "onStatisticField": "lengthkm", "outStatisticFieldName": "prot_length"},
            {"statisticType": "count", "onStatisticField": "OBJECTID", "outStatisticFieldName": "prot_count"},
        ],
    )
    prot_length = (prot_rows[0]["prot_length"] or 0.0) if prot_rows else 0.0
    prot_count  = (prot_rows[0]["prot_count"]  or 0)   if prot_rows else 0

    # ---  totals grouped by stream order  ---
    total_by_order_rows = arcgis_statistics_query(
        ARCGIS_STREAMS_URL, base_where,
        [
            {"statisticType": "sum",   "onStatisticField": "lengthkm", "outStatisticFieldName": "total_length"},
            {"statisticType": "count", "onStatisticField": "OBJECTID", "outStatisticFieldName": "total_count"},
        ],
        group_by="streamorde",
    )
    prot_by_order_rows = arcgis_statistics_query(
        ARCGIS_STREAMS_URL, protected_where,
        [
            {"statisticType": "sum",   "onStatisticField": "lengthkm", "outStatisticFieldName": "prot_length"},
            {"statisticType": "count", "onStatisticField": "OBJECTID", "outStatisticFieldName": "prot_count"},
        ],
        group_by="streamorde",
    )

    by_stream_order: dict[str, dict] = {}
    for row in total_by_order_rows:
        order = str(int(row["streamorde"])) if row.get("streamorde") is not None else "none"
        by_stream_order.setdefault(order, {}).update(
            total_stream_order_length=row.get("total_length") or 0.0,
            total_stream_order_count =row.get("total_count")  or 0,
            query_stream_order_length=0.0,
            query_stream_order_count =0,
        )
    for row in prot_by_order_rows:
        order = str(int(row["streamorde"])) if row.get("streamorde") is not None else "none"
        by_stream_order.setdefault(order, {}).update(
            query_stream_order_length=row.get("prot_length") or 0.0,
            query_stream_order_count =row.get("prot_count")  or 0,
        )

    return {
        "total_stream_length": total_length,
        "total_stream_count":  total_count,
        "query_stream_length": prot_length,
        "query_stream_count":  prot_count,
        "by_stream_order":     by_stream_order,
    }


# =============================================================================
# Section 4 – ArcGIS Streams (raw data download + client-side calculation)
# =============================================================================

def fetch_arcgis_streams_via_raw_data(
    state: str = TEST_STATE,
    stream_order: int = STREAM_ORDER,
    drainage_area_threshold: float = DRAINAGE_AREA_THRESHOLD,
) -> dict:
    """
    Downloads every stream record for the state via paginated requests, then
    applies the protection filter and aggregates statistics client-side.
    """
    records = arcgis_fetch_all_records(
        ARCGIS_STREAMS_URL,
        where     = f"State = '{state}'",
        out_fields= ["lengthkm", "streamorde", "totdasqkm"],
    )

    total_length = sum(r.get("lengthkm") or 0.0 for r in records)
    total_count  = len(records)

    # Apply the same OR protection filter used by the AgWater API
    protected = [
        r for r in records
        if (r.get("streamorde") is not None and r["streamorde"] <= stream_order)
        or (r.get("totdasqkm")  is not None and r["totdasqkm"]  >= drainage_area_threshold)
    ]
    prot_length = sum(r.get("lengthkm") or 0.0 for r in protected)
    prot_count  = len(protected)

    # Group totals by stream order
    by_stream_order: dict[str, dict] = {}
    for r in records:
        order = str(int(r["streamorde"])) if r.get("streamorde") is not None else "none"
        entry = by_stream_order.setdefault(order, {
            "total_stream_order_length": 0.0,
            "total_stream_order_count":  0,
            "query_stream_order_length": 0.0,
            "query_stream_order_count":  0,
        })
        entry["total_stream_order_length"] += r.get("lengthkm") or 0.0
        entry["total_stream_order_count"]  += 1
    for r in protected:
        order = str(int(r["streamorde"])) if r.get("streamorde") is not None else "none"
        by_stream_order[order]["query_stream_order_length"] += r.get("lengthkm") or 0.0
        by_stream_order[order]["query_stream_order_count"]  += 1

    return {
        "total_stream_length":   total_length,
        "total_stream_count":    total_count,
        "query_stream_length":   prot_length,
        "query_stream_count":    prot_count,
        "by_stream_order":       by_stream_order,
        "_pages_fetched":        (len(records) // ARCGIS_MAX_RECORDS) + 1,
        "_records_downloaded":   len(records),
    }


# =============================================================================
# Section 5 – ArcGIS Wetlands (server-side statistics)
# =============================================================================

def fetch_arcgis_wetlands_via_statistics(
    state: str = TEST_STATE,
    near_order: int = NEAR_ORDER,
    near_distance_threshold: float = NEAR_DISTANCE_THRESHOLD,
) -> dict:
    """
    Uses ArcGIS outStatistics to calculate wetland totals and protected totals.
    Protection criterion that IS available in the raw ArcGIS layer:
      Near_Order >= near_order AND Near_Dist <= near_distance_threshold

    Note: Derived fields (Human_Impact, Wetland_Class, State_Wetland_Protection,
    Water_Regime_Code) are not present in the raw ArcGIS layer; they are
    pre-computed by the AgWater API. This comparison therefore omits those filters.
    """
    base_where      = f"State = '{state}'"
    protected_where = (
        f"State = '{state}' AND "
        f"Near_Order >= {near_order} AND Near_Dist <= {near_distance_threshold}"
    )

    # ---  overall totals  ---
    total_rows = arcgis_statistics_query(
        ARCGIS_WETLANDS_URL, base_where,
        [
            {"statisticType": "sum",   "onStatisticField": "ACRES",    "outStatisticFieldName": "total_area"},
            {"statisticType": "count", "onStatisticField": "OBJECTID", "outStatisticFieldName": "total_count"},
        ],
    )
    total_area  = (total_rows[0]["total_area"]  or 0.0) if total_rows else 0.0
    total_count = (total_rows[0]["total_count"] or 0)   if total_rows else 0

    # ---  protected totals  ---
    prot_rows = arcgis_statistics_query(
        ARCGIS_WETLANDS_URL, protected_where,
        [
            {"statisticType": "sum",   "onStatisticField": "ACRES",    "outStatisticFieldName": "prot_area"},
            {"statisticType": "count", "onStatisticField": "OBJECTID", "outStatisticFieldName": "prot_count"},
        ],
    )
    prot_area  = (prot_rows[0]["prot_area"]  or 0.0) if prot_rows else 0.0
    prot_count = (prot_rows[0]["prot_count"] or 0)   if prot_rows else 0

    # ---  grouped by WETLAND_TYPE  ---
    total_by_type_rows = arcgis_statistics_query(
        ARCGIS_WETLANDS_URL, base_where,
        [
            {"statisticType": "sum",   "onStatisticField": "ACRES",    "outStatisticFieldName": "total_area"},
            {"statisticType": "count", "onStatisticField": "OBJECTID", "outStatisticFieldName": "total_count"},
        ],
        group_by="WETLAND_TYPE",
    )
    prot_by_type_rows = arcgis_statistics_query(
        ARCGIS_WETLANDS_URL, protected_where,
        [
            {"statisticType": "sum",   "onStatisticField": "ACRES",    "outStatisticFieldName": "prot_area"},
            {"statisticType": "count", "onStatisticField": "OBJECTID", "outStatisticFieldName": "prot_count"},
        ],
        group_by="WETLAND_TYPE",
    )

    by_wetland_type: dict[str, dict] = {}
    for row in total_by_type_rows:
        wtype = str(row.get("WETLAND_TYPE") or "unknown")
        by_wetland_type.setdefault(wtype, {}).update(
            total_wetlands_type_area =row.get("total_area")  or 0.0,
            total_wetlands_type_count=row.get("total_count") or 0,
            query_wetlands_type_area =0.0,
            query_wetlands_type_count=0,
        )
    for row in prot_by_type_rows:
        wtype = str(row.get("WETLAND_TYPE") or "unknown")
        by_wetland_type.setdefault(wtype, {}).update(
            query_wetlands_type_area =row.get("prot_area")  or 0.0,
            query_wetlands_type_count=row.get("prot_count") or 0,
        )

    return {
        "total_wetlands_area":  total_area,
        "total_wetlands_count": total_count,
        "query_wetlands_area":  prot_area,
        "query_wetlands_count": prot_count,
        "by_wetland_type":      by_wetland_type,
    }


# =============================================================================
# Section 6 – ArcGIS Wetlands (raw data download + client-side calculation)
# =============================================================================

def fetch_arcgis_wetlands_via_raw_data(
    state: str = TEST_STATE,
    near_order: int = NEAR_ORDER,
    near_distance_threshold: float = NEAR_DISTANCE_THRESHOLD,
) -> dict:
    """
    Downloads every wetland record for the state via paginated requests, then
    applies the proximity-based protection filter and aggregates client-side.
    """
    records = arcgis_fetch_all_records(
        ARCGIS_WETLANDS_URL,
        where     = f"State = '{state}'",
        out_fields= ["ACRES", "WETLAND_TYPE", "Near_Order", "Near_Dist"],
    )

    total_area  = sum(r.get("ACRES") or 0.0 for r in records)
    total_count = len(records)

    protected = [
        r for r in records
        if (r.get("Near_Order") is not None and r["Near_Order"] >= near_order)
        and (r.get("Near_Dist") is not None and r["Near_Dist"] <= near_distance_threshold)
    ]
    prot_area  = sum(r.get("ACRES") or 0.0 for r in protected)
    prot_count = len(protected)

    by_wetland_type: dict[str, dict] = {}
    for r in records:
        wtype = str(r.get("WETLAND_TYPE") or "unknown")
        entry = by_wetland_type.setdefault(wtype, {
            "total_wetlands_type_area":  0.0,
            "total_wetlands_type_count": 0,
            "query_wetlands_type_area":  0.0,
            "query_wetlands_type_count": 0,
        })
        entry["total_wetlands_type_area"]  += r.get("ACRES") or 0.0
        entry["total_wetlands_type_count"] += 1
    for r in protected:
        wtype = str(r.get("WETLAND_TYPE") or "unknown")
        by_wetland_type[wtype]["query_wetlands_type_area"]  += r.get("ACRES") or 0.0
        by_wetland_type[wtype]["query_wetlands_type_count"] += 1

    return {
        "total_wetlands_area":   total_area,
        "total_wetlands_count":  total_count,
        "query_wetlands_area":   prot_area,
        "query_wetlands_count":  prot_count,
        "by_wetland_type":       by_wetland_type,
        "_pages_fetched":        (len(records) // ARCGIS_MAX_RECORDS) + 1,
        "_records_downloaded":   len(records),
    }


# =============================================================================
# Section 7 – Timing utilities
# =============================================================================

def timed_runs(fn, label: str, runs: int = NUM_RUNS, **kwargs) -> tuple[dict | None, dict]:
    """
    Execute *fn* up to *runs* times, collect wall-clock durations, and return
    (last_successful_result, timing_stats_dict).
    """
    durations: list[float] = []
    result    = None
    errors:   list[str]   = []

    print(f"\n  ▶  {label}  ({runs} run(s))")
    for i in range(1, runs + 1):
        try:
            t0      = time.perf_counter()
            result  = fn(**kwargs)
            elapsed = time.perf_counter() - t0
            durations.append(elapsed)
            print(f"       run {i}: {elapsed:7.3f}s")
        except Exception as exc:
            errors.append(str(exc))
            print(f"       run {i}: ERROR – {exc}")

    timing: dict = {"successful_runs": len(durations), "errors": errors}
    if durations:
        timing.update(
            min   = min(durations),
            max   = max(durations),
            mean  = statistics.mean(durations),
            median= statistics.median(durations),
        )
        if len(durations) > 1:
            timing["stdev"] = statistics.stdev(durations)

    return result, timing


# =============================================================================
# Section 8 – Display helpers
# =============================================================================

_W = 60   # column width for divider lines


def _divider(char: str = "─") -> str:
    return "  " + char * _W


def print_timing_block(label: str, t: dict) -> None:
    print()
    print(_divider())
    print(f"  Timing: {label}")
    print(_divider())
    if t["successful_runs"]:
        print(f"    Successful runs : {t['successful_runs']} / {NUM_RUNS}")
        print(f"    Min             : {t['min']:.3f}s")
        print(f"    Max             : {t['max']:.3f}s")
        print(f"    Mean            : {t['mean']:.3f}s")
        print(f"    Median          : {t['median']:.3f}s")
        if "stdev" in t:
            print(f"    Std dev         : {t['stdev']:.3f}s")
    for err in t["errors"]:
        print(f"    ERROR           : {err}")


def print_stream_result(label: str, result: dict | None) -> None:
    if result is None:
        print(f"  {label}: no result (all runs failed)")
        return
    d = result.get("data", result)
    print(f"\n  Result – {label}:")
    print(f"    Total length     : {d.get('total_stream_length', 'N/A'):.2f} km")
    print(f"    Total count      : {d.get('total_stream_count',  'N/A')}")
    print(f"    Protected length : {d.get('query_stream_length', 'N/A'):.2f} km")
    print(f"    Protected count  : {d.get('query_stream_count',  'N/A')}")
    if "_records_downloaded" in d:
        print(f"    Records DL'd     : {d['_records_downloaded']:,}  "
              f"(pages: {d.get('_pages_fetched', '?')})")


def print_wetland_result(label: str, result: dict | None) -> None:
    if result is None:
        print(f"  {label}: no result (all runs failed)")
        return
    d = result.get("data", result)
    print(f"\n  Result – {label}:")
    print(f"    Total area       : {d.get('total_wetlands_area',  'N/A'):.2f} acres")
    print(f"    Total count      : {d.get('total_wetlands_count', 'N/A')}")
    print(f"    Protected area   : {d.get('query_wetlands_area',  'N/A'):.2f} acres")
    print(f"    Protected count  : {d.get('query_wetlands_count', 'N/A')}")
    if "_records_downloaded" in d:
        print(f"    Records DL'd     : {d['_records_downloaded']:,}  "
              f"(pages: {d.get('_pages_fetched', '?')})")


def print_comparison(section: str, timings: dict[str, dict]) -> None:
    """Print a ranked speed table for the three approaches."""
    print()
    print(_divider("═"))
    print(f"  Speed Comparison – {section}")
    print(_divider("═"))

    valid = {k: v for k, v in timings.items() if v["successful_runs"] > 0}
    if not valid:
        print("  No successful runs.")
        return

    ranked = sorted(valid.items(), key=lambda kv: kv[1]["mean"])
    fastest_mean = ranked[0][1]["mean"]

    for rank, (name, t) in enumerate(ranked, start=1):
        mean = t["mean"]
        factor = f"  ({mean / fastest_mean:.1f}×)" if rank > 1 else "  (fastest)"
        print(f"    {rank}. {name:<42} {mean:7.3f}s{factor}")

    for name, t in timings.items():
        if t["successful_runs"] == 0:
            print(f"       {name}: FAILED")


# =============================================================================
# Section 9 – Main
# =============================================================================

def main() -> None:
    print("=" * (_W + 2))
    print("  WOTUS Statistics Retrieval Speed Test")
    print("=" * (_W + 2))
    print(f"  State                   : {TEST_STATE}")
    print(f"  Stream protection       : streamorde <= {STREAM_ORDER}  OR  "
          f"totdasqkm >= {DRAINAGE_AREA_THRESHOLD} km²")
    print(f"  Wetland protection      : Near_Order >= {NEAR_ORDER}  AND  "
          f"Near_Dist <= {NEAR_DISTANCE_THRESHOLD} m")
    print(f"  Timed runs per test     : {NUM_RUNS}")
    print()
    print("  Note: ArcGIS wetlands layer (WOTUS_Wetlands_States_gdb) is")
    print("  Oregon-specific. For a like-for-like comparison, state=OR is")
    print("  used for both streams and wetlands.")
    print("=" * (_W + 2))

    # ── STREAMS ──────────────────────────────────────────────────────────────
    print(f"\n{'─' * (_W + 4)}")
    print("  STREAMS")
    print(f"{'─' * (_W + 4)}")

    kw_streams = dict(
        state=TEST_STATE,
        stream_order=STREAM_ORDER,
        drainage_area_threshold=DRAINAGE_AREA_THRESHOLD,
    )

    r_aw_s,  t_aw_s  = timed_runs(fetch_agwater_streams,                "AgWater API – Streams",                    **kw_streams)
    r_ag_ss, t_ag_ss = timed_runs(fetch_arcgis_streams_via_statistics,  "ArcGIS (server-side stats) – Streams",     **kw_streams)
    r_ag_rs, t_ag_rs = timed_runs(fetch_arcgis_streams_via_raw_data,    "ArcGIS (raw data download) – Streams",     **kw_streams)

    print_timing_block("AgWater API – Streams",                    t_aw_s)
    print_timing_block("ArcGIS (server-side statistics) – Streams",t_ag_ss)
    print_timing_block("ArcGIS (raw data download) – Streams",     t_ag_rs)

    print_stream_result("AgWater API",              r_aw_s)
    print_stream_result("ArcGIS – server-side stats", r_ag_ss)
    print_stream_result("ArcGIS – raw data",          r_ag_rs)

    print_comparison("Streams", {
        "AgWater API":                   t_aw_s,
        "ArcGIS – server-side stats":    t_ag_ss,
        "ArcGIS – raw data download":    t_ag_rs,
    })

    # ── WETLANDS ─────────────────────────────────────────────────────────────
    print(f"\n{'─' * (_W + 4)}")
    print("  WETLANDS")
    print(f"{'─' * (_W + 4)}")

    kw_wetlands = dict(
        state=TEST_STATE,
        near_order=NEAR_ORDER,
        near_distance_threshold=NEAR_DISTANCE_THRESHOLD,
    )

    r_aw_w,  t_aw_w  = timed_runs(fetch_agwater_wetlands,               "AgWater API – Wetlands",                   **kw_wetlands)
    r_ag_sw, t_ag_sw = timed_runs(fetch_arcgis_wetlands_via_statistics, "ArcGIS (server-side stats) – Wetlands",    **kw_wetlands)
    r_ag_rw, t_ag_rw = timed_runs(fetch_arcgis_wetlands_via_raw_data,   "ArcGIS (raw data download) – Wetlands",    **kw_wetlands)

    print_timing_block("AgWater API – Wetlands",                    t_aw_w)
    print_timing_block("ArcGIS (server-side statistics) – Wetlands",t_ag_sw)
    print_timing_block("ArcGIS (raw data download) – Wetlands",     t_ag_rw)

    print_wetland_result("AgWater API",               r_aw_w)
    print_wetland_result("ArcGIS – server-side stats", r_ag_sw)
    print_wetland_result("ArcGIS – raw data",          r_ag_rw)

    print_comparison("Wetlands", {
        "AgWater API":                   t_aw_w,
        "ArcGIS – server-side stats":    t_ag_sw,
        "ArcGIS – raw data download":    t_ag_rw,
    })

    # ── OVERALL TABLE ─────────────────────────────────────────────────────────
    print(f"\n{'=' * (_W + 4)}")
    print("  OVERALL TIMING TABLE")
    print(f"{'=' * (_W + 4)}")

    all_timings = [
        ("AgWater API – Streams",                   t_aw_s),
        ("ArcGIS server-side stats – Streams",      t_ag_ss),
        ("ArcGIS raw data download – Streams",      t_ag_rs),
        ("AgWater API – Wetlands",                  t_aw_w),
        ("ArcGIS server-side stats – Wetlands",     t_ag_sw),
        ("ArcGIS raw data download – Wetlands",     t_ag_rw),
    ]

    print(f"\n  {'Test':<48} {'Mean':>8}  {'Min':>8}  {'Max':>8}  {'Runs':>6}")
    print(f"  {'─'*48}  {'─'*8}  {'─'*8}  {'─'*8}  {'─'*6}")
    for name, t in all_timings:
        if t["successful_runs"]:
            print(
                f"  {name:<48} {t['mean']:>8.3f}s {t['min']:>8.3f}s "
                f"{t['max']:>8.3f}s {t['successful_runs']:>5}/{NUM_RUNS}"
            )
        else:
            print(f"  {name:<48} {'FAILED':>8}")

    print(f"\n{'=' * (_W + 4)}")
    print("  Test complete.")
    print(f"{'=' * (_W + 4)}")


if __name__ == "__main__":
    main()


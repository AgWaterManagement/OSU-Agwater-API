"""
Vegetated Filter Strip (VFS) preliminary design module.

Core calculations:
- RUSLE sheet/rill erosion
- Component/area-weighted SSURGO K factor
- Sediment delivery and width-based screening retention
- SCS Curve Number event runoff
- Green-Ampt infiltration screening
- Manning wide-sheet-flow hydraulics and boundary shear
- Separate dissolved and sediment-associated pollutant treatment
- Design checks, warnings, and structured results

External data integration:
Pass `soil_lookup` and/or `r_factor_lookup` callables. These adapters can wrap
the user's existing SSURGO SDA / EPA LEW Flask service code. This module
intentionally does not assume undocumented external API response schemas.

This is a preliminary planning tool, not a substitute for NRCS CPS 393,
site-specific hydrologic/hydraulic design, or a calibrated water-quality model.
All calculations use SI units internally.
"""

from __future__ import annotations

import math
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple


SoilLookup = Callable[[Optional[float], Optional[float], Optional[dict]], dict]
RFactorLookup = Callable[[Optional[float], Optional[float], Optional[dict]], float]


def _positive(name: str, value: Optional[float], allow_zero: bool = False) -> None:
    if value is None:
        return
    if not math.isfinite(float(value)):
        raise ValueError(f"{name} must be finite.")
    if value < 0 or (value == 0 and not allow_zero):
        qualifier = "non-negative" if allow_zero else "positive"
        raise ValueError(f"{name} must be {qualifier}.")


def _clamp(value: float, lower: float = 0.0, upper: float = 1.0) -> float:
    return max(lower, min(upper, value))


def _weighted_k(components: Sequence[dict]) -> Tuple[float, List[dict]]:
    """
    Calculate area/component-weighted K.

    Each component must contain:
      k_factor: RUSLE K
      area_fraction: fraction or percentage of AOI

    `area_fraction` values are normalized, so either fractions or percentages
    are accepted, provided all values use the same convention.
    """
    if not components:
        raise ValueError("soil_components cannot be empty.")

    weights = []
    for i, component in enumerate(components):
        k = float(component["k_factor"])
        weight = float(component["area_fraction"])
        if k < 0 or weight < 0:
            raise ValueError("K factors and component weights cannot be negative.")
        weights.append((k, weight, component.get("name", f"component_{i + 1}")))

    total_weight = sum(w for _, w, _ in weights)
    if total_weight <= 0:
        raise ValueError("Soil component weights must sum to a positive value.")

    normalized = [
        {
            "name": name,
            "k_factor": k,
            "input_weight": w,
            "normalized_weight": w / total_weight,
            "weighted_k_contribution": k * w / total_weight,
        }
        for k, w, name in weights
    ]
    k_weighted = sum(x["weighted_k_contribution"] for x in normalized)
    return k_weighted, normalized


def rusle_ls_factor(slope_pct: float, slope_length_m: float) -> Dict[str, float]:
    """Compute a standard RUSLE-style L*S factor from uniform slope inputs."""
    if slope_pct <= 0 or slope_length_m <= 0:
        raise ValueError("Slope and slope length must be positive.")

    theta = math.atan(slope_pct / 100.0)
    sin_theta = math.sin(theta)

    beta = (sin_theta / 0.0896) / (
        3.0 * sin_theta ** 0.8 + 0.56
    )
    m = beta / (1.0 + beta)
    l_factor = (slope_length_m / 22.13) ** m

    # RUSLE slope-steepness equations, with slope expressed as angle.
    if slope_pct < 9.0:
        s_factor = 10.8 * sin_theta + 0.03
    else:
        s_factor = 16.8 * sin_theta - 0.50

    return {
        "L_factor": l_factor,
        "S_factor": s_factor,
        "LS_factor": l_factor * s_factor,
        "slope_exponent_m": m,
    }


def estimate_sediment_retention(width_m: float) -> float:
    """
    Preliminary width-performance screening curve.

    Based on the planning values in the supplied VFS draft:
      20 ft -> 70% sediment retention
      30 ft -> 80% sediment retention

    Linear interpolation is used below/between these points and the curve is
    capped at 80%. This is not a calibrated or universally applicable model.
    """
    width_ft = width_m / 0.3048
    if width_ft <= 0:
        return 0.0
    if width_ft < 20.0:
        return 0.70 * width_ft / 20.0
    if width_ft <= 30.0:
        return 0.70 + 0.01 * (width_ft - 20.0)
    return 0.80


def width_for_target_retention(
    target_efficiency: float,
    minimum_width_m: float,
) -> Tuple[Optional[float], str]:
    """Invert the preliminary screening curve, respecting minimum width."""
    if not 0 <= target_efficiency <= 1:
        raise ValueError("target_sediment_removal must be between 0 and 1.")
    if target_efficiency > 0.80:
        return None, (
            "The screening curve supports no target above 80%; use a "
            "site-specific calibrated model or additional BMPs."
        )

    if target_efficiency <= 0.70:
        width_ft = max(20.0, 20.0 * target_efficiency / 0.70)
    else:
        width_ft = 20.0 + (target_efficiency - 0.70) / 0.01

    return max(width_ft * 0.3048, minimum_width_m), (
        "Preliminary width based on minimum-width criteria and the "
        "draft's width-based sediment-retention screening values."
    )


def scs_cn_runoff(
    rainfall_mm: float,
    curve_number: float,
    initial_abstraction_ratio: float = 0.2,
) -> Dict[str, float]:
    """SCS Curve Number event runoff depth and volume per unit area."""
    if rainfall_mm < 0:
        raise ValueError("Rainfall cannot be negative.")
    if not 0 < curve_number <= 100:
        raise ValueError("Curve number must be in (0, 100].")
    if not 0 <= initial_abstraction_ratio <= 1:
        raise ValueError("Initial abstraction ratio must be between 0 and 1.")

    s_mm = 25400.0 / curve_number - 254.0
    ia_mm = initial_abstraction_ratio * s_mm
    runoff_mm = (
        (rainfall_mm - ia_mm) ** 2 / (rainfall_mm + (1 - initial_abstraction_ratio) * s_mm)
        if rainfall_mm > ia_mm else 0.0
    )
    return {
        "potential_retention_S_mm": s_mm,
        "initial_abstraction_Ia_mm": ia_mm,
        "runoff_depth_mm": runoff_mm,
    }


def green_ampt_infiltration_depth(
    duration_hr: float,
    saturated_hydraulic_conductivity_mm_hr: float,
    wetting_front_suction_mm: float,
    moisture_deficit: float,
) -> float:
    """
    Estimate cumulative ponded Green-Ampt infiltration depth (mm).

    Solves:
      F - A*ln(1 + F/A) = Ks*t
      A = psi * delta_theta

    This is a screening calculation assuming ponded conditions and uniform
    soil properties. Actual infiltration is capped by available runoff later.
    """
    if duration_hr < 0 or saturated_hydraulic_conductivity_mm_hr < 0:
        raise ValueError("Duration and saturated conductivity cannot be negative.")
    if wetting_front_suction_mm < 0:
        raise ValueError("Wetting-front suction cannot be negative.")
    if not 0 <= moisture_deficit <= 1:
        raise ValueError("Moisture deficit must be between 0 and 1.")

    ks_t = saturated_hydraulic_conductivity_mm_hr * duration_hr
    a = wetting_front_suction_mm * moisture_deficit

    if duration_hr == 0 or ks_t == 0:
        return 0.0
    if a <= 1e-12:
        return ks_t

    # Monotonic bisection solution. Upper bound is deliberately generous.
    lo = 0.0
    hi = max(ks_t + a * 20.0, 1.0)

    def residual(f: float) -> float:
        return f - a * math.log1p(f / a) - ks_t

    while residual(hi) < 0:
        hi *= 2.0
        if hi > 1e9:
            raise RuntimeError("Green-Ampt solution failed to bracket.")

    for _ in range(100):
        mid = 0.5 * (lo + hi)
        if residual(mid) > 0:
            hi = mid
        else:
            lo = mid
    return 0.5 * (lo + hi)


def wide_sheet_flow_hydraulics(
    flow_m3_s: float,
    contour_length_m: float,
    slope_pct: float,
    manning_n: float,
) -> Dict[str, Optional[float]]:
    """
    Approximate uniform wide-sheet flow across a vegetated strip.

    q = Q / contour_length
    q = (1/n) * y^(5/3) * S^(1/2)
    V = q/y
    tau = rho*g*y*S

    This is a screening estimate, not a 2-D flow-distribution model.
    """
    if flow_m3_s < 0 or contour_length_m <= 0 or manning_n <= 0:
        raise ValueError("Flow must be nonnegative; length and Manning n positive.")
    if slope_pct <= 0:
        return {
            "unit_discharge_m2_s": None,
            "flow_depth_m": None,
            "velocity_m_s": None,
            "boundary_shear_pa": None,
            "note": "Positive VFS slope is required for this uniform-flow estimate.",
        }

    slope = slope_pct / 100.0
    q = flow_m3_s / contour_length_m
    if q == 0:
        return {
            "unit_discharge_m2_s": 0.0,
            "flow_depth_m": 0.0,
            "velocity_m_s": 0.0,
            "boundary_shear_pa": 0.0,
            "note": "No event runoff was estimated.",
        }

    depth = ((q * manning_n) / math.sqrt(slope)) ** (3.0 / 5.0)
    velocity = q / depth
    shear = 1000.0 * 9.80665 * depth * slope

    return {
        "unit_discharge_m2_s": q,
        "flow_depth_m": depth,
        "velocity_m_s": velocity,
        "boundary_shear_pa": shear,
        "note": "Wide, uniform sheet-flow approximation.",
    }


def design_vegetated_filter_strip(
    *,
    field_area_ha: float,
    field_slope_pct: float,
    field_slope_length_m: float,
    C_factor: float,
    P_factor: float = 1.0,
    R_factor: Optional[float] = None,
    K_factor: Optional[float] = None,
    soil_components: Optional[Sequence[dict]] = None,

    # Optional location/AOI and data adapters
    latitude: Optional[float] = None,
    longitude: Optional[float] = None,
    field_aoi: Optional[dict] = None,
    soil_lookup: Optional[SoilLookup] = None,
    r_factor_lookup: Optional[RFactorLookup] = None,

    # VFS geometry
    vfs_width_m: Optional[float] = None,
    vfs_length_m: Optional[float] = None,
    vfs_slope_pct: Optional[float] = None,

    # Sediment generation/delivery
    sediment_delivery_ratio: float = 0.50,
    target_sediment_removal: float = 0.70,
    dissolved_pollutants: bool = False,

    # Event hydrology
    design_storm_mm: Optional[float] = None,
    curve_number: Optional[float] = None,
    storm_duration_hr: Optional[float] = None,
    initial_abstraction_ratio: float = 0.2,

    # Soil hydraulic inputs; may be populated by soil_lookup
    saturated_hydraulic_conductivity_mm_hr: Optional[float] = None,
    wetting_front_suction_mm: Optional[float] = None,
    initial_moisture_content: Optional[float] = None,
    saturated_moisture_content: Optional[float] = None,
    moisture_deficit: Optional[float] = None,

    # Flow/vegetation inputs
    manning_n: float = 0.24,
    vegetation_type: str = "Dense perennial grasses/sedges",
    vegetation_cover_pct: float = 90.0,
    sheet_flow: bool = True,
    allowable_shear_stress_pa: Optional[float] = None,
    max_hydraulic_loading_mm: Optional[float] = None,

    # Pollutant concentrations are event-mean concentrations in mg/L.
    # Each pollutant can specify dissolved_fraction (0..1), or
    # particulate_fraction (0..1). If neither is supplied, dissolved_fraction
    # defaults to 0.5 and is explicitly reported as an assumption.
    pollutant_concentrations: Optional[Dict[str, Any]] = None,
    dissolved_infiltration_removal_efficiency: float = 0.50,
    dissolved_vegetation_uptake_efficiency: float = 0.10,

    # Design criteria
    min_sediment_width_m: float = 20 * 0.3048,
    min_dissolved_width_m: float = 30 * 0.3048,
    min_vfs_slope_pct: float = 1.0,
    max_vfs_slope_pct: float = 5.0,
    minimum_vegetation_cover_pct: float = 80.0,
    location: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Design and evaluate a vegetated filter strip.

    Required:
      field_area_ha, field_slope_pct, field_slope_length_m, C_factor

    Provide either:
      R_factor directly, or r_factor_lookup callback
      K_factor directly, soil_components, or soil_lookup callback

    `soil_lookup(latitude, longitude, field_aoi)` should return a dictionary
    containing any available fields:
      K_factor, soil_components, curve_number,
      saturated_hydraulic_conductivity_mm_hr,
      wetting_front_suction_mm,
      initial_moisture_content, saturated_moisture_content,
      moisture_deficit

    `r_factor_lookup(latitude, longitude, field_aoi)` returns a numeric
    annual R factor. These callbacks can wrap the existing SSURGO / EPA LEW
    integration without coupling this calculator to a particular API schema.

    For an AOI, field_area_ha must be supplied as the correctly projected
    polygon area. This function does not calculate geodesic polygon area.
    """

    # ----------------------- Basic validation -----------------------
    for name, value in {
        "field_area_ha": field_area_ha,
        "field_slope_pct": field_slope_pct,
        "field_slope_length_m": field_slope_length_m,
        "manning_n": manning_n,
    }.items():
        _positive(name, value)

    for name, value in {
        "C_factor": C_factor,
        "P_factor": P_factor,
        "sediment_delivery_ratio": sediment_delivery_ratio,
        "target_sediment_removal": target_sediment_removal,
        "vegetation_cover_pct": vegetation_cover_pct / 100.0,
        "dissolved_infiltration_removal_efficiency":
            dissolved_infiltration_removal_efficiency,
        "dissolved_vegetation_uptake_efficiency":
            dissolved_vegetation_uptake_efficiency,
        "initial_abstraction_ratio": initial_abstraction_ratio,
    }.items():
        if not 0 <= value <= 1:
            raise ValueError(f"{name} must be between 0 and 1.")

    if C_factor > 1 or P_factor > 1:
        raise ValueError("C_factor and P_factor must be between 0 and 1.")
    if vegetation_cover_pct > 100:
        raise ValueError("vegetation_cover_pct must be between 0 and 100.")
    if (latitude is None) != (longitude is None):
        raise ValueError("Supply both latitude and longitude, or neither.")
    if field_aoi is not None and latitude is not None:
        raise ValueError("Supply field_aoi or latitude/longitude, not both.")

    # ----------------------- Retrieve soil data ---------------------
    soil_data: Dict[str, Any] = {}
    if soil_lookup is not None:
        soil_data = soil_lookup(latitude, longitude, field_aoi) or {}
        if not isinstance(soil_data, dict):
            raise TypeError("soil_lookup must return a dictionary.")

    # Explicit user inputs take precedence over retrieved data.
    if K_factor is None:
        K_factor = soil_data.get("K_factor")
    if soil_components is None:
        soil_components = soil_data.get("soil_components")

    if curve_number is None:
        curve_number = soil_data.get("curve_number")
    if saturated_hydraulic_conductivity_mm_hr is None:
        saturated_hydraulic_conductivity_mm_hr = soil_data.get(
            "saturated_hydraulic_conductivity_mm_hr"
        )
    if wetting_front_suction_mm is None:
        wetting_front_suction_mm = soil_data.get("wetting_front_suction_mm")
    if initial_moisture_content is None:
        initial_moisture_content = soil_data.get("initial_moisture_content")
    if saturated_moisture_content is None:
        saturated_moisture_content = soil_data.get("saturated_moisture_content")
    if moisture_deficit is None:
        moisture_deficit = soil_data.get("moisture_deficit")

    component_weights = None
    if soil_components:
        weighted_k, component_weights = _weighted_k(soil_components)
        if K_factor is None:
            K_factor = weighted_k

    # ----------------------- Retrieve R factor ----------------------
    if R_factor is None and r_factor_lookup is not None:
        R_factor = float(r_factor_lookup(latitude, longitude, field_aoi))
    if R_factor is None:
        raise ValueError("Provide R_factor or an r_factor_lookup callback.")
    if K_factor is None:
        raise ValueError(
            "Provide K_factor, soil_components, or a soil_lookup callback "
            "that returns one of these."
        )

    _positive("R_factor", R_factor, allow_zero=True)
    _positive("K_factor", K_factor, allow_zero=True)

    # ----------------------- RUSLE erosion --------------------------
    ls = rusle_ls_factor(field_slope_pct, field_slope_length_m)
    soil_loss_t_ha_yr = (
        R_factor * K_factor * ls["LS_factor"] * C_factor * P_factor
    )
    gross_erosion_t_yr = soil_loss_t_ha_yr * field_area_ha
    delivered_sediment_t_yr = gross_erosion_t_yr * sediment_delivery_ratio

    # ----------------------- Width sizing ---------------------------
    minimum_width = (
        min_dissolved_width_m if dissolved_pollutants
        else min_sediment_width_m
    )
    recommended_width, width_note = width_for_target_retention(
        target_sediment_removal, minimum_width
    )
    selected_width = vfs_width_m if vfs_width_m is not None else recommended_width
    if selected_width is not None:
        _positive("vfs_width_m", selected_width)
        sediment_efficiency = estimate_sediment_retention(selected_width)
        retained_sediment_t_yr = delivered_sediment_t_yr * sediment_efficiency
        exported_sediment_t_yr = delivered_sediment_t_yr - retained_sediment_t_yr
    else:
        sediment_efficiency = None
        retained_sediment_t_yr = None
        exported_sediment_t_yr = None

    if vfs_length_m is not None:
        _positive("vfs_length_m", vfs_length_m)
    if vfs_slope_pct is not None:
        _positive("vfs_slope_pct", vfs_slope_pct, allow_zero=True)

    vfs_area_m2 = (
        selected_width * vfs_length_m
        if selected_width is not None and vfs_length_m is not None
        else None
    )
    area_ratio = (
        field_area_ha * 10000.0 / vfs_area_m2
        if vfs_area_m2 and vfs_area_m2 > 0 else None
    )

    # ----------------------- Event runoff ---------------------------
    runoff = None
    runoff_volume_m3 = None
    average_inflow_m3_s = None
    if design_storm_mm is not None:
        _positive("design_storm_mm", design_storm_mm, allow_zero=True)
        if curve_number is None:
            raise ValueError(
                "curve_number is required for event runoff. Supply it or "
                "retrieve it through soil_lookup."
            )
        runoff = scs_cn_runoff(
            design_storm_mm, float(curve_number), initial_abstraction_ratio
        )
        runoff_volume_m3 = (
            runoff["runoff_depth_mm"] / 1000.0 * field_area_ha * 10000.0
        )
        if storm_duration_hr is not None:
            _positive("storm_duration_hr", storm_duration_hr)
            average_inflow_m3_s = runoff_volume_m3 / (
                storm_duration_hr * 3600.0
            )

    # ----------------------- Green-Ampt infiltration ----------------
    infiltration = None
    infiltration_volume_m3 = None
    excess_runoff_m3 = None
    infiltrated_fraction = None

    green_ampt_inputs_available = all(
        x is not None for x in (
            storm_duration_hr,
            saturated_hydraulic_conductivity_mm_hr,
            wetting_front_suction_mm,
            moisture_deficit,
        )
    )

    if runoff_volume_m3 is not None and vfs_area_m2 is not None:
        if green_ampt_inputs_available:
            _positive("storm_duration_hr", storm_duration_hr)
            _positive(
                "saturated_hydraulic_conductivity_mm_hr",
                saturated_hydraulic_conductivity_mm_hr,
                allow_zero=True,
            )
            _positive(
                "wetting_front_suction_mm", wetting_front_suction_mm,
                allow_zero=True,
            )
            f_capacity_mm = green_ampt_infiltration_depth(
                storm_duration_hr,
                saturated_hydraulic_conductivity_mm_hr,
                wetting_front_suction_mm,
                moisture_deficit,
            )
            runoff_loading_mm = runoff_volume_m3 / vfs_area_m2 * 1000.0
            infiltrated_depth_mm = min(f_capacity_mm, runoff_loading_mm)
            infiltration_volume_m3 = (
                infiltrated_depth_mm / 1000.0 * vfs_area_m2
            )
            excess_runoff_m3 = max(
                0.0, runoff_volume_m3 - infiltration_volume_m3
            )
            infiltrated_fraction = (
                infiltration_volume_m3 / runoff_volume_m3
                if runoff_volume_m3 > 0 else 0.0
            )
            infiltration = {
                "method": "Green-Ampt cumulative infiltration screening",
                "potential_infiltration_capacity_mm": f_capacity_mm,
                "runoff_hydraulic_loading_mm": runoff_loading_mm,
                "infiltrated_depth_mm": infiltrated_depth_mm,
                "infiltrated_volume_m3": infiltration_volume_m3,
                "excess_surface_runoff_m3": excess_runoff_m3,
                "infiltrated_fraction_of_runoff": infiltrated_fraction,
            }
        else:
            infiltration = {
                "method": "Not calculated",
                "note": (
                    "Provide storm duration, saturated hydraulic conductivity, "
                    "wetting-front suction, and moisture deficit."
                ),
            }

    # ----------------------- Hydraulic sheet-flow screening --------
    hydraulics = None
    if (
        average_inflow_m3_s is not None
        and vfs_length_m is not None
        and vfs_slope_pct is not None
        and selected_width is not None
    ):
        hydraulics = wide_sheet_flow_hydraulics(
            average_inflow_m3_s,
            vfs_length_m,
            vfs_slope_pct,
            manning_n,
        )
        hydraulics["average_inflow_m3_s"] = average_inflow_m3_s
        hydraulics["manning_n"] = manning_n
        hydraulics["vegetation_type"] = vegetation_type

    hydraulic_loading_mm = (
        runoff_volume_m3 / vfs_area_m2 * 1000.0
        if runoff_volume_m3 is not None and vfs_area_m2 else None
    )

    # ----------------------- Pollutant mass balance -----------------
    pollutant_results: Dict[str, Any] = {}
    pollutant_assumptions: List[str] = []

    if pollutant_concentrations and runoff_volume_m3 is not None:
        for name, raw in pollutant_concentrations.items():
            if isinstance(raw, (int, float)):
                concentration = float(raw)
                dissolved_fraction = 0.5
                fraction_source = "assumed 0.5 dissolved / 0.5 particulate"
                pollutant_assumptions.append(
                    f"{name}: dissolved fraction defaulted to 0.5; "
                    "provide dissolved_fraction for a site-specific split."
                )
            elif isinstance(raw, dict):
                concentration = float(raw["concentration_mg_L"])
                if "dissolved_fraction" in raw:
                    dissolved_fraction = float(raw["dissolved_fraction"])
                    fraction_source = "user-supplied dissolved_fraction"
                elif "particulate_fraction" in raw:
                    dissolved_fraction = 1.0 - float(raw["particulate_fraction"])
                    fraction_source = "user-supplied particulate_fraction"
                else:
                    dissolved_fraction = 0.5
                    fraction_source = "assumed 0.5 dissolved / 0.5 particulate"
                    pollutant_assumptions.append(
                        f"{name}: dissolved fraction defaulted to 0.5."
                    )
            else:
                raise TypeError(
                    f"{name} must be a concentration or a dictionary."
                )

            if concentration < 0 or not 0 <= dissolved_fraction <= 1:
                raise ValueError(
                    f"Invalid concentration or dissolved fraction for {name}."
                )

            total_load_kg = concentration * runoff_volume_m3 / 1000.0
            dissolved_load_kg = total_load_kg * dissolved_fraction
            particulate_load_kg = total_load_kg - dissolved_load_kg

            # Particulate-associated treatment follows the estimated
            # sediment retention efficiency. This assumes pollutant mass
            # is associated with retained sediment; enrichment is not modeled.
            if sediment_efficiency is not None:
                particulate_removed_kg = (
                    particulate_load_kg * sediment_efficiency
                )
            else:
                particulate_removed_kg = None

            # Dissolved treatment: infiltration-mediated retention plus
            # vegetation uptake applied to the non-infiltrated fraction.
            if infiltrated_fraction is not None:
                dissolved_efficiency = _clamp(
                    infiltrated_fraction *
                    dissolved_infiltration_removal_efficiency
                    + (1.0 - infiltrated_fraction) *
                    dissolved_vegetation_uptake_efficiency
                )
                dissolved_removed_kg = (
                    dissolved_load_kg * dissolved_efficiency
                )
            else:
                dissolved_efficiency = None
                dissolved_removed_kg = None

            total_removed_kg = (
                particulate_removed_kg + dissolved_removed_kg
                if particulate_removed_kg is not None
                and dissolved_removed_kg is not None
                else None
            )

            pollutant_results[name] = {
                "event_mean_concentration_mg_L": concentration,
                "dissolved_fraction": dissolved_fraction,
                "fraction_source": fraction_source,
                "incoming_total_load_kg": total_load_kg,
                "incoming_dissolved_load_kg": dissolved_load_kg,
                "incoming_particulate_load_kg": particulate_load_kg,
                "particulate_removal_efficiency": sediment_efficiency,
                "particulate_removed_kg": particulate_removed_kg,
                "dissolved_removal_efficiency": dissolved_efficiency,
                "dissolved_removed_kg": dissolved_removed_kg,
                "total_removed_kg": total_removed_kg,
                "total_exported_kg": (
                    total_load_kg - total_removed_kg
                    if total_removed_kg is not None else None
                ),
                "status": (
                    "Estimated with supplied fractions and screening efficiencies"
                    if total_removed_kg is not None
                    else "Partial estimate; infiltration or sediment treatment unavailable"
                ),
            }

    # ----------------------- Design tests ---------------------------
    tests: Dict[str, dict] = {}

    tests["minimum_width"] = {
        "pass": selected_width is not None and selected_width >= minimum_width,
        "actual_m": selected_width,
        "required_m": minimum_width,
        "description": "Minimum planning width for selected treatment objective.",
    }
    tests["sediment_retention_target"] = {
        "pass": (
            sediment_efficiency is not None
            and sediment_efficiency >= target_sediment_removal
        ),
        "actual": sediment_efficiency,
        "target": target_sediment_removal,
        "description": "Preliminary width-based sediment retention screening.",
    }

    max_allowed_vfs_slope = min(
        max_vfs_slope_pct, 0.5 * field_slope_pct
    )
    tests["vfs_slope"] = {
        "pass": (
            vfs_slope_pct is not None
            and min_vfs_slope_pct <= vfs_slope_pct <= max_allowed_vfs_slope
        ),
        "actual_pct": vfs_slope_pct,
        "minimum_pct": min_vfs_slope_pct,
        "maximum_pct": max_allowed_vfs_slope,
        "description": (
            "Draft screening criterion: 1-5% and no more than half "
            "the contributing-field slope."
        ),
    }
    tests["sheet_flow"] = {
        "pass": bool(sheet_flow),
        "actual": bool(sheet_flow),
        "description": "Runoff should enter as distributed sheet flow.",
    }
    tests["vegetation_cover"] = {
        "pass": vegetation_cover_pct >= minimum_vegetation_cover_pct,
        "actual_pct": vegetation_cover_pct,
        "minimum_pct": minimum_vegetation_cover_pct,
        "description": "Preliminary vegetation establishment criterion.",
    }
    tests["field_slope_screening"] = {
        "pass": field_slope_pct <= 10.0,
        "actual_pct": field_slope_pct,
        "screening_limit_pct": 10.0,
        "description": "Above 10%, consider additional erosion controls and design review.",
    }

    if hydraulic_loading_mm is not None and max_hydraulic_loading_mm is not None:
        tests["hydraulic_loading"] = {
            "pass": hydraulic_loading_mm <= max_hydraulic_loading_mm,
            "actual_mm": hydraulic_loading_mm,
            "maximum_mm": max_hydraulic_loading_mm,
            "description": "Runoff volume divided by VFS plan area.",
        }

    if hydraulics and allowable_shear_stress_pa is not None:
        actual_shear = hydraulics.get("boundary_shear_pa")
        tests["boundary_shear"] = {
            "pass": actual_shear is not None and actual_shear <= allowable_shear_stress_pa,
            "actual_pa": actual_shear,
            "allowable_pa": allowable_shear_stress_pa,
            "description": "Uniform sheet-flow shear compared with user-supplied allowable shear.",
        }

    if infiltration and infiltration.get("excess_surface_runoff_m3") is not None:
        tests["infiltration_capacity"] = {
            "pass": infiltration["excess_surface_runoff_m3"] <= 1e-9,
            "excess_runoff_m3": infiltration["excess_surface_runoff_m3"],
            "description": "Whether estimated Green-Ampt capacity accommodates event runoff.",
        }

    # ----------------------- Warnings / recommendations ------------
    warnings: List[str] = []
    recommendations: List[str] = []

    if not sheet_flow:
        warnings.append(
            "Concentrated flow is indicated. The strip should not be relied "
            "upon until runoff is redistributed, typically with a level spreader."
        )
    if field_slope_pct > 10:
        warnings.append(
            "Field slope exceeds 10%; wider VFS and complementary erosion "
            "controls may be necessary."
        )
    if target_sediment_removal > 0.80:
        warnings.append(
            "Requested sediment-retention target exceeds the screening "
            "curve's 80% ceiling."
        )
    if selected_width is not None and sediment_efficiency is not None:
        if sediment_efficiency < target_sediment_removal:
            warnings.append("Selected width does not meet the screening sediment target.")
    if vfs_slope_pct is None:
        warnings.append("VFS slope was not supplied; slope compliance is unknown.")
    if vfs_length_m is None:
        warnings.append("VFS contour length was not supplied; area and hydraulic checks are incomplete.")
    if runoff_volume_m3 is not None and not green_ampt_inputs_available:
        warnings.append(
            "Green-Ampt infiltration was not calculated because one or more "
            "soil hydraulic inputs are missing."
        )
    if excess_runoff_m3 is not None and excess_runoff_m3 > 0:
        warnings.append(
            "Estimated event runoff exceeds Green-Ampt infiltration capacity; "
            "provide a safe overflow/bypass route and evaluate downstream effects."
        )
    if hydraulics and hydraulics.get("flow_depth_m") is not None:
        if hydraulics["velocity_m_s"] > 0.3:
            warnings.append(
                "Estimated sheet-flow velocity exceeds 0.3 m/s; review "
                "vegetation resistance, erosion potential, and flow distribution."
            )
    if pollutant_assumptions:
        warnings.extend(pollutant_assumptions)

    recommendations.extend([
        "Maintain dense, continuous perennial vegetation and protect the strip from traffic and livestock.",
        "Inspect after major storms for rills, gullies, sediment berms, and concentrated inflow.",
        "Remove accumulated sediment before it causes ponding or redirects flow.",
        "Use complementary source-control practices where field erosion or nutrient loading is high.",
    ])
    if not sheet_flow:
        recommendations.append("Install or evaluate a level spreader before the VFS.")
    if excess_runoff_m3 is not None and excess_runoff_m3 > 0:
        recommendations.append(
            "Evaluate a stabilized overflow path, greater filter area, "
            "additional infiltration measures, or upstream runoff reduction."
        )
    if selected_width is None:
        recommendations.append(
            "Set a design width and evaluate a site-specific treatment model."
        )

    failed_tests = [name for name, result in tests.items() if not result["pass"]]
    def _test_has_measurement(result: dict) -> bool:
        measurement_keys = (
            "actual", "actual_pct", "actual_m", "actual_mm",
            "actual_pa", "excess_runoff_m3", "inflow_m3",
        )
        return any(result.get(key) is not None for key in measurement_keys)

    unknown_tests = [
        name for name, result in tests.items()
        if not _test_has_measurement(result)
    ]

    if unknown_tests:
        overall_status = "INCOMPLETE - INPUTS REQUIRED"
    elif failed_tests:
        overall_status = "REVIEW REQUIRED"
    else:
        overall_status = "PASS - PRELIMINARY SCREENING ONLY"

    # ----------------------- Structured return ---------------------
    return {
        "design_inputs": {
            "location": location,
            "spatial_input": {
                "latitude": latitude,
                "longitude": longitude,
                "field_aoi_supplied": field_aoi is not None,
                "field_area_ha": field_area_ha,
            },
            "field": {
                "slope_pct": field_slope_pct,
                "slope_length_m": field_slope_length_m,
                "R_factor": R_factor,
                "K_factor": K_factor,
                "C_factor": C_factor,
                "P_factor": P_factor,
                "soil_components": list(soil_components) if soil_components else None,
            },
            "filter_strip": {
                "specified_width_m": vfs_width_m,
                "selected_width_m": selected_width,
                "length_m": vfs_length_m,
                "slope_pct": vfs_slope_pct,
                "vegetation_type": vegetation_type,
                "vegetation_cover_pct": vegetation_cover_pct,
                "manning_n": manning_n,
                "sheet_flow": sheet_flow,
            },
            "sediment": {
                "delivery_ratio": sediment_delivery_ratio,
                "target_retention": target_sediment_removal,
            },
            "event": {
                "design_storm_mm": design_storm_mm,
                "curve_number": curve_number,
                "duration_hr": storm_duration_hr,
            },
            "soil_hydraulics": {
                "saturated_hydraulic_conductivity_mm_hr":
                    saturated_hydraulic_conductivity_mm_hr,
                "wetting_front_suction_mm": wetting_front_suction_mm,
                "initial_moisture_content": initial_moisture_content,
                "saturated_moisture_content": saturated_moisture_content,
                "moisture_deficit": moisture_deficit,
            },
            "pollutant_concentrations": pollutant_concentrations,
        },
        "design_outputs": {
            "recommended_width_m": recommended_width,
            "recommended_width_ft": (
                recommended_width / 0.3048 if recommended_width is not None else None
            ),
            "selected_width_m": selected_width,
            "selected_width_ft": (
                selected_width / 0.3048 if selected_width is not None else None
            ),
            "width_basis": width_note,
            "vfs_area_m2": vfs_area_m2,
            "field_to_vfs_area_ratio": area_ratio,
            "rusle": {
                **ls,
                "annual_soil_loss_t_ha_yr": soil_loss_t_ha_yr,
                "gross_annual_erosion_t_yr": gross_erosion_t_yr,
                "weighted_K_components": component_weights,
            },
            "sediment": {
                "annual_delivered_sediment_t_yr": delivered_sediment_t_yr,
                "estimated_retention_efficiency": sediment_efficiency,
                "annual_retained_sediment_t_yr": retained_sediment_t_yr,
                "annual_exported_sediment_t_yr": exported_sediment_t_yr,
            },
            "runoff": {
                **(runoff or {}),
                "event_runoff_volume_m3": runoff_volume_m3,
                "average_inflow_rate_m3_s": average_inflow_m3_s,
                "hydraulic_loading_mm": hydraulic_loading_mm,
            },
            "infiltration": infiltration,
            "hydraulics": hydraulics,
            "pollutants": pollutant_results,
        },
        "design_tests": tests,
        "overall_status": overall_status,
        "failed_tests": failed_tests,
        "warnings": warnings,
        "recommendations": recommendations,
        "calculation_notes": [
            "RUSLE estimates long-term average annual sheet and rill erosion, not event sediment yield.",
            "The sediment delivery ratio is an explicit user input; no universal SDR is inferred.",
            "The width-retention curve is a preliminary screening relationship based on the supplied draft and is capped at 80%.",
            "SCS Curve Number runoff is an event-volume estimate and does not provide a peak hydrograph.",
            "Green-Ampt assumes ponded, homogeneous infiltration; it is not a layered-soil or transient surface-water routing model.",
            "Manning hydraulics assume uniform wide sheet flow distributed along the full contour length.",
            "Pollutant removal separates dissolved and particulate fractions. Particulate removal follows estimated sediment retention; dissolved removal uses user-specified infiltration and vegetation attenuation assumptions.",
            "No phosphorus saturation, nutrient release, groundwater transport, or pollutant transformation kinetics are modeled.",
            "A passing result means preliminary screening checks passed, not that the design is certified or field-validated.",
        ],
    }


if __name__ == "__main__":
    # Illustrative western Oregon example. Replace all assumed values with
    # site-specific measurements, mapped soil data, and design criteria.
    example = design_vegetated_filter_strip(
        field_area_ha=8.0,
        field_slope_pct=6.0,
        field_slope_length_m=100.0,
        R_factor=400.0,
        K_factor=0.32,
        C_factor=0.15,
        P_factor=1.0,
        vfs_width_m=9.144,       # 30 ft
        vfs_length_m=150.0,
        vfs_slope_pct=2.0,
        sediment_delivery_ratio=0.50,
        target_sediment_removal=0.80,
        dissolved_pollutants=True,
        design_storm_mm=50.0,
        curve_number=85.0,
        storm_duration_hr=6.0,
        saturated_hydraulic_conductivity_mm_hr=10.0,
        wetting_front_suction_mm=110.0,
        moisture_deficit=0.20,
        manning_n=0.24,
        vegetation_cover_pct=95.0,
        sheet_flow=True,
        max_hydraulic_loading_mm=50.0,
        pollutant_concentrations={
            "Total Nitrogen": {
                "concentration_mg_L": 5.0,
                "dissolved_fraction": 0.70,
            },
            "Total Phosphorus": {
                "concentration_mg_L": 0.5,
                "dissolved_fraction": 0.40,
            },
            "TSS": {
                "concentration_mg_L": 200.0,
                "dissolved_fraction": 0.0,
            },
        },
    )

    from pprint import pprint
    pprint(example)

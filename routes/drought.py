from flask import request
from apiflask import APIBlueprint
from pydantic import BaseModel, Field
import globals

from services.drought_services import get_drought_timeseries, get_drought_latest_conditions

bp = APIBlueprint('Drought', __name__)

authorized_routes = []


# Define the Pydantic model for the drought timeseries query input.
# Used with the /drought/timeseries endpoint to define the query parameters.
class DroughtTimeseriesQuery(BaseModel):
    huc8: str = Field(..., description="The 8-digit HUC8 watershed code to query drought timeseries for.")


class DroughtTimeseriesDataEntry(BaseModel):
    Date: str = Field(..., description="The date of the record.")
    USDM: str = Field(..., description="USDM drought classification.")
    PDSI: float = Field(..., description="Palmer Drought Severity Index.")
    SPI: float = Field(..., description="Standardized Precipitation Index.")
    EDDI: float = Field(..., description="Evaporative Demand Drought Index.")
    VCI_Raw: float = Field(..., description="Vegetation Condition Index (raw).")
    VHI_Raw: float = Field(..., description="Vegetation Health Index (raw).")
    CMI_Raw: float = Field(..., description="Crop Moisture Index (raw).")
    SSMI_Raw: float = Field(..., description="Soil Moisture Index (raw).")
    SWE_Pct_Normal: float = Field(..., description="Snow Water Equivalent as a percentage of normal.")
    Streamflow_Pctile: float = Field(..., description="Streamflow percentile.")
    SPI_1yr: float = Field(..., description="1-year Standardized Precipitation Index.")

class DroughtTimeseriesResponse(BaseModel):
    success: bool = Field(..., description="Indicates if the request was successful.")
    message: str = Field(..., description="A message describing the result of the request.")
    huc8: str = Field(..., description="The 8-digit HUC8 watershed code.")
    data: list[DroughtTimeseriesDataEntry] = Field(..., description="List of drought data entries.")

authorized_routes.append("/drought/timeseries")
@bp.route("/drought/timeseries", methods=["GET"])
@bp.input(DroughtTimeseriesQuery, location="query")
@bp.output(DroughtTimeseriesResponse)
def drought_timeseries(query_data):
    """
    Retrieve the full drought time series for a given HUC8 watershed.

    This endpoint retrieves the full drought time series for the specified HUC8 watershed, returning a list of drought data entries ordered by date ascending.

    To use this endpoint, provide the HUC8 watershed code as a query parameter.
    - huc8 (str): The 8-digit HUC8 watershed code (required).
    """
    # huc8 = request.args.get("huc8")
    huc8 = query_data.huc8

    if not huc8:
        return {"success": False, "message": "huc8 parameter is required."}, 400

    globals.drought_logger.info(f" - drought_timeseries: Received request for HUC8={huc8}")

    try:
        data = get_drought_timeseries(huc8)
        return {
            "success": True,
            "message": f"Drought time series retrieved successfully for HUC8 {huc8}.",
            "huc8": str(huc8).zfill(8),
            "data": data
        }, 200
    except Exception as e:
        globals.drought_logger.error(f" - drought_timeseries: Error retrieving drought time series for HUC8={huc8}: {e}")
        return {"success": False, "message": f"Failed to retrieve drought time series: {str(e)}"}, 500


# Define Pydantic model for latest drought conditions response
class DroughtLatestDataEntry(BaseModel):
    usdm: float = Field(..., description="US Drought Monitor index.")
    pdsi: float = Field(..., description="Palmer Drought Severity Index.")
    spi: float = Field(..., description="Standardized Precipitation Index.")
    eddi: float = Field(..., description="Evaporative Demand Drought Index.")
    vci_raw: float = Field(..., description="Vegetation Condition Index (raw).")
    vhi_raw: float = Field(..., description="Vegetation Health Index (raw).")
    cmi_raw: float = Field(..., description="Crop Moisture Index (raw).")
    ssmi_raw: float = Field(..., description="Soil Moisture Index (raw).")
    swe_pct_normal: float = Field(..., description="Snow Water Equivalent as a percentage of normal.")
    streamflow_pctile: float = Field(..., description="Streamflow percentile.")
    spi_1yr: float = Field(..., description="1-year Standardized Precipitation Index.")

class DroughtLatestConditionsResponse(BaseModel):
    success: bool = Field(..., description="Indicates if the request was successful.")
    message: str = Field(..., description="A message describing the result of the request.")
    data: dict[str, DroughtLatestDataEntry] = Field(..., description="Dict keyed by zero-padded 8-digit HUC8 string with latest drought indicators.")

authorized_routes.append("/drought/latest")
@bp.route("/drought/latest", methods=["GET"])
@bp.output(DroughtLatestConditionsResponse)
def drought_latest_conditions():
    """
    Retrieve the most recent drought indicator values for every HUC8 watershed.

    This endpoint does not require any parameters and returns the latest drought conditions for all HUC8 watersheds.
    """
    globals.drought_logger.info(" - drought_latest_conditions: Received request for latest drought conditions")

    try:
        data = get_drought_latest_conditions()
        return {
            "success": True,
            "message": "Latest drought conditions retrieved successfully.",
            "data": data
        }, 200
    except Exception as e:
        globals.drought_logger.error(f" - drought_latest_conditions: Error retrieving latest drought conditions: {e}")
        return {"success": False, "message": f"Failed to retrieve latest drought conditions: {str(e)}"}, 500

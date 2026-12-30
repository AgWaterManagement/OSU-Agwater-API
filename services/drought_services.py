import pandas as pd
import globals

DROUGHT_DATA_DIR = 'D:\\Websites\\AgWaterAPI\\drought\\data\\'
DROUGHT_MET_PARQUET = DROUGHT_DATA_DIR + 'huc8_drought_timeseries.parquet'
DROUGHT_AG_PARQUET = DROUGHT_DATA_DIR + 'huc8_ag_timeseries.parquet'
DROUGHT_HYDRO_PARQUET = DROUGHT_DATA_DIR + 'huc8_hydro_timeseries.parquet'

MET_COLUMNS = ['HUC8', 'Date', 'USDM', 'PDSI', 'SPI', 'EDDI']
AG_COLUMNS = ['HUC8', 'Date', 'VCI_Raw', 'VHI_Raw', 'CMI_Raw', 'SSMI_Raw']
HYDRO_COLUMNS = ['HUC8', 'Date', 'SWE_Pct_Normal', 'Streamflow_Pctile', 'SPI_1yr']


def _to_float_or_none(val):
    """Convert a value to a Python float, or None if it is NaN/None."""
    if val is None:
        return None
    try:
        import math
        f = float(val)
        return None if math.isnan(f) else f
    except (TypeError, ValueError):
        return None


def get_drought_timeseries(huc8: str) -> list[dict]:
    """
    Retrieve the full drought time series for a single HUC8 watershed by merging
    meteorological, agricultural, and hydrological drought indicator parquet files.
    Equivalent to the DuckDBManager queryUnifiedHuc() function.

    Arguments:
        huc8 (str): The 8-digit HUC8 watershed code.

    Returns:
        list[dict]: A list of dicts ordered by date ascending, each containing:
            Date, USDM, PDSI, SPI, EDDI,
            VCI_Raw, VHI_Raw, CMI_Raw, SSMI_Raw,
            SWE_Pct_Normal, Streamflow_Pctile, SPI_1yr
    """
    globals.drought_logger.info(f" - get_drought_timeseries: Retrieving drought time series for HUC8={huc8}")

    df_met = pd.read_parquet(DROUGHT_MET_PARQUET, columns=MET_COLUMNS)
    df_ag = pd.read_parquet(DROUGHT_AG_PARQUET, columns=AG_COLUMNS)
    df_hydro = pd.read_parquet(DROUGHT_HYDRO_PARQUET, columns=HYDRO_COLUMNS)

    # Filter each dataset to the requested HUC8, handling both string and integer storage types
    huc8_str = str(huc8).zfill(8)
    for df, name in [(df_met, 'met'), (df_ag, 'ag'), (df_hydro, 'hydro')]:
        df['HUC8'] = df['HUC8'].astype(str).str.zfill(8)

    df_met = df_met[df_met['HUC8'] == huc8_str]
    df_ag = df_ag[df_ag['HUC8'] == huc8_str]
    df_hydro = df_hydro[df_hydro['HUC8'] == huc8_str]

    globals.drought_logger.info(
        f" - get_drought_timeseries: Records retrieved - met: {len(df_met)}, ag: {len(df_ag)}, hydro: {len(df_hydro)}"
    )

    # Full outer join on Date to align timestamps across the three sources
    merged = df_met.drop(columns=['HUC8']).merge(
        df_ag.drop(columns=['HUC8']), on='Date', how='outer'
    ).merge(
        df_hydro.drop(columns=['HUC8']), on='Date', how='outer'
    ).sort_values('Date').reset_index(drop=True)

    data_columns = ['USDM', 'PDSI', 'SPI', 'EDDI', 'VCI_Raw', 'VHI_Raw', 'CMI_Raw', 'SSMI_Raw', 'SWE_Pct_Normal', 'Streamflow_Pctile', 'SPI_1yr']

    result = []
    for _, row in merged.iterrows():
        record = {'Date': str(row['Date'])[:10]}
        for col in data_columns:
            record[col] = _to_float_or_none(row.get(col))
        result.append(record)

    globals.drought_logger.info(f" - get_drought_timeseries: Returning {len(result)} time series records for HUC8={huc8_str}")
    return result


def get_drought_latest_conditions() -> dict:
    """
    Retrieve the most recent drought indicator values for every HUC8 watershed by
    reading all three parquet files and selecting the latest record per HUC8 in each.
    Equivalent to the DuckDBManager queryAllHucsLatest() function.

    Returns:
        dict: A dict keyed by zero-padded 8-digit HUC8 string, where each value is a
              dict of the latest drought indicators:
              usdm, pdsi, spi, eddi,
              vci_raw, vhi_raw, cmi_raw, ssmi_raw,
              swe_pct_normal, streamflow_pctile, spi_1yr
    """
    globals.drought_logger.info(" - get_drought_latest_conditions: Retrieving latest drought conditions for all HUC8s")

    df_met = pd.read_parquet(DROUGHT_MET_PARQUET, columns=MET_COLUMNS)
    df_ag = pd.read_parquet(DROUGHT_AG_PARQUET, columns=AG_COLUMNS)
    df_hydro = pd.read_parquet(DROUGHT_HYDRO_PARQUET, columns=HYDRO_COLUMNS)

    # Normalise HUC8 to zero-padded string across all three datasets
    for df in [df_met, df_ag, df_hydro]:
        df['HUC8'] = df['HUC8'].astype(str).str.zfill(8)

    # For each dataset, sort by Date and take the last (most recent) row per HUC8
    met_latest = df_met.sort_values('Date').groupby('HUC8').last().reset_index()
    ag_latest = df_ag.sort_values('Date').groupby('HUC8').last().reset_index()
    hydro_latest = df_hydro.sort_values('Date').groupby('HUC8').last().reset_index()

    # Full outer join on HUC8 to combine all three sources
    merged = met_latest.drop(columns=['Date']).merge(
        ag_latest.drop(columns=['Date']), on='HUC8', how='outer'
    ).merge(
        hydro_latest.drop(columns=['Date']), on='HUC8', how='outer'
    )

    globals.drought_logger.info(f" - get_drought_latest_conditions: Latest conditions retrieved for {len(merged)} HUC8s")

    conditions = {}
    for _, row in merged.iterrows():
        huc = str(row['HUC8']).zfill(8)
        conditions[huc] = {
            'usdm': _to_float_or_none(row.get('USDM')),
            'pdsi': _to_float_or_none(row.get('PDSI')),
            'spi': _to_float_or_none(row.get('SPI')),
            'eddi': _to_float_or_none(row.get('EDDI')),
            'vci_raw': _to_float_or_none(row.get('VCI_Raw')),
            'vhi_raw': _to_float_or_none(row.get('VHI_Raw')),
            'cmi_raw': _to_float_or_none(row.get('CMI_Raw')),
            'ssmi_raw': _to_float_or_none(row.get('SSMI_Raw')),
            'swe_pct_normal': _to_float_or_none(row.get('SWE_Pct_Normal')),
            'streamflow_pctile': _to_float_or_none(row.get('Streamflow_Pctile')),
            'spi_1yr': _to_float_or_none(row.get('SPI_1yr')),
        }

    return conditions

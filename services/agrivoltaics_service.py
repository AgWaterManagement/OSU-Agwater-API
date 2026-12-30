from flask import json
import sys

sys.path.append("/Websites/AgWaterAPI")

import numpy as np
import pandas as pd
import globals

# Streamlined Function to find Panel Temperature
import pandas as pd
import numpy as np
from scipy.optimize import fsolve
import scipy.stats as stats
import pyet


import rasterio
#from matplotlib import colors, cm

# this function calculates an energy balance on an agrivoltaics solar panel consistent with the methods
# described in https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0273119

E_ref = 0.135 # [unitless, between 0&1] reference efficiency of panel at T_ref
T_ref = 298 # [K] reference temperature
A = 0.0051 # [1/K] change in panel efficiency associate with change in T_p

# function to solve for panel temperature given inputs of:
#   solar irradiance (W/m^2), 
#   temperature(C), 
#   windspeed (m/sec) and 
#   vapor pressure (hPa)
def AVPanelEnergyBalance(
    R_sun,        # Rsun, solar irradiance (W/m^2)
    temperature,  # site temperature (C)
    windspeed,    # windspeed (m/sec)
    vapor_p):     # vapor pressure (hPa)

  # first, convert the temps and windspeeds into a time series array
  # (with a single element) if not already arrays
  if type(temperature) is np.ndarray:
    tmeans = pd.Series(np.array([temperature]))
  else:
    tmeans = pd.Series(temperature)

  if type(windspeed) is np.ndarray:
    winds = pd.Series(np.array([windspeed])) # Convert windspeed to a Series
  else:
    winds = pd.Series(windspeed)

  # Constants
  alpha = 0.2 # [unitless] PV panel surface albedo
  sigma = 5.67 * 10**(-8) # [kg/sK^4]
  k_air = 0.026 # [W/mK]
  v = 1.57 * 10**(-5) # [m^2/s] kinematic viscosity of air
  Pr = 0.707 # [unitless] Prandtl number
  l_panel = 1.5 # [m] length of panel

  # Input management
  # steady state so T_g = T_a = tmeans
  T_g = tmeans + 273.15 # ground temp converted to Kelvin
  T_a = tmeans + 273.15 # air temp converted to Kelvin

  # Preliminary calculations
  #--------------------------------

  # integral longwave radiation reaching the solar panel (assuming clear sky):
  L_sky = 1.24 * sigma * (vapor_p/T_a)**(1/7) * T_a**4

  # incoming longwave radiation from the ground as simple black body:
  L_g = sigma * T_g**4

  # convective heat transfer coefficient:
  h = 0.036 * (k_air/l_panel) * ((winds * l_panel)/v)**(4/5) * Pr**(1/3)

  # Equation to solve for T_p, panel temperature
  #----------------------------------------------------
  #use quartic equation solver function to solve for T_p in this eq:
  # 0 = 2 * sigma * T_p**4 + (2 * h - E_ref * A * R_sun) * T_p
  #     - (R_sun * (1 - alpha - E_ref - E_ref * A * T_ref) + L_sky
  #     + L_g + 2 * h * T_a)
  # define function:
  def f(T_p):
    return (2 * sigma * T_p**4 + (2 * h - E_ref * A * R_sun) * T_p
            - (R_sun * (1 - alpha - E_ref - E_ref * A * T_ref) + L_sky
            + L_g + 2 * h * T_a)
    )
  #initial guess:
  T_p0 = 273 # [K]
  #if type(temperature) is np.ndarray:
  
  
  panel_temp = fsolve(f, T_p0)[0] #finds root and extracts value out of array
  panel_temp = float(panel_temp) # make sure it's a float
  return panel_temp

# function to calculate electricity production given set of drivers.  Inputs include:
#  solar irradiance (W/m^2),
#  temperature (C),
#  windspeed (m/s) and
#  vapor pressure (hPa)

def get_electricity_production(
    R_sun,        # Rsun, solar irradiance (W/m^2)
    temperature,  # site temperature (C)
    windspeed,    # windspeed (m/sec)
    vapor_p):     # vapor pressure (hPa)
    
    if type(temperature) is np.ndarray or type(temperature) is list:
        T_p = np.array([AVPanelEnergyBalance(R_sun[i], temperature[i], windspeed[i], vapor_p[i]) for i in range(len(temperature))]) #calls function to solve for a panel temp
    else:
        T_p = AVPanelEnergyBalance(R_sun, temperature, windspeed, vapor_p) #calls function to solve for a panel temp

    efficiency = E_ref * (1 - A * (T_p - T_ref))

    energy_production = efficiency *  R_sun # [W/m^2]
    #print("The Energy Produced in W/m^2 is:", energy_production)
    return energy_production, efficiency


# penman montieth function
def get_penman_montieth(
    R_sun,        # solar irradiance (W/m^2)
    temperature,  # air temperature (C)
    windspeed,    # windspeed (m/s)
    vapor_p,      # vapor pressure (hPa)
    elevation,    # elevation (m)
    gr_fraction=0 # ground fraction covered with solar panels
):

    alpha = 0.2                  # panel albedo [unitless]
    sigma = 5.67e-8              # Stefan-Boltzmann constant [W/m^2/K^4]

    def CtoK(temp_C):
        return temp_C + 273.15

    #print("Starting Penman-Monteith calculations...")

    # calculate panel temperature [K]
    if type(temperature) is list:
        temperature = np.array(temperature)
        
    if type(temperature) is np.ndarray:
        t_panel = np.array([AVPanelEnergyBalance(R_sun[i], temperature[i], windspeed[i], vapor_p[i]) for i in range(len(temperature))]) #calls function to solve for a panel temp
    else:
        t_panel = AVPanelEnergyBalance(
        R_sun,
        temperature,
        windspeed,
        vapor_p
    )

    # calculate downwelling longwave radiation [W/m^2]
    downwelling_radiation = (
        (1 - gr_fraction)
        * 1.24
        * sigma
        * (vapor_p / CtoK(temperature))**(1/7)
        * CtoK(temperature)**4
        + gr_fraction
        * sigma
        * t_panel**4
    )

    # saturation vapor pressure [kPa]
    sat_vp = 0.6108 * np.exp(
        (17.27 * temperature) / (temperature + 237.3)
    )

    # actual vapor pressure [kPa]
    act_vp = vapor_p / 10

    # relative humidity [%]
    rel_humidity = (act_vp / sat_vp) * 100

    # reduce solar radiation reaching ground
    R_sun_ground = R_sun * (1 - gr_fraction)

    # net radiation [W/m^2]
    R_n = (
        R_sun_ground
        - alpha * R_sun_ground
        + downwelling_radiation
        - sigma * CtoK(temperature)**4
    )

    # convert net radiation from W/m^2 to MJ/m^2/day
    R_n = R_n * (1 / 1_000_000) * 86400

    # calculate ET0 using pyet
    
    try:
        if type(temperature) is np.ndarray or type(temperature) is list:
            et0_series = pyet.penman(
                tmean=pd.Series(temperature),
                wind=pd.Series(windspeed),
                rn=pd.Series(R_n),
                rh=pd.Series(rel_humidity),
                elevation=elevation
            )
            return et0_series  # return list of ET0 values [mm/day]
        else:
            et0_series = pyet.penman(
                tmean=pd.Series([temperature]),
                wind=pd.Series([windspeed]),
                rn=pd.Series([R_n]),
                rh=pd.Series([rel_humidity]),
                elevation=elevation
                )
            et0 = et0_series.iloc[0]
            return et0   # [mm/day]

    except Exception as e:
        print(f"Error occurred while calculating ET0: {e}")
        print("Input values were:")
        print(f"temperature = {temperature} C")
        print(f"windspeed = {windspeed} m/s")
        print(f"R_n = {R_n} MJ/m^2/day")
        print(f"rel_humidity = {rel_humidity} %")
        print(f"elevation = {elevation} m")

        return np.nan


'''
Database schema for parquet file

Each row in the dataframe corresponds to a single field. Each field is uniquely identified by the 
openETID column. The data in each row represents t
he average conditions and model outputs for that field
Returns a dictionary containign:
    {
        openETID: '',
        site_elevation: elevation,
        monthly_solar_energy: [{ month: 0, mean: 0.0, min: 0.0, max: 0.0, std: 0.0 }, ...],
        monthly_tdmean: [{ month: 0, mean: 0.0, min: 0.0, max: 0.0, std: 0.0 }, ...],
        monthly_tmean: [{ month: 0, mean: 0.0, min: 0.0, max: 0.0, std: 0.0 }, ...],
        monthly_wind_speed: [{ month: 0, mean: 0.0, min: 0.0, max: 0.0, std: 0.0 }, ...],
        monthly_et0: [{ month: 0, mean: 0.0, min: 0.0, max: 0.0, std: 0.0 }, ...],
        monthly_et0_with_panels: [{ month: 0, mean: 0.0, min: 0.0, max: 0.0, std: 0.0 }, ...],
        monthly_energy_production: [{ month: 0, mean: 0.0, min: 0.0, max: 0.0, std: 0.0 }, ...],
    }

'''

def confidence_interval(data, confidence=0.95):
    """
    Compute the confidence interval for the mean of a dataset.

    Parameters:
        data (array-like): Input data (list, NumPy array, etc.)
        confidence (float): Confidence level (default = 0.95 for 95% CI)

    Returns:
        (mean, lower_bound, upper_bound)
    """
    data = np.asarray(data)
    n = len(data)

    mean = np.mean(data)
    sem = stats.sem(data)  # Standard error of the mean

    # t critical value for two-tailed interval
    t_crit = stats.t.ppf((1 + confidence) / 2, df=n - 1)

    margin = t_crit * sem

    lower = mean - margin
    upper = mean + margin

    return {"mean": mean, "lower": lower, "upper": upper}

def W_per_m2_to_MJ_per_m2_per_day(wms):
    # Convert W/m^2 to MJ/m^2/day
    # W/m2 = J/s/m^2 * 1 MJ/1,000,000 J * 86400 s/day = MJ/m^2/day
    return wms * (1/1000000) * 86400

def MJ_per_m2_per_day_to_W_per_m2(mj_per_m2_per_day):
    # Convert MJ/m^2/day to W/m^2
    # MJ/m^2/day = J/s/m^2 * 1,000,000 J/MJ * 1/86400 day/s = W/m^2
    return mj_per_m2_per_day * 1000000 * (1/86400)


def get_response(openETID):
    # builds a reduced parquet file with records for each ag field, with the structure described above.
    # Each record contains the average conditions and model outputs for that field,
    # calculated using the geotiff files as inputs to the models.
    # use the field mask to extract data for the given field from the geotiff files
    # and calculate the average conditions and model outputs for that field
    # return a dictionary with the structure described above
    df = pd.read_parquet("./Agrivoltaics/processed_fields_all.parquet",
                             filters = [("OPENET_ID", "==", openETID)])
    
    # from PRISM, soltotal is in MJ/m^2/day, tdmean and tmean are in C, windspeed is in m/s. 
    # soltotal in the parquet files are values like 5-10, which means 5 - 10 MJ/m^2/day,
    # which is 0.005 to 0.010 KWh/m^2/day,

    #df = dfFull[dfFull["OPENET_ID"] == openETID]  # et the record for the given openETID
    site_elevation = df["elevation"].tolist()[0]
    monthly_solar_energys = []  # { mean: 0.0, min: 0.0, max: 0.0, std: 0.0 }
    monthly_tdmeans = []  # { mean: 0.0, min: 0.0, max: 0.0, std: 0.0 }, ...],
    monthly_tmeans = []  # { mean: 0.0, min: 0.0, max: 0.0, std: 0.0 }, ...],
    monthly_wind_speeds = []  # { mean: 0.0, min: 0.0, max: 0.0, std: 0.0 }, ...],
    monthly_et0s = []  # { mean: 0.0, min: 0.0, max: 0.0, std: 0.0 }, ...],
    monthly_et0s_with_panels = []  # {  mean: 0.0, min: 0.0, max: 0.0, std: 0.0 }, ...],
    monthly_water_deltas = []  # { mean: 0.0, min: 0.0, max: 0.0, std: 0.0 }, ...],
    monthly_energy_productions = []  # { mean: 0.0, min: 0.0, max: 0.0, std: 0.0 }, ...],
    
    for month in range(1, 13):
        dfMonth = df[df["month"] == month]  # get records for the given month

        monthly_solar_energys.append(
            {
                "mean": dfMonth["soltotal"].mean(),   #  MJ/m^2/day
                "min": dfMonth["soltotal"].min(),
                "max": dfMonth["soltotal"].max(),
                "std": dfMonth["soltotal"].std(),
                "ci": confidence_interval(dfMonth["soltotal"].tolist()),
            }
        )

        monthly_tdmeans.append(
            {
                "mean": dfMonth["tdmean"].mean(),   # C
                "min": dfMonth["tdmean"].min(),
                "max": dfMonth["tdmean"].max(),
                "std": dfMonth["tdmean"].std(),
                "ci": confidence_interval(dfMonth["tdmean"].tolist()),
            }
        )

        monthly_tmeans.append(
            {
                "mean": dfMonth["tmean"].mean(),   # C
                "min": dfMonth["tmean"].min(),
                "max": dfMonth["tmean"].max(),
                "std": dfMonth["tmean"].std(),
                "ci": confidence_interval(dfMonth["tmean"].tolist()),
            }
        )

        monthly_wind_speeds.append(
            {
                "mean": dfMonth["windspeed"].mean(),   # m/s
                "min": dfMonth["windspeed"].min(),
                "max": dfMonth["windspeed"].max(),
                "std": dfMonth["windspeed"].std(),
                "ci": confidence_interval(dfMonth["windspeed"].tolist()),
            }
        )
        
        soltotals = dfMonth["soltotal"].tolist()  # MJ/m^2/day
        tdMeans = dfMonth["tdmean"].tolist()
        tmeans = dfMonth["tmean"].tolist()
        windspeeds = dfMonth["windspeed"].tolist()
        
        # convert from MJ/m^2/day to W/m^2
        R_suns = MJ_per_m2_per_day_to_W_per_m2(np.array(soltotals))
        
        # convert from C to hPa
        vp_data = np.array([6.112 * np.exp((17.67 * t) / (243.5 + t)) for t in np.array(tdMeans)])

        # get energy production and panel efficiency for the month
        electricity, efficiency = get_electricity_production(R_suns, tmeans, windspeeds, vp_data)
        electricity = W_per_m2_to_MJ_per_m2_per_day(np.array(electricity))  # W/m^2 => MJ/m^2/day

        monthly_energy_productions.append(
            {
                "mean": electricity.mean(),  # W/m^2 => MJ/m^2/day
                "min": electricity.min(),
                "max": electricity.max(),
                "std": electricity.std(),
                "ci": confidence_interval(electricity.tolist()),
                "eff": efficiency.mean()
            }
        )

        # calculate ET0 with and without panels using the penman montieth function
        eT0s = get_penman_montieth(R_suns, tmeans, windspeeds, vp_data, site_elevation, 0)  # mm/day
        eT0_withPanels = get_penman_montieth(R_suns, tmeans, windspeeds, vp_data, site_elevation, 0.4) # mm/day, assuming 40% ground cover with panels
        
        monthly_et0s.append(
            {
                "mean": eT0s.mean(),  # mean mm/day for the month
                "min": eT0s.min(),
                "max": eT0s.max(),
                "std": eT0s.std(),
                "ci": confidence_interval(eT0s.tolist()),
            }
        )
        
        monthly_et0s_with_panels.append(
            {
                "mean": eT0_withPanels.mean(),   # mean mm/day for the month
                "min": eT0_withPanels.min(),
                "max": eT0_withPanels.max(),
                "std": eT0_withPanels.std(),
                "ci": confidence_interval(eT0_withPanels.tolist()),
            }
        ),
        monthly_water_deltas.append(
            {
                "mean": (eT0_withPanels - eT0s).mean(),
                "min": (eT0_withPanels - eT0s).min(),
                "max": (eT0_withPanels - eT0s).max(),
                "std": (eT0_withPanels - eT0s).std(),
                "ci": confidence_interval((eT0_withPanels - eT0s).tolist()),
            }
        )

    return {
        "OPENET_ID": openETID,
        "site_elevation": site_elevation,
        "monthly_solar_energy": monthly_solar_energys,
        "monthly_tdmean": monthly_tdmeans,
        "monthly_tmean": monthly_tmeans,
        "monthly_wind_speed": monthly_wind_speeds,
        "monthly_et0": monthly_et0s,
        "monthly_et0_with_panels": monthly_et0s_with_panels,
        "monthly_water_delta": monthly_water_deltas,
        "monthly_energy_production": monthly_energy_productions,
    }





def get_field_data2(openETID):
    # builds a reduced parquet file with records for each ag field, with the structure described above.
    # Each record contains the average conditions and model outputs for that field,
    # calculated using the geotiff files as inputs to the models.
    # use the field mask to extract data for the given field from the geotiff files
    # and calculate the average conditions and model outputs for that field
    # return a dictionary with the structure described above
    df = pd.read_parquet("./Agrivoltaics/combined_fields_all.parquet",
                             filters = [("OPENET_ID", "==", openETID)])
    
    # from PRISM, soltotal is in MJ/m^2/day, tdmean and tmean are in C, windspeed is in m/s. 
    # soltotal in the parquet files are values like 5-10, which means 5 - 10 MJ/m^2/day,
    # which is 0.005 to 0.010 KWh/m^2/day,
    
    print(df.columns)
    
    
    record = df.iloc[0,:]
    
    site_elevation = int(record["elevation"])
    
    
    #cols = ['OPENET_ID', 'elevation', 
    # 'energy_production_ci_mean_month_1', 'energy_production_ci_mean_month_2', 'energy_production_ci_mean_month_3', 'energy_production_ci_mean_month_4', 'energy_production_ci_mean_month_5', 'energy_production_ci_mean_month_6', 'energy_production_ci_mean_month_7', 'energy_production_ci_mean_month_8', 'energy_production_ci_mean_month_9', 'energy_production_ci_mean_month_10', 'energy_production_ci_mean_month_11', 'energy_production_ci_mean_month_12',
    # 'energy_production_ci_lower_month_1', 'energy_production_ci_lower_month_2', 'energy_production_ci_lower_month_3', 'energy_production_ci_lower_month_4', 'energy_production_ci_lower_month_5', 'energy_production_ci_lower_month_6', 'energy_production_ci_lower_month_7', 'energy_production_ci_lower_month_8', 'energy_production_ci_lower_month_9', 'energy_production_ci_lower_month_10', 'energy_production_ci_lower_month_11', 'energy_production_ci_lower_month_12',
    # 'energy_production_ci_upper_month_1', 'energy_production_ci_upper_month_2', 'energy_production_ci_upper_month_3', 'energy_production_ci_upper_month_4', 'energy_production_ci_upper_month_5', 'energy_production_ci_upper_month_6', 'energy_production_ci_upper_month_7', 'energy_production_ci_upper_month_8', 'energy_production_ci_upper_month_9', 'energy_production_ci_upper_month_10', 'energy_production_ci_upper_month_11', 'energy_production_ci_upper_month_12']
    
    monthly_solar_energys = []  # { mean: 0.0, min: 0.0, max: 0.0, std: 0.0 }
    monthly_tdmeans = []  # { mean: 0.0, min: 0.0, max: 0.0, std: 0.0 }, ...],
    monthly_tmeans = []  # { mean: 0.0, min: 0.0, max: 0.0, std: 0.0 }, ...],
    monthly_wind_speeds = []  # { mean: 0.0, min: 0.0, max: 0.0, std: 0.0 }, ...],
    monthly_et0s = []  # { mean: 0.0, min: 0.0, max: 0.0, std: 0.0 }, ...],
    monthly_et0s_with_panels = []  # {  mean: 0.0, min: 0.0, max: 0.0, std: 0.0 }, ...],
    monthly_water_deltas = []  # { mean: 0.0, min: 0.0, max: 0.0, std: 0.0 }, ...],
    monthly_energy_productions = []  # { mean: 0.0, min: 0.0, max: 0.0, std: 0.0 }, ...],
    
    
    for month in range(1, 13):
        
        monthly_solar_energys.append(
            {
                "mean": record[f"solar_energy_ci_mean_month_{month}"],
                "ci_lower": record[f"solar_energy_ci_lower_month_{month}"],
                "ci_upper": record[f"solar_energy_ci_upper_month_{month}"],
            }
        )

        monthly_tdmeans.append(
            {
                "mean": record[f"tdmean_ci_mean_month_{month}"],
                "ci_lower": record[f"tdmean_ci_lower_month_{month}"],
                "ci_upper": record[f"tdmean_ci_upper_month_{month}"],
            }
        )

        monthly_tmeans.append(
            {
                "mean": record[f"tmean_ci_mean_month_{month}"],
                "ci_lower": record[f"tmean_ci_lower_month_{month}"],
                "ci_upper": record[f"tmean_ci_upper_month_{month}"],
            }
        )

        monthly_wind_speeds.append(
            {
                "mean": record[f"wind_speed_ci_mean_month_{month}"],
                "ci_lower": record[f"wind_speed_ci_lower_month_{month}"],
                "ci_upper": record[f"wind_speed_ci_upper_month_{month}"],
            }
        )
                        
        monthly_et0s.append(
            {
                "mean": record[f"et0_ci_mean_month_{month}"],
                "ci_lower": record[f"et0_ci_lower_month_{month}"],
                "ci_upper": record[f"et0_ci_upper_month_{month}"],
            }
        )
        
        monthly_et0s_with_panels.append(
            {
                "mean": record[f"et0_with_panels_ci_mean_month_{month}"],
                "ci_lower": record[f"et0_with_panels_ci_lower_month_{month}"],
                "ci_upper": record[f"et0_with_panels_ci_upper_month_{month}"],
            }
        ),
        monthly_water_deltas.append(
            {
                "mean": record[f"water_delta_ci_mean_month_{month}"],
                "ci_lower": record[f"water_delta_ci_lower_month_{month}"],
                "ci_upper": record[f"water_delta_ci_upper_month_{month}"],
            }
        )
        
        
        monthly_energy_productions.append(
            {
                "mean": record[f"energy_production_ci_mean_month_{month}"],
                "ci_lower": record[f"energy_production_ci_lower_month_{month}"],
                "ci_upper": record[f"energy_production_ci_upper_month_{month}"],
            }
        )
        
    return {
        "OPENET_ID": openETID,
        "site_elevation": site_elevation,
        "monthly_solar_energy": monthly_solar_energys,
        "monthly_tdmean": monthly_tdmeans,
        "monthly_tmean": monthly_tmeans,
        "monthly_wind_speed": monthly_wind_speeds,
        "monthly_et0": monthly_et0s,
        "monthly_et0_with_panels": monthly_et0s_with_panels,
        "monthly_water_delta": monthly_water_deltas,
        "monthly_energy_production": monthly_energy_productions,
    }

  
  
  

def get_delta(file0, file1, saveFilename=None):
  """
  Subtract file1 from file0 (file0 - file1), preserving nodata values.
  
  Parameters:
  -----------
  file0 : str
    Path to first TIFF file (minuend)
  file1 : str
    Path to second TIFF file (subtrahend)
  
  Returns:
  --------
  ndarray : Result array with nodata values preserved
  dict : Metadata (crs, transform, nodata value)
  """
  import os
  
  with rasterio.open(file0) as src0, rasterio.open(file1) as src1:
    data0 = src0.read(1).astype(float)
    data1 = src1.read(1).astype(float)
    nodata0 = src0.nodata
    nodata1 = src1.nodata
    
    # Create mask for valid data (not nodata in either file)
    mask0 = data0 != nodata0 if nodata0 is not None else np.ones_like(data0, dtype=bool)
    mask1 = data1 != nodata1 if nodata1 is not None else np.ones_like(data1, dtype=bool)
    valid_mask = mask0 & mask1
    
    # Compute delta
    delta = data0 - data1
    
    # Preserve nodata values where either input has nodata
    nodata_value = -9999
    delta[~valid_mask] = nodata_value
    
    # Collect metadata from first file
    metadata = {
      'crs': src0.crs,
      'transform': src0.transform,
      'nodata': nodata_value,
      'dtype': delta.dtype,
      'shape': delta.shape
    }
    
    # save the resulting delta raster if saveFilename is provided
    if saveFilename is not None:
      with rasterio.open(
          saveFilename,'w',
          driver='GTiff',
          height=delta.shape[0],
          width=delta.shape[1],
          count=1,
          dtype=delta.dtype,
          crs=metadata['crs'],
          transform=metadata['transform'],
          nodata=metadata['nodata']) as dst:
        dst.write(delta, 1)    
    
    print(f"Delta computed: {file0} - {file1}")
    print(f"  Valid pixels: {np.sum(valid_mask)} / {valid_mask.size}")
    print(f"  Delta range (excluding nodata): min={np.min(delta[valid_mask]):.6f}, max={np.max(delta[valid_mask]):.6f}")
    
    return delta, metadata




if __name__ == '__main__':
  import json
  #openETID = "ORx_93601"  # Replace with actual openETID for testing
  #response = get_response(openETID)
  #print(json.dumps(response, indent=4))  
  
  energy, efficiency = get_electricity_production(1000, 25, 5, 10)
  print(f"Energy Production: {energy:.2f} W/m^2, Efficiency: {efficiency:.4f}")
  
  
  #clean_tiffs("energy")
  #clean_tiffs("et0")
  #clean_tiffs("et0_withPanel")
  
  #get_delta(f"{DATAPATH_OUTPUTS}/cleaned_et0_annual.tif", 
  #          f"{DATAPATH_OUTPUTS}/cleaned_et0_withPanel_annual.tif", 
  #          saveFilename=f"{DATAPATH_OUTPUTS}/cleaned_delta_et0_annual.tif"   )
  
  
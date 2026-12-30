import requests
import globals
import pandas as pd
import numpy as np
from scipy import stats
import json

def cm_get_drought_data(area, statisticsType, aoi, startdate, enddate):
    # get the current date, and the date 60 days ago, and format them as m/d/yyyy
        
    dataURL = f'https://usdmdataservices.unl.edu/api/{area}/{statisticsType}?aoi={aoi}&startdate={startdate}&enddate={enddate}&statisticsType=2'
    # call the data REST service to get the data from the URL
    # Add an 'Accept: application/json' header to the request
    
    
    response = requests.get(dataURL, headers={'Accept': 'application/json'})
    if response.status_code == 200:
        return response.json()
    else:
        globals.crop_management_logger.error(f"Failed to fetch data, status code: {response.status_code}")
        return {'error': f'Failed to fetch data, status code: {response.status_code}'}
    

# Parquet files for Oregon's ET and PPT values.
#OR_ET_PARQUET = "./crop_management/data/summarized_fields_binned_ET_inches.parquet"
#OR_PPT_PARQUET = "./crop_management/data/summarized_fields_binned_PPT_inches.parquet"
#OR_ETO_PARQUET = "./crop_management/data/summarized_fields_binned_ETO_inches.parquet"
#OR_ETFRACTION_PARQUET = "./crop_management/data/summarized_fields_binned_ET_fraction.parquet"
#OR_NIWR_PARQUET = "./crop_management/data/summarized_fields_binned_NIWR_inches.parquet"
#OR_ETPPT_PARQUET = "./crop_management/data/summarized_fields_binned_ET_inches_minus_PPT_inches.parquet"
OR_CROP_CDL_CODES = "./crop_management/data/crop_cdl_codes.json"

OR_ET_PARQUET = "summarized_fields_binned_ET_inches"
OR_PPT_PARQUET = "summarized_fields_binned_PPT_inches"
OR_ETO_PARQUET = "summarized_fields_binned_ETO_inches"
OR_ETFRACTION_PARQUET = "summarized_fields_binned_ET_fraction"
OR_NIWR_PARQUET = "summarized_fields_binned_NIWR_inches"
OR_ETPPT_PARQUET = "summarized_fields_binned_ET_inches_minus_PPT_inches"



    
def get_stats(values, counts):
    # compute a 95% confidence interval for the within-month variability. The calculation:
    # Computes the weighted variance using the binned values and counts
    # Calculates the standard deviation from the variance
    # Computes the standard error using the total sample size
    # Uses the t-distribution to calculate the confidence interval bounds
    # The result et_ci is a tuple containing (lower_bound, upper_bound) for the 95% confidence interval around the weighted mean.
    
    if sum(counts) == 0:  # if there are no samples, return 0 for all stats
        return 0, 0, 0, 0, 0, (0, 0)
    
    wt_mean = np.average(values, weights=counts)  # calculate the weighted mean for et for the current month using the binned means and counts
    variance = np.average((np.array(values) - wt_mean)**2, weights=counts)
    std = np.sqrt(variance)
    n_total = sum(counts)
    se = std / np.sqrt(n_total)
    confidence_level = 0.95
    #globals.crop_management_logger.info(f"Calculating confidence interval with wt_mean: {wt_mean}, variance: {variance}, std: {std}, n_total: {n_total}, se: {se}") 
    
    if n_total > 1 and not np.isnan(se) and se > 0:    
        ci = stats.t.interval(confidence_level, n_total - 1, loc=wt_mean, scale=se)
    else:
        ci = (wt_mean, wt_mean)
    # if either CI is a NAN value, set it to 0
    if np.isnan(ci[0]):
        ci = (0, ci[1])
    if np.isnan(ci[1]):
        ci = (ci[0], 0) 
    return float(wt_mean), float(variance), float(std), int(n_total), float(se), tuple(float(num) for num in ci)
        
    
    
def cm_get_et_summary_data(geometry,featureID, crop):
    ''' 
    this function takes a district and crop as input and returns the summarized, binned ET data for that district and crop as a JSON object
    '''    
    globals.crop_management_logger.info(f"Fetching summarized, binned ET data for {geometry} {featureID} and crop {crop}...")
    try:
        # load the summarized, binned  ET data
        df_et = pd.read_parquet(f"./crop_management/data/{geometry}/{OR_ET_PARQUET}_{geometry}.parquet")
        
        # load the summarized, binned  PPT data
        df_ppt = pd.read_parquet(f"./crop_management/data/{geometry}/{OR_PPT_PARQUET}_{geometry}.parquet")
        
        # load the summarized, binned  ETO data
        df_eto = pd.read_parquet(f"./crop_management/data/{geometry}/{OR_ETO_PARQUET}_{geometry}.parquet")
        
        # load the summarized, binned  ET-PPT data
        df_etppt = pd.read_parquet(f"./crop_management/data/{geometry}/{OR_ETPPT_PARQUET}_{geometry}.parquet")
        
        # load the summarized, binned  NIWR data
        df_niwr = pd.read_parquet(f"./crop_management/data/{geometry}/{OR_NIWR_PARQUET}_{geometry}.parquet")
        
        df_etfraction = pd.read_parquet(f"./crop_management/data/{geometry}/{OR_ETFRACTION_PARQUET}_{geometry}.parquet")

        # filter the data for the specified district and crop
        if geometry == "WMD":
            column = "District"
        elif geometry == "HUC8":
            column = "HUC8"
        elif geometry == "County":
            column = "County"
        
        
        df_et = df_et[(df_et["CROP"] == crop) & (df_et[column] == featureID)].reset_index(drop=True)
        if len(df_et) == 0:
            globals.crop_management_logger.warning(f"No data found for {column} {featureID} and crop {crop}")
            return({"error": f"No data found for {column} {featureID} and crop {crop}"})

        df_ppt = df_ppt[(df_ppt["CROP"] == crop) & (df_ppt[column] == featureID)].reset_index(drop=True)
        df_eto = df_eto[(df_eto["CROP"] == crop) & (df_eto[column] == featureID)].reset_index(drop=True)
        df_etppt = df_etppt[(df_etppt["CROP"] == crop) & (df_etppt[column] == featureID)].reset_index(drop=True)
        df_niwr = df_niwr[(df_niwr["CROP"] == crop) & (df_niwr[column] == featureID)].reset_index(drop=True)
        df_etfraction = df_etfraction[(df_etfraction["CROP"] == crop) & (df_etfraction[column] == featureID)].reset_index(drop=True)
        
        # create an array of dictionaries, where each dictionary contains the binned values, the weighted mean, the count, and
        # the confidence interval for the weighted means, for et, eto and ppt
        data = []
        columns = df_et.columns.tolist()[3:]  # drop the MONTH column
        mid = int(len(columns)/2)+2 
        bin_labels = df_et.columns[3:mid+1].tolist()

        globals.crop_management_logger.info(f"Calculating stats for each month...")    
        for month in range(1,13):
            
            df_et_month = df_et[df_et["MONTH"] == month]   # these will contain the binned means and counts for et for the current month, which we can extract and add to the data dictionary for this month
            df_ppt_month = df_ppt[df_ppt["MONTH"] == month]
            df_eto_month = df_eto[df_eto["MONTH"] == month]
            df_etppt_month = df_etppt[df_etppt["MONTH"] == month]
            df_niwr_month = df_niwr[df_niwr["MONTH"] == month]
            df_etfraction_month = df_etfraction[df_etfraction["MONTH"] == month]
        
            et_values = df_et_month.iloc[0,3:mid+1].tolist()
            et_counts = df_et_month.iloc[0,mid+1:-1].astype(int).tolist()
            
            ppt_values = df_ppt_month.iloc[0,3:mid+1].tolist()
            ppt_counts = df_ppt_month.iloc[0,mid+1:-1].astype(int).tolist()
            
            eto_values = df_eto_month.iloc[0,3:mid+1].tolist()
            eto_counts = df_eto_month.iloc[0,mid+1:-1].astype(int).tolist()

            globals.crop_management_logger.info(f"start etfraction values for month {month}")
            etfraction_values = df_etfraction_month.iloc[0,3:mid+1].tolist()
            etfraction_counts = df_etfraction_month.iloc[0,mid+1:-1].astype(int).tolist()
            globals.crop_management_logger.info(f"ending etfraction values for month {month}")

            etppt_values = df_etppt_month.iloc[0,3:mid+1].tolist()
            etppt_counts = df_etppt_month.iloc[0,mid+1:-1].astype(int).tolist()
            
            niwr_values = df_niwr_month.iloc[0,3:mid+1].tolist()
            niwr_counts = df_niwr_month.iloc[0,mid+1:-1].astype(int).tolist()
                
            globals.crop_management_logger.info(f"Calculating stats for month {month} with et_values: {et_values}, et_counts: {et_counts}, ppt_values: {ppt_values}, ppt_counts: {ppt_counts}, eto_values: {eto_values}, eto_counts: {eto_counts}, etfraction_values: {etfraction_values}, etfraction_counts: {etfraction_counts}, etppt_values: {etppt_values}, etppt_counts: {etppt_counts}, niwr_values: {niwr_values}, niwr_counts: {niwr_counts}")
            et_wt_mean, et_variance, et_std, et_n_total, et_se, et_ci = get_stats(et_values, et_counts)
            ppt_wt_mean, ppt_variance, ppt_std, ppt_n_total, ppt_se, ppt_ci = get_stats(ppt_values, ppt_counts)
            eto_wt_mean, eto_variance, eto_std, eto_n_total, eto_se, eto_ci = get_stats(eto_values, eto_counts)
            etfraction_wt_mean, etfraction_variance, etfraction_std, etfraction_n_total, etfraction_se, etfraction_ci = get_stats(etfraction_values, etfraction_counts)
            etppt_wt_mean, etppt_variance, etppt_std, etppt_n_total, etppt_se, etppt_ci = get_stats(etppt_values, etppt_counts)
            niwr_wt_mean, niwr_variance, niwr_std, niwr_n_total, niwr_se, niwr_ci = get_stats(niwr_values, niwr_counts)

            month_data = {
                "month": month,
                "et_bins_values": df_et[df_et["MONTH"] == month].iloc[0, 3:mid].to_list(),  # the binned means and counts for et are in the columns starting from the 4th column to the second to last column, so we can use this to extract them and convert to a dictionary
                "et_bins_counts": df_et[df_et["MONTH"] == month].iloc[0, mid:-1].to_list(),  # the binned counts for et are in the columns starting from the middle of the columns to the second to last column, so we can use this to extract them and convert to a dictionary
                "et_stats": {"weighted_mean": et_wt_mean,"variance": et_variance,"std": et_std,"n_total": et_n_total,"se": et_se,"ci": et_ci},

                "ppt_bins_values": df_ppt[df_ppt["MONTH"] == month].iloc[0, 3:mid].to_list(),  # the binned means for ppt are in the columns starting from the 4th column to the second to last column, so we can use this to extract them and convert to a dictionary
                "ppt_bins_counts": df_ppt[df_ppt["MONTH"] == month].iloc[0, mid:-1].to_list(),  # the binned counts for ppt are in the columns starting from the middle of the columns to the second to last column, so we can use
                "ppt_stats": {"weighted_mean": ppt_wt_mean,"variance": ppt_variance,"std": ppt_std,"n_total": ppt_n_total,"se": ppt_se,"ci": ppt_ci},

                "eto_bins_values": df_eto[df_eto["MONTH"] == month].iloc[0, 3:mid].to_list(),  # the binned means for eto are in the columns starting from the 4th column to the second to last column, so we can use this to extract them and convert to a dictionary
                "eto_bins_counts": df_eto[df_eto["MONTH"] == month].iloc[0, mid:-1].to_list(),  # the binned counts for eto are in the columns starting from the middle of the columns to the second to last column, so we can use this to
                "eto_stats": {"weighted_mean": eto_wt_mean,"variance": eto_variance,"std": eto_std,"n_total": eto_n_total,"se": eto_se,"ci": eto_ci},
                
                "etfraction_bins_values": df_etfraction[df_etfraction["MONTH"] == month].iloc[0, 3:mid].to_list(),  # the binned means for etfraction are in the columns starting from the 4th column to the second to last column, so we can use this to extract them and convert to a dictionary
                "etfraction_bins_counts": df_etfraction[df_etfraction["MONTH"] == month].iloc[0, mid:-1].to_list(),  # the binned counts for etfraction are in the columns starting from the middle of the columns to the second to last column, so we can use this to
                "etfraction_stats": {"weighted_mean": etfraction_wt_mean,"variance": etfraction_variance,"std": etfraction_std,"n_total": etfraction_n_total,"se": etfraction_se,"ci": etfraction_ci},

                "etppt_bins_values": df_etppt[df_etppt["MONTH"] == month].iloc[0, 3:mid].to_list(),  # the binned means for etppt are in the columns starting from the 4th column to the second to last column, so we can use this to extract them and convert to a dictionary
                "etppt_bins_counts": df_etppt[df_etppt["MONTH"] == month].iloc[0, mid:-1].to_list(),  # the binned counts for etppt are in the columns starting from the middle of the columns to the second to last column, so we can use this to
                "etppt_stats": {"weighted_mean": etppt_wt_mean,"variance": etppt_variance,"std": etppt_std,"n_total": etppt_n_total,"se": etppt_se,"ci": etppt_ci},
                
                "niwr_bins_values": df_niwr[df_niwr["MONTH"] == month].iloc[0, 3:mid].to_list(),  # the binned means for niwr are in the columns starting from the 4th column to the second to last column, so we can use this to extract them and convert to a dictionary
                "niwr_bins_counts": df_niwr[df_niwr["MONTH"] == month].iloc[0, mid:-1].to_list(),  # the binned counts for
                "niwr_stats": {"weighted_mean": niwr_wt_mean,"variance": niwr_variance,"std": niwr_std,"n_total": niwr_n_total,"se": niwr_se,"ci": niwr_ci}
            }
            data.append(month_data)
                
        result = {
            "geometry": geometry,
            "featureID": featureID,
            "crop": crop,
            "units": "inches",
            "bin_labels": bin_labels,  # the bin labels are the column names for the binned means and counts
            "monthly_data": data
        }
    
        return result
    
    except ValueError as e:
        globals.crop_management_logger.error(f"ValueError encountered: {e}")
        return {"error": f"ValueError encountered: {e}"}
    except Exception as e:
        globals.crop_management_logger.error(f"Exception encountered: {e}")
        return {"error": f"Exception encountered: {e}"}
    
    
def cm_get_crops(geometry, featureID, minCount):
    ''' 
    this function takes a geometry, featureID, and minCount as input and returns the list of crops in that feature 
    with at least minCount rows of data
    '''    
    # load the summarized, binned  ET data
    globals.crop_management_logger.info(f"Fetching crops for geometry {geometry}, feature {featureID} with minCount {minCount}...")
    try:
        df_et = pd.read_parquet(f"./crop_management/data/{geometry}/{OR_ET_PARQUET}_{geometry}.parquet") #, columns=["District", "CROP", "MONTH", "Total_Count"])
    
        # load CDL crop code to name mapping
        with open(OR_CROP_CDL_CODES, "r") as f:
            crop_dict = json.load(f)
 
        # filter the data for the specified district and crop
        if geometry == "WMD":
            column = "District"
        elif geometry == "HUC8":
            column = "HUC8"
        elif geometry == "County":
            column = "County"        
        
        globals.crop_management_logger.info(f"Filtering data for geometry {geometry}, feature {featureID} and minCount {minCount}...")
        df_et = df_et[(df_et[column] == featureID) & (df_et["Total_Count"] > 12*minCount)].reset_index(drop=True)
        globals.crop_management_logger.info(f"...filtered data has {len(df_et)} rows")
    
        seasonal_et_totals = {}  # key = crop code, value = seasonal total et for that crop in that district
        seasonal_et_cis = {} # key = crop code, value = confidence interval for the seasonal total et for that crop in that district
    
        columns = df_et.columns.tolist()[3:]  # drop the MONTH column
        mid = int(len(columns)/2)+2     
    
        for crop in crop_dict.keys():
            globals.crop_management_logger.info(f"Calculating seasonal totals and CIs for crop {crop} of {len(crop_dict.keys())}...")
            crop_code = int(crop)
            df_crop = df_et[df_et["CROP"] == crop_code]
         
            if len(df_crop) > 0:
                seasonal_total_et = 0
                seasonal_total_variance = 0
                monthly_n_values = []
            
                for month in range(1,13):
                    df_crop_month = df_crop[df_crop["MONTH"] == month]
                    # is there any data for this month? if so, calculate the monthly stats and add to the seasonal totals. If not, skip to the next month
                    if (len(df_crop_month) > 0):
                        et_values = df_crop_month.iloc[0,3:mid+1].tolist()
                        et_counts = df_crop_month.iloc[0,mid+1:-1].astype(int).tolist()
                        wt_mean, variance, std, n_total, se, ci = get_stats(et_values, et_counts)
                        seasonal_total_et += wt_mean
                        seasonal_total_variance += variance
                        monthly_n_values.append(n_total)
                    
                # Calculate seasonal CI using proper variance propagation
                # For a sum of independent variables: var(sum) = sum(var), se(sum) = sqrt(sum of variances)
                seasonal_total_std = np.sqrt(seasonal_total_variance)
            
                # Use harmonic mean of monthly sample sizes for degrees of freedom
                #globals.crop_management_logger.info(f"Calculating seasonal CI for crop {crop_code} with monthly n values: {monthly_n_values}")
                nSum = sum(monthly_n_values)
                if nSum > 0:
                    n_harmonic = len([n for n in monthly_n_values if n > 0]) / sum(1.0/n for n in monthly_n_values if n > 0)
                else:
                    n_harmonic = 0
            
                seasonal_se = seasonal_total_std
                df_seasonal = max(1, int(n_harmonic) - 1)
                seasonal_ci = stats.t.interval(0.95, df_seasonal, loc=seasonal_total_et, scale=seasonal_se)
                    
                seasonal_et_totals[crop_code] = seasonal_total_et
                seasonal_et_cis[crop_code] = tuple(float(num) for num in seasonal_ci)
    
        df_et = df_et[df_et["MONTH"] == 1].reset_index(drop=True)
        crops = []
        counts = []
        for _, row in df_et.iterrows():
            crop_code = row["CROP"]
        
            if str(int(crop_code)) in crop_dict:
                total_count = row["Total_Count"]
                crops.append({"code": int(crop_code), 
                              "name": crop_dict[str(int(crop_code))],
                              "counts": int(total_count),
                              "seasonal_et_total": seasonal_et_totals.get(crop_code, 0),
                              "seasonal_et_ci": seasonal_et_cis.get(crop_code, (0, 0))
                             })
                counts.append({"code": int(crop_code), "count": int(total_count)})
            
        globals.crop_management_logger.info(f"Returning {len(crops)} crops for {geometry} {featureID} with minCount {minCount}") 
        return { "geometry": geometry, "featureID": featureID, "crops": crops, "counts": counts}
    except ValueError as e:
        globals.crop_management_logger.error(f"ValueError encountered: {e}")
        return {"error": f"ValueError encountered: {e}"}
    except Exception as e:
        globals.crop_management_logger.error(f"Exception encountered: {e}")
        return {"error": f"Exception encountered: {e}"}


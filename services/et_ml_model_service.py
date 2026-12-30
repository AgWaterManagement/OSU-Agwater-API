import xgboost as xgb
import pandas as pd
import numpy as np
import re
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from pathlib import Path
from sklearn.metrics import mean_squared_error, r2_score

# Directories where the models are stored
KC_MODELS_DIR = Path("D:\\Websites\\AgWaterAPI\\ET_ML_Tool\\kc_models")
TOP_MODELS_DIR = Path("D:\\Websites\\AgWaterAPI\\ET_ML_Tool\\top_models")

RESULTS_ROOT = Path("D:\\Websites\\AgWaterAPI\\ET_ML_Tool\\results")
PLOT_DIR = RESULTS_ROOT / "plots"

GROWING_SEASON_MONTHS = [3, 4, 5, 6, 7, 8, 9, 10]

FIELDS = {
    #'Hazelnut':    {'GID': 666701, 'Field': 'ORx_70145',  'Lat': 45.0984, 'Lon': -123.3113, 'File': 'hazelnut_field_tower2_ET_mm_day.xlsx', 'Model': 'Other_Tree_Crops', 'Overrides': {'ITYPE': 5.0, 'srctype': 2.0}, 'Is_Tower': True},
    'Pears':       {'GID': 578007, 'Field': 'ORx_179326', 'Lat': 42.4520, 'Lon': -122.8970, 'Sheet': 'pears', 'Model': 'Pears', 'Is_Tower': False},
    'Alfalfa':     {'GID': 566947, 'Field': 'ORx_161137', 'Lat': 42.1040, 'Lon': -121.7080, 'Sheet': 'alfalfa', 'Model': 'Alfalfa', 'Is_Tower': False},
    'Blueberries': {'GID': 658389, 'Field': 'ORx_89533',  'Lat': 44.8420, 'Lon': -123.1570, 'Sheet': 'blueberries', 'Model': 'Blueberries', 'Is_Tower': False},
    'Squash':      {'GID': 648685, 'Field': 'ORx_100329', 'Lat': 44.5657, 'Lon': -123.2297, 'Sheet': 'squash', 'Model': 'Squash', 'Is_Tower': False}
}

INCH_TO_MM = 25.4
LEADS = [1, 2, 3, 4, 5, 6, 7]
LEAD_COLORS = {1: '#d62728', 2: '#ff7f0e', 3: '#bcbd22', 4: '#2ca02c', 5: '#17becf', 6: '#1f77b4', 7: '#9467bd'}


def analyze_model_features(model_dir):
    print(f"\n   📂 Scanning XGBoost models in: {model_dir.name}")
    all_required_features = set()
    lead_features = {}

    for lead in LEADS:
        model_file = model_dir / f"Model_Top_Lead{lead}.json"
        if not model_file.exists():
            print(f"      ⚠️ Lead {lead}: Model file not found.")
            continue
            
        try:
            model = xgb.XGBRegressor()
            model.load_model(model_file)
            features = model.get_booster().feature_names
            all_required_features.update(features)
            lead_features[lead] = features
            print(f"      ✅ Lead {lead}: Found {len(features)} features")
        except Exception as e:
            print(f"      ❌ Lead {lead}: Error loading model - {e}")

    sorted_features = sorted(list(all_required_features))
    print("      " + "="*50)
    print(f"      📋 MASTER FEATURE LIST ({len(sorted_features)} Unique Features)")
    print(f"      {sorted_features}")
    print("      " + "="*50 + "\n")
    return sorted_features, lead_features


def satisfy_features(df, required_features, is_noaa=False):
    df = df.copy()
    
    if 'tmax_c' in df.columns and 'tmin_c' in df.columns:
        df['tmean'] = (df['tmax_c'] + df['tmin_c']) / 2
        es_tmax = 0.6108 * np.exp((17.27 * df['tmax_c']) / (df['tmax_c'] + 237.3))
        es_tmin = 0.6108 * np.exp((17.27 * df['tmin_c']) / (df['tmin_c'] + 237.3))
        df['es_kpa'] = (es_tmax + es_tmin) / 2
        df['ea_kpa'] = df['es_kpa'] * 0.5 
        df['vpd_kpa'] = (df['es_kpa'] - df['ea_kpa']).clip(lower=0)
        
        df['crop_year'] = df['date'].dt.year
        df.loc[df['date'].dt.month >= 10, 'crop_year'] += 1
        df['gdd_daily'] = (df['tmean'].clip(lower=5, upper=30) - 5).clip(lower=0)
        df['accumulated_gdd'] = df.groupby('crop_year')['gdd_daily'].cumsum()
        
    if 'u2_ms' in df.columns and 'vpd_kpa' in df.columns: df['advection_index'] = df['u2_ms'] * df['vpd_kpa']

    if 'prcp_mm' in df.columns and 'eto_bc_mm' in df.columns:
        precip_30 = df['prcp_mm'].rolling(30, min_periods=1).sum()
        eto_30 = df['eto_bc_mm'].rolling(30, min_periods=1).sum()
        df['CWD_30'] = precip_30 - eto_30
        df['Aridity_30'] = precip_30 / (eto_30 + 0.001) # THE +0.001 to ensure we do not divide /0
        df['PPT_monthly_raw'] = precip_30

    for feat in required_features:
        if "eto_lead_" in feat and feat not in df.columns:
            try:
                lead_n = int(feat.split("_")[-1])
                if is_noaa: df[feat] = df[f'day_{lead_n}'] if f'day_{lead_n}' in df.columns else np.nan
                else: df[feat] = df['eto_bc_mm'].shift(-lead_n)
            except: pass

    for feat in required_features:
        if feat in df.columns: continue
        
        if "_x_" in feat:
            parts = feat.split("_x_")
            v1, v2 = parts[0], parts[1]
            if v1 == 'prcp': v1 = 'prcp_mm'
            if v2 == 'eto': v2 = 'eto_bc_mm'
            if v1 in df.columns and v2 in df.columns: df[feat] = df[v1] * df[v2]
        
        elif "_roll" in feat:
            match = re.search(r"([a-zA-Z_]+)_roll(\d+)", feat)
            if match:
                base_var, window = match.group(1), int(match.group(2))
                if base_var in ['precip', 'prcp']: base_var = 'prcp_mm'
                if base_var == 'eto': base_var = 'eto_bc_mm'
                if base_var in df.columns: df[feat] = df[base_var].rolling(window, min_periods=1).mean()

        elif "_lag" in feat:
            parts = feat.split("_lag")
            base_var = parts[0]
            try:
                lag_n = int(parts[1])
                if base_var in df.columns: df[feat] = df[base_var].shift(lag_n)
            except: pass

        elif feat in ['doy_sin', 'sin_doy']: df[feat] = np.sin(2 * np.pi * df['doy'] / 365.0)
        elif feat == 'doy_cos': df[feat] = np.cos(2 * np.pi * df['doy'] / 365.0)

    lead_cols = [c for c in df.columns if "eto_lead_" in c]
    other_cols = [c for c in df.columns if c not in lead_cols]
    df[other_cols] = df[other_cols].bfill().fillna(0)
    
    return df


def run_predictions(df, cfg, lead_features):
    predictions = {}
    model_dir = None
    for folder in RESULTS_ROOT.iterdir():
        if folder.is_dir() and cfg['Model'].lower() in folder.name.lower(): model_dir = folder
    
    for lead in LEADS:
        model_file = model_dir / f"Model_Top_Lead{lead}.json"
        if not model_file.exists(): continue
            
        model = xgb.XGBRegressor()
        model.load_model(model_file)
        req_feats = lead_features[lead]
        
        pred_df = pd.DataFrame({'date': df['date']})
        df_gridmet = satisfy_features(df.copy(), req_feats, is_noaa=False)
        df_noaa = satisfy_features(df.copy(), req_feats, is_noaa=True)

        if lead == 1:
            print(f"   📊 DIAGNOSTIC TABLE (Lead +1, expects {len(req_feats)} features):")
            diag = pd.DataFrame({
                "Feature": req_feats,
                "GridMET_Valid": [df_gridmet[f].notna().sum() if f in df_gridmet else 0 for f in req_feats],
                "NOAA_Valid": [df_noaa[f].notna().sum() if f in df_noaa else 0 for f in req_feats]
            })
            print(diag.to_string(index=False))

        pred_df[f'GridMET_Lead{lead}'] = np.nan
        if all(f in df_gridmet.columns for f in req_feats):
            valid_g = df_gridmet[req_feats].notna().all(axis=1)
            if valid_g.any(): pred_df.loc[valid_g, f'GridMET_Lead{lead}'] = model.predict(df_gridmet.loc[valid_g, req_feats].astype('float32'))
        
        pred_df[f'NOAA_Lead{lead}'] = np.nan 
        if all(f in df_noaa.columns for f in req_feats):
            valid_n = df_noaa[req_feats].notna().all(axis=1)
            if valid_n.any(): pred_df.loc[valid_n, f'NOAA_Lead{lead}'] = model.predict(df_noaa.loc[valid_n, req_feats].astype('float32'))
        
        predictions[lead] = pred_df
        
    return predictions



def plot_cumulative_water_use(df, crop_name):
    print("   💧 Generating Cumulative Water Use Plot with Totals & Bias...")
    cdf = df.sort_values('date').dropna(subset=['ET_obs']).copy()
    if cdf.empty: return
    
    fig, ax = plt.subplots(figsize=(12, 7))
    total_obs = cdf['ET_obs'].sum()
    
    # DYNAMIC GROUND TRUTH LABEL
    obs_label = "EC Tower ETa" if crop_name.lower() == "hazelnut" else "LI-COR ETa"
    ax.plot(cdf['date'], cdf['ET_obs'].cumsum(), 'k-', lw=3, label=f'{obs_label} ({total_obs:.0f} mm)')
    
    # Define distinct color palettes for the 3 lead times
    g_colors = {1: '#2ca02c', 4: '#1f77b4', 7: '#9467bd'} # Green, Blue, Purple
    n_colors = {1: '#bcbd22', 4: '#ff7f0e', 7: '#d62728'} # Gold, Orange, Red
    
    for lead in [1, 4, 7]:
        g_col, n_col = f'GridMET_Lead{lead}', f'NOAA_Lead{lead}'
        
        if g_col in cdf.columns and cdf[g_col].notna().sum() > 10:
            total_g = cdf[g_col].sum()
            bias_g = ((total_g - total_obs) / total_obs) * 100
            # INJECT TOTAL WATER USE INTO THE LEGEND
            ax.plot(cdf['date'], cdf[g_col].cumsum(), linestyle='--', lw=2, color=g_colors.get(lead, 'blue'), 
                    label=f'+{lead}d GridMET ({total_g:.0f} mm | Bias: {bias_g:+.1f}%)')
            
        if n_col in cdf.columns and cdf[n_col].notna().sum() > 10:
            total_n = cdf[n_col].sum()
            bias_n = ((total_n - total_obs) / total_obs) * 100
            # INJECT TOTAL WATER USE INTO THE LEGEND
            ax.plot(cdf['date'], cdf[n_col].cumsum(), linestyle=':', lw=2.5, alpha=0.8, color=n_colors.get(lead, 'red'), 
                    label=f'+{lead}d NWS FRET ({total_n:.0f} mm | Bias: {bias_n:+.1f}%)')
            
    ax.set_title(f"{crop_name} Cumulative ETa", fontsize=14, fontweight='bold')
    ax.set_ylabel("Cumulative ETa [mm]")
    ax.legend(loc='upper left')
    ax.grid(True, alpha=0.4)
    ax.xaxis.set_major_formatter(mdates.DateFormatter('%b %Y'))
    
    plt.tight_layout()
    plt.savefig(PLOT_DIR / f"{crop_name}_Cumulative_ET.png", dpi=300)
    plt.close()

def generate_report(obs, preds, crop_name):
    start_plot, end_plot = obs['date'].min(), obs['date'].max()
    print(f"   📅 Comparison Range: {start_plot.date()} to {end_plot.date()}")

    master = obs.copy()
    for lead, df_p in preds.items(): master = pd.merge(master, df_p, on='date', how='inner')
    if master.empty: print("   ❌ No common dates."); return

    print(f"\n📊 {crop_name} ACCURACY REPORT (Matched Days)")
    print("-" * 84)
    print(f"{'Lead':<6} | {'GridMET RMSE':<14} {'NOAA RMSE':<14} | {'GridMET R2':<12} {'NOAA R2':<12}")
    print("-" * 84)
    for lead in LEADS:
        g_col, n_col = f'GridMET_Lead{lead}', f'NOAA_Lead{lead}'
        g_rmse, g_r2, n_rmse, n_r2 = "N/A", "N/A", "N/A", "N/A"
        
        if g_col in master.columns:
            v = master[[g_col, 'ET_obs']].dropna()
            if len(v) > 5: g_rmse, g_r2 = f"{np.sqrt(mean_squared_error(v['ET_obs'], v[g_col])):.3f}", f"{r2_score(v['ET_obs'], v[g_col]):.3f}"
                
        if n_col in master.columns:
            v = master[[n_col, 'ET_obs']].dropna()
            if len(v) > 5: n_rmse, n_r2 = f"{np.sqrt(mean_squared_error(v['ET_obs'], v[n_col])):.3f}", f"{r2_score(v['ET_obs'], v[n_col]):.3f}"

        if g_rmse != "N/A" or n_rmse != "N/A":
            print(f"+{lead:<5} | {g_rmse:<14} {n_rmse:<14} | {g_r2:<12} {n_r2:<12}")

    idx_range = pd.date_range(start_plot, end_plot)
    master_gap = master.set_index('date').reindex(idx_range).reset_index().rename(columns={'index': 'date'})
    
    fig, axes = plt.subplots(2, 1, figsize=(14, 10), sharex=True)
    fig.suptitle(f"{crop_name} Physical Validation: GridMET BC vs. NWS FRET Forecasts", fontsize=16, fontweight='bold', y=0.98)
    
    # Dynamic label for the ground truth based on crop
    obs_label = "EC Tower" if crop_name.lower() == "hazelnut" else "LI-COR"
    
    for ax in axes:
        ax.plot(master_gap['date'], master_gap['ET_obs'], 'k-', lw=2.5, label=obs_label, alpha=0.9)
        ax.set_ylabel("ETa [mm/day]"); ax.grid(True, linestyle=':', alpha=0.6)
        ax.xaxis.set_major_locator(mdates.MonthLocator())
        ax.xaxis.set_major_formatter(mdates.DateFormatter('%b %Y'))

    # Top: GridMET
    if 'GridMET_Lead1' in master_gap.columns: axes[0].plot(master_gap['date'], master_gap['GridMET_Lead1'], color='#2ca02c', linestyle='-', lw=1.2, alpha=0.7, label='+1d GridMET')
    if 'GridMET_Lead4' in master_gap.columns: axes[0].plot(master_gap['date'], master_gap['GridMET_Lead4'], color='#1f77b4', linestyle='--', lw=1.5, label='+4d GridMET')
    if 'GridMET_Lead7' in master_gap.columns: axes[0].plot(master_gap['date'], master_gap['GridMET_Lead7'], color='#9467bd', linestyle='-.', lw=1.5, label='+7d GridMET')
    axes[0].set_title("V21 Performance (GridMET BC ETo)")
    axes[0].legend(bbox_to_anchor=(1.02, 1), loc='upper left')

    # Bottom: NWS FRET
    if 'NOAA_Lead1' in master_gap.columns: axes[1].plot(master_gap['date'], master_gap['NOAA_Lead1'], color='#bcbd22', linestyle='-', lw=1.2, alpha=0.7, label='+1d NWS FRET')
    if 'NOAA_Lead4' in master_gap.columns: axes[1].plot(master_gap['date'], master_gap['NOAA_Lead4'], color='#ff7f0e', linestyle='--', lw=1.5, label='+4d NWS FRET')
    if 'NOAA_Lead7' in master_gap.columns: axes[1].plot(master_gap['date'], master_gap['NOAA_Lead7'], color='#d62728', linestyle=':', lw=1.5, label='+7d NWS FRET')
    axes[1].set_title("V21 (NWS FRET)")
    axes[1].legend(bbox_to_anchor=(1.02, 1), loc='upper left')

    fig.autofmt_xdate(rotation=30)
    plt.tight_layout()
    plt.savefig(PLOT_DIR / f"{crop_name}_Validation_TimeSeries.png", dpi=300, bbox_inches='tight')
    plt.close()

    plot_cumulative_water_use(master, crop_name)



def main():
    # Step 1: Analyze model features for each crop specified in the FIELDS dictionary
    # The models are stored in the TOP_MODELS_DIR, and we will look for
    # folders that match the 'Model' key in the FIELDS config
    for crop_name, cfg in FIELDS.items():
        print(f"\n{'#' * 60}\n🔍 ANALYZING MODELS FOR: {crop_name}\n{'#' * 60}")
        model_dir = None
        for folder in TOP_MODELS_DIR.iterdir():
            if folder.is_dir() and cfg['Model'].lower() in folder.name.lower():
                model_dir = folder
                break
        
        if model_dir is None:
            print(f"   ❌ No model directory found for {crop_name}. Skipping...")
            continue
        
        _, lead_features = analyze_model_features(model_dir)

        # Step 2: Load observed ET data for the crop
        obs_file = Path("D:\\Websites\\AgWaterAPI\\ET_ML_Tool\\observed_data") / cfg['Sheet'] / f"{cfg['Field']}_ET_obs.xlsx"
        if not obs_file.exists():
            print(f"   ❌ Observed data file not found for {crop_name} at {obs_file}. Skipping...")
            continue
        
        obs_df = pd.read_excel(obs_file, parse_dates=['date'])
        obs_df = obs_df.sort_values('date').reset_index(drop=True)
        
        # Step 3: Run predictions using the loaded models
        predictions = run_predictions(obs_df, cfg, lead_features)
        
        # Step 4: Generate report and plots comparing predictions to observations
        generate_report(obs_df, predictions, crop_name)


if __name__ == "__main__":
    main()
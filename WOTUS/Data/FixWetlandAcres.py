# read a parquet file 'parquet/wetlands_reduced/WV_WOTUS_Wetlands_reduced.parquet'
# convert the "ACRES" column to from sq meter to acres, and save the file 
# as 'parquet/wetlands_reduced/WV_WOTUS_Wetlands_reduced_acres.parquet'

import pandas as pd


def FixWVWetlandAcres():
    # read the parquet file
    df = pd.read_parquet('parquet/wetlands_reduced/WV_WOTUS_Wetlands_reduced.parquet')
    print(df.columns)

    # convert the "ACRES" column from sq meter to acres 
    df['ACRES'] = df['ACRES'] * 0.000247105
    # save the file as 'parquet/wetlands_reduced/WV_WOTUS_Wetlands_reduced_acres.parquet'
    df.to_parquet('parquet/wetlands_reduced/WV_WOTUS_Wetlands_reduced_acres.parquet')


def FixCONUSWetlandAcres():
    # read the parquet file
    df = pd.read_parquet('parquet/wetlands_reduced/All_States_WOTUS_Wetlands_reduced.parquet')
    print(df.columns)

    # convert the "ACRES" column from sq meter to acres for any records that have
    # "State" column value of "WV"    
    df.loc[df['State'] == 'WV', 'ACRES'] = df.loc[df['State'] == 'WV', 'ACRES'] * 0.000247105
    
    # save the file as 'parquet/wetlands_reduced/CONUS_WOTUS_Wetlands_reduced_acres.parquet'
    df.to_parquet('parquet/wetlands_reduced/All_States_WOTUS_Wetlands_reduced_acres.parquet')



if __name__ == "__main__":
    #FixWVWetlandAcres()
    FixCONUSWetlandAcres()
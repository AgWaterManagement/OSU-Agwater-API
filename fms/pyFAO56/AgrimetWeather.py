"""
########################################################################
The azmet_maricopa.py module contains the AzmetMaricopa class, which
inherits from the pyfao56 Weather class in weather.py. AzmetMaricopa
provides specific I/O functionality for obtaining required weather input
data from the Arizona Meteorological Network (AZMET) station in
Maricopa, Arizona.

01/07/2016 Initial Python functions developed by Kelly Thorp
11/04/2021 Finalized updates for inclusion in the pyfao56 Python package
########################################################################
"""

from pyfao56 import Weather
import datetime
import urllib3
import math
import pandas as pd
from pyfao56.tools import Forecast

from services.agrimet_service import get_agrimet_station_daily_weather_data

class Agrimet(Weather):
    """A class for obtaining weather data for Maricopa, Arizona

    Obtains and prepares weather data from the Arizona Meteorological
    Network (AZMET) station in Maricopa, Arizona. If necessary, obtains
    a 7-day weather forecast for Maricopa from the National Digital
    Forecast Database (NDFD) using the Forecast class in forecast.py.
    Computes ASCE Standardized Reference Evapotranspiration for the
    resulting data set. Checks for missing weather data. The class
    inherits from the pyfao56 Weather class.

    Attributes
    ----------
    rfcrp : str
        Type of reference crop  - Short ('S') or Tall ('T')
    z : float
        Weather station elevation (z) (m)
    lat : float
        Weather station latitude (decimal degrees)
    wndht : float
        Weather station wind speed measurement height (m)
    cnames : list
        Column names for wdata
    wdata : DataFrame
        Weather data as float
        index - Year and day of year as string ('yyyy-ddd')
        columns - ['Srad','Tmax','Tmin','Tdew','RHmax','RHmin',
                   'Wndsp','Rain','ETref','MorP']
            Srad  - Incoming solar radiation (MJ/m2)
            Tmax  - Daily maximum air temperature (deg C)
            Tmin  - Daily minimum air temperature (deg C)
            Vapr  - Daily average vapor pressure (kPa)
            Tdew  - Daily average dew point temperature (deg C)
            RHmax - Daily maximum relative humidity (%)
            RHmin - Daily minimum relative humidity (%)
            Wndsp - Daily average wind speed (m/s)
            Rain  - Daily precipitation (mm)
            ETref - Daily reference ET (mm)
            MorP  - Measured ('M') or Predicted ('P') data

    Methods
    -------
    customload(start,end,usefc=True)
        Overridden method from the pyfao56 Weather class to provide
        customization for loading weather data from the Maricopa AZMET
        station and weather forecasts from the National Digital Forecast
        Database (NDFD).
    """

    def customload(self,start,end,rfcrp='S',usefc=True, input_data=None):
        """Prepare the wdata DataFrame with required weather data.

        Parameters
        ----------
        start : str
            Simulation start year and doy ('mm-dd-yyyy')
        end   : str
            Simulation end year and doy ('mm-dd-yyyy')
        rfcrp : str, optional
            Define the reference crop (default='S')
        usefc : bool, optional
            Use the 7-day NDFD weather forecast or not (default=True)
        """

        #Define Agrimet weather station parameters
        self.rfcrp = input_data.get('rfcrp', 'S')   #Set the reference crop
        self.z     = input_data.get('z', 361.000) #Weather station elevation (z) (m)
        self.lat   = input_data.get('lat', 33.0690) #Weather station latitude (deg)
        self.wndht = input_data.get('wndht', 3.00000) #Wind speed measurement height (m)

        #Retrieve Agrimet weather history for specified station
        #print('Retrieving Agrimet weather history for specified station...')
        station = input_data.get('station', 'CRVO')
        
        # get weatehr data for that station location
        results = get_agrimet_station_daily_weather_data(station_id=input_data.get('station'), start_date=input_data.get('start_date'), end_date=input_data.get('end_date'))
        weather_data = results["weather_data"]
        
        Year_DOY=[]
        Srad=[]
        Tmax=[]
        Tmin=[]
        Vapr=[]
        Tdew=[]
        RHmax=[]
        RHmin=[]
        Wndsp=[]
        Rain=[]
        ETref=[]
        MorP=[]
    
        # agrimet: https://www.usbr.gov/pn/agrimet/webarcread.html
        # pyFAO56: https://github.com/kthorp/pyfao56/blob/main/src/pyfao56/custom/azmet_maricopa.py

        for record in weather_data:
        
            date_str = record.get('DATE')
            date_obj = datetime.datetime.strptime(date_str, '%m/%d/%Y')
            year = date_obj.year
            doy = date_obj.timetuple().tm_yday
            record['Year_DOY'] = f'{year:04d}-{doy:03d}'
            Year_DOY.append(record.get('Year_DOY'))
            
            Srad.append(record.get('SR') * 0.04184)  # langleys to MJ/m2: 1 langley = 0.04184 MJ/m2
            Tmax.append((record.get('MX') - 32) * 5/9)      # F to C: (F - 32) * 5/9
            Tmin.append((record.get('MN') - 32) * 5/9)      # F to C: (F - 32) * 5/9

            TMean = (record.get('MX') + record.get('MN')) / 2
            Vapr_value = 0.61078 * math.exp((17.27 * TMean) / (TMean + 237.3))  # Teten's equation for saturation vapor pressure
            Vapr.append(Vapr_value)  # kPa

            Tdew.append((record.get('YM') - 32) * 5/9)  # F to C: (F - 32) * 5/9
            RHmax.append(record.get('TA')*1.1)   # percent relative humidity
            RHmin.append(record.get('TA')*0.9)   # percent relative humidity
            Wndsp.append(record.get('UA') * 0.44704)  # mph to m/s: 1 mph = 0.44704 m/s
            Rain.append(record.get('PP') * 25.4)  # inches to mm: 1 inch = 25.4 mm
            ETref.append(record.get('ETOS') * 25.4)  # inches to mm: 1 inch = 25.4 mm
            MorP.append('M')  # Measured data

        #If needed and wanted, update wdata with 7-day NDFD forecast
        #if usefc:    # needfuture and usefc:
        #    fc = Forecast( 33.069, -111.972, wndht=self.wndht)
        #    fc.getforecast()
        #    for i in list(range(-1,10)):
        #        day = today + datetime.timedelta(days=i)
        #        key = day.strftime('%Y-%j')
        #        for item in ['Tmax','Tmin','Tdew','Wndsp']:
        #            val = fc.forecast.loc[key,item]
        #            if not math.isnan(val):
        #                self.wdata.loc[key,item] = val

        #Compute ASCE Standardized Reference ET
        for index, row in self.wdata.iterrows():
            etref = self.compute_etref(index)
            self.wdata.loc[index,'ETref'] = etref

        #Check for NaN
        lessvapr = self.wdata    # .drop('Vapr', axis=1)
        nanrows = lessvapr.isna().any(1).to_numpy().nonzero()[0]
        if len(nanrows) > 0:
            print('There were problems with the following records:')
            for item in nanrows:
                print(self.wdata.iloc[item])
        else:
            print('The weather data was loaded with no issue.')
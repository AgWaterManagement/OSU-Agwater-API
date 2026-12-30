# api_daily_test.py
# This Python scrip file is intended to be run once every day during the moring to run and check API
# endpoints, reporting to a sysadmin if any of the APIs or services are not functioning as intended.


import netCDF4 as nc
import numpy as np

# netCDF files for ET and percipitation data at a specific lat-lon location
WOTUS_ET_NETCDF = 'D:\\Websites\\AgWaterAPI\\WOTUS\\Data\\climate\\pet_1995-2025.nc'
WOTUS_PR_NETCDF = 'D:\\Websites\\AgWaterAPI\\WOTUS\\Data\\climate\\pr_1995-2025.nc'


def get_variable_at_latlon(netCDF_file, variable_name, target_lat, target_lon):
    """
    Retrieve the value of a variable from a NetCDF file at the closest lat/lon point.

    Parameters:
        netCDF_file (str): Path to the NetCDF file.
        variable_name (str): Name of the variable to extract.
        target_lat (float): Target latitude.
        target_lon (float): Target longitude.

    Returns:
        dict: Contains the value, nearest lat/lon, and indices.
    """
    try:
        # Open NetCDF file
        ds = nc.Dataset(netCDF_file, 'r')

        # Read latitude and longitude arrays
        latitudes = ds.variables['latitude'][:] if 'latitude' in ds.variables else ds.variables['lat'][:]
        longitudes = ds.variables['longitude'][:] if 'longitude' in ds.variables else ds.variables['lon'][:]

        # Handle longitude wrap-around (e.g., -180 to 180 vs 0 to 360)
        if np.any(longitudes > 180) and target_lon < 0:
            target_lon += 360
        elif np.any(longitudes < 0) and target_lon > 180:
            target_lon -= 360

        # Find nearest indices
        lat_idx = np.abs(latitudes - target_lat).argmin()
        lon_idx = np.abs(longitudes - target_lon).argmin()

        # Extract variable
        var_data = ds.variables[variable_name][:]
        
        # Handle time dimension if present
        if var_data.ndim == 3:  # (time, lat, lon)
            value = var_data[:, lat_idx, lon_idx]  # all times
        elif var_data.ndim == 2:  # (lat, lon)
            value = var_data[lat_idx, lon_idx]
        else:
            raise ValueError("Unsupported variable dimensions.")

        # Close dataset
        ds.close()

        return {
            "value": value,
            "nearest_lat": float(latitudes[lat_idx]),
            "nearest_lon": float(longitudes[lon_idx]),
            "lat_index": lat_idx,
            "lon_index": lon_idx
        }

    except FileNotFoundError:
        raise FileNotFoundError(f"NetCDF file '{netCDF_file}' not found.")
    except KeyError:
        raise KeyError(f"Variable '{variable_name}' not found in the NetCDF file.")
    except Exception as e:
        raise RuntimeError(f"Error reading NetCDF file: {e}")


def list_netcdf_variables(file_path):
    """List variables, dimensions, and attributes in a NetCDF file."""
    # Open the NetCDF file
    dataset = nc.Dataset(file_path, 'r')

    # List all variable names
    variables = list(dataset.variables.keys())
    print("Variables:", variables)

    # Close the dataset
    dataset.close()

    # try:
    #     print(f"Opening NetCDF file: {file_path}")
    #     # Open NetCDF file in read-only mode
    #     nc = nc.Dataset(file_path, mode='r')

    #     print(f"\nNetCDF File: {file_path}")
    #     print("=" * 50)

    #     # List dimensions
    #     print("\nDimensions:")
    #     for dim_name, dim in nc.dimensions.items():
    #         print(f"  {dim_name}: size={len(dim)}")

    #     # List variables
    #     print("\nVariables:")
    #     for var_name, var in nc.variables.items():
    #         dims = ", ".join(var.dimensions)
    #         dtype = str(var.dtype)
    #         print(f"  {var_name} ({dtype}) dims=({dims})")

    #         # List variable attributes
    #         for attr_name in var.ncattrs():
    #             print(f"    - {attr_name}: {getattr(var, attr_name)}")

    #     # List global attributes
    #     print("\nGlobal Attributes:")
    #     for attr_name in nc.ncattrs():
    #         print(f"  {attr_name}: {getattr(nc, attr_name)}")

    #     # With everything read, close the netCDF file
    #     nc.close()

    # except Exception as e:
    #     print(f"Error reading NetCDF file: {e}")

# Example usage
if __name__ == "__main__":
    # nc_path = WOTUS_ET_NETCDF
    # var_name = "potential_evapotranspiration_monthly_mean_climatology"  # Change to your variable name
    nc_path = WOTUS_PR_NETCDF
    var_name = "precipitation_amount_monthly_mean_climatology"
    lat = 44.56457
    lon = -123.26204

    list_netcdf_variables(nc_path)

    result = get_variable_at_latlon(nc_path, var_name, lat, lon)
    print(f"Nearest point: lat={result['nearest_lat']}, lon={result['nearest_lon']}")
    print(f"Value(s): {result['value']}")
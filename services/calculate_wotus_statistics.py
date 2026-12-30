import pandas as pd
import json

WOTUS_WETLANDS_REDUCED_PARQUET = 'D:\\Websites\\AgWaterAPI\\WOTUS\\Data\\parquet\\wetlands_reduced\\All_States_WOTUS_Wetlands_reduced.parquet'
WOTUS_WETLANDS_PARQUET = 'D:\\Websites\\AgWaterAPI\\WOTUS\\Data\\parquet\\wetlands\\All_States_WOTUS_Wetlands.parquet'
WOTUS_STREAMS_PARQUET = 'D:\\Websites\\AgWaterAPI\\WOTUS\\Data\\parquet\\streams\\All_States_NHD_Flowlines.parquet'

WETLAND_STATS_FILE = "D:\\Websites\\AgWaterAPI\\services\\wetland_stats.json"
STREAM_STATS_FILE = "D:\\Websites\\AgWaterAPI\\services\\stream_stats.json"

def calculate_wotus_statistics():
    """
    This function calculates the overall statistics for WOTUS wetlands and streams.
    For wetlands, it calculates the total number of wetlands per state, and the total area those wetlands cover.
    It also calculates those totals for each state based on the wetland type.

    For streams, it calculates the total number of streams per state, and the total length of those streams.
    It also calculates those totals for each state based on the stream order.

    Once the statistics are calculated, they are returned as dictionaries and can also be saved to JSON files for later use.

    Returns:
        stream_stats_by_state (dict): A dictionary containing stream statistics organized by state and stream order.
        wetland_stats_by_state (dict): A dictionary containing wetland statistics organized by state and wetland type.
    """
    # Load the wotus streams data.
    # IMPORTANT: We are only loading the necessary columns to reduce memory usage and to improve performance.
    streams_df = pd.read_parquet(WOTUS_STREAMS_PARQUET, columns=['streamorde', 'State', 'lengthkm'])

    # For ease of use, we want to save the total stream length for each state and stream order code.
    # This will allow us to quickly return these totals without having to recalculate them each time.
    stream_stats_by_state = {}
    
    # Before finding the stream length and count for each state, we want to find the totals across the entire CONUS
    conus_total_stream_length = streams_df['lengthkm'].sum()
    conus_total_stream_count = len(streams_df)

    # Store the stream stats for the CONUS in the dictionary
    stream_stats_by_state['CONUS'] = {
        'total_stream_length': conus_total_stream_length,
        'total_stream_count': conus_total_stream_count,
        'by_stream_order': {}
    }

    # Next, find the lengths and totals for each stream order in the CONUS
    for stream_order, stream_order_group in streams_df.groupby('streamorde'):
        conus_stream_order_length = stream_order_group['lengthkm'].sum()
        conus_stream_order_count = len(stream_order_group)

        # Add the stream order specific stats for the CONUS
        stream_stats_by_state['CONUS']['by_stream_order'][stream_order] = {
            'total_stream_order_length': conus_stream_order_length,
            'total_stream_order_count': conus_stream_order_count
        }

    # Once we've calculated the CONUS totals, we want to group the data by state to get the totals for each state across all stream orders.
    for state, state_group in streams_df.groupby('State'):
        # Calculate the total stream length and count for the state
        total_stream_length = state_group['lengthkm'].sum()
        total_stream_count = len(state_group)

        # Initialize the state entry in the dictionary if it doesn't exist
        if state not in stream_stats_by_state:
            stream_stats_by_state[state] = {
                'total_stream_length': total_stream_length,
                'total_stream_count': total_stream_count,
                'by_stream_order': {}
            }

        # Next, we want to add the total length and count for specific stream orders
        # within the state. To do this, we will group the state data by stream order.
        for stream_order, stream_order_group in state_group.groupby('streamorde'):
            stream_order_length = stream_order_group['lengthkm'].sum()
            stream_order_count = len(stream_order_group)

            # Add the stream order specific stats
            stream_stats_by_state[state]['by_stream_order'][stream_order] = {
                'total_stream_order_length': stream_order_length,
                'total_stream_order_count': stream_order_count
            }

    # Load the wotus wetlands data.
    # IMPORTANT: We are only loading the necessary columns to reduce memory usage and to improve performance
    wetlands_df = pd.read_parquet(WOTUS_WETLANDS_REDUCED_PARQUET, columns=['ACRES', 'State', 'Wetland_Type_Code'])

    # For ease of use, we want to save the total wetland area for each state and wetland type.
    # This will allow us to quickly return these totals without having to recalculate them each time
    wetland_stats_by_state = {}

    # Before finding the wetland area and count for each state, we want to find the totals across the entire CONUS
    conus_total_wetland_area = wetlands_df['ACRES'].sum()
    conus_total_wetland_count = len(wetlands_df)

    # Store the wetland stats for the CONUS in the dictionary
    wetland_stats_by_state['CONUS'] = {
        'total_wetlands_area': conus_total_wetland_area,
        'total_wetlands_count': conus_total_wetland_count,
        'by_wetland_type': {}
    }

    # Next, find the areas and totals for each wetland type in the CONUS
    for wetland_type, wetland_type_group in wetlands_df.groupby('Wetland_Type_Code'):
        conus_wetland_type_area = wetland_type_group['ACRES'].sum()
        conus_wetland_type_count = len(wetland_type_group)

        # Add the wetland type specific stats for the CONUS
        wetland_stats_by_state['CONUS']['by_wetland_type'][wetland_type] = {
            'total_wetlands_type_area': conus_wetland_type_area,
            'total_wetlands_type_count': conus_wetland_type_count
        }

    # First, we want to group the data by state to get the totals for each state across all wetland types.
    for state, state_group in wetlands_df.groupby('State'):
        # Calculate the total wetland area and count for the state
        total_wetlands_area = state_group['ACRES'].sum()
        total_wetlands_count = len(state_group)

        # Initialize the state entry in the dictionary if it doesn't exist
        if state not in wetland_stats_by_state:
            wetland_stats_by_state[state] = {
                'total_wetlands_area': total_wetlands_area,
                'total_wetlands_count': total_wetlands_count,
                'by_wetland_type': {}
            }

        # Next, we want to add the total area and count for specific wetland types
        # within the state. To do this, we will group the state data by wetland type.
        for wetland_type, wetland_type_group in state_group.groupby('Wetland_Type_Code'):
            wetland_type_area = wetland_type_group['ACRES'].sum()
            wetland_type_count = len(wetland_type_group)

            # Add the wetland type specific stats
            wetland_stats_by_state[state]['by_wetland_type'][wetland_type] = {
                'total_wetlands_type_area': wetland_type_area,
                'total_wetlands_type_count': wetland_type_count
            }


    return stream_stats_by_state, wetland_stats_by_state

if __name__ == "__main__":
    stream_stats, wetland_stats = calculate_wotus_statistics()
    print("WOTUS Wetland Statistics:")
    #print(json.dumps(wetland_stats, indent=2))
    # Save the stats to JSON files for later use
    with open(WETLAND_STATS_FILE, 'w') as f:
        json.dump(wetland_stats, f, indent=2)
    
    print("\nWOTUS Stream Statistics:")
    #print(json.dumps(stream_stats, indent=2))
    with open(STREAM_STATS_FILE, 'w') as f:
        json.dump(stream_stats, f, indent=2)
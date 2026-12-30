import pandas as pd
import io

agrimet_crop_data = [
    {"code": "alfa", "label":"Alfalfa", "emergence_doy": 91, "cover_over_10pct_doy": 100, "cover_over_70pct_doy": 122, "maturation_doy": 139, "end_of_season_doy": 278, "init_crop_coeff": 0.33, "full_cover_coeff": 1.07, "final_crop_coeff": 0.95, "root_depth_start": 4.0, "max_managed_root_depth": 5.0, "management_allowed_depletion": 55},
    {"code": "appl", "label":"Apples", "emergence_doy": 110, "cover_over_10pct_doy": 112, "cover_over_70pct_doy": 149, "maturation_doy": 244, "end_of_season_doy": 278, "init_crop_coeff": 0.39, "full_cover_coeff": 1.05, "final_crop_coeff": 0.50, "root_depth_start": 3.5, "max_managed_root_depth": 3.5, "management_allowed_depletion": 50},
    {"code": "aprc", "label":"Apricots", "emergence_doy": 110, "cover_over_10pct_doy": 112, "cover_over_70pct_doy": 149, "maturation_doy": 220, "end_of_season_doy": 278, "init_crop_coeff": 0.39, "full_cover_coeff": 1.10, "final_crop_coeff": 0.50, "root_depth_start": 3.5, "max_managed_root_depth": 3.5, "management_allowed_depletion": 50},
    {"code": "aspa", "label":"Asparagus", "emergence_doy": 120, "cover_over_10pct_doy": 130, "cover_over_70pct_doy": 214, "maturation_doy": 260, "end_of_season_doy": 278, "init_crop_coeff": 0.36, "full_cover_coeff": 1.00, "final_crop_coeff": 0.87, "root_depth_start": 3.5, "max_managed_root_depth": 5.0, "management_allowed_depletion": 55},
    {"code": "bndr", "label":"Beans (dry)", "emergence_doy": 146, "cover_over_10pct_doy": 156, "cover_over_70pct_doy": 191, "maturation_doy": 211, "end_of_season_doy": 242, "init_crop_coeff": 0.25, "full_cover_coeff": 0.95, "final_crop_coeff": 0.30, "root_depth_start": 0.4, "max_managed_root_depth": 2.5, "management_allowed_depletion": 50},
    {"code": "bngr", "label":"Beans (green)", "emergence_doy": 146, "cover_over_10pct_doy": 150, "cover_over_70pct_doy": 180, "maturation_doy": 200, "end_of_season_doy": 211, "init_crop_coeff": 0.25, "full_cover_coeff": 0.95, "final_crop_coeff": 0.80, "root_depth_start": 0.4, "max_managed_root_depth": 2.5, "management_allowed_depletion": 40},
    {"code": "beet", "label":"Beets (table)", "emergence_doy": 117, "cover_over_10pct_doy": 135, "cover_over_70pct_doy": 195, "maturation_doy": 239, "end_of_season_doy": 276, "init_crop_coeff": 0.40, "full_cover_coeff": 0.88, "final_crop_coeff": 0.79, "root_depth_start": 0.2, "max_managed_root_depth": 2.5, "management_allowed_depletion": 35},
    {"code": "blby", "label":"Blackberries", "emergence_doy": 90, "cover_over_10pct_doy": 95, "cover_over_70pct_doy": 145, "maturation_doy": 190, "end_of_season_doy": 280, "init_crop_coeff": 0.25, "full_cover_coeff": 1.05, "final_crop_coeff": 0.70, "root_depth_start": 3.5, "max_managed_root_depth": 4.0, "management_allowed_depletion": 50},
    {"code": "blub", "label":"Blueberries", "emergence_doy": 85, "cover_over_10pct_doy": 90, "cover_over_70pct_doy": 111, "maturation_doy": 195, "end_of_season_doy": 225, "init_crop_coeff": 0.25, "full_cover_coeff": 1.03, "final_crop_coeff": 0.90, "root_depth_start": 3.0, "max_managed_root_depth": 4.0, "management_allowed_depletion": 50},
    {"code": "blgs", "label":"Bluegrass Seed", "emergence_doy": 72, "cover_over_10pct_doy": 80, "cover_over_70pct_doy": 126, "maturation_doy": 155, "end_of_season_doy": 192, "init_crop_coeff": 0.25, "full_cover_coeff": 0.95, "final_crop_coeff": 0.25, "root_depth_start": 1.0, "max_managed_root_depth": 2.5, "management_allowed_depletion": 50},
    {"code": "broc", "label":"Broccoli", "emergence_doy": 91, "cover_over_10pct_doy": 119, "cover_over_70pct_doy": 160, "maturation_doy": 218, "end_of_season_doy": 243, "init_crop_coeff": 0.50, "full_cover_coeff": 0.87, "final_crop_coeff": 0.80, "root_depth_start": 0.2, "max_managed_root_depth": 2.0, "management_allowed_depletion": 35},
    {"code": "brsp", "label":"Brussel Sprouts", "emergence_doy": 91, "cover_over_10pct_doy": 119, "cover_over_70pct_doy": 160, "maturation_doy": 218, "end_of_season_doy": 243, "init_crop_coeff": 0.58, "full_cover_coeff": 0.88, "final_crop_coeff": 0.79, "root_depth_start": 0.2, "max_managed_root_depth": 2.0, "management_allowed_depletion": 35},
    {"code": "cabb", "label":"Cabbage", "emergence_doy": 91, "cover_over_10pct_doy": 92, "cover_over_70pct_doy": 160, "maturation_doy": 185, "end_of_season_doy": 243, "init_crop_coeff": 0.25, "full_cover_coeff": 1.00, "final_crop_coeff": 0.25, "root_depth_start": 0.5, "max_managed_root_depth": 2.0, "management_allowed_depletion": 40},
    {"code": "can", "label":"Canola", "emergence_doy": 76, "cover_over_10pct_doy": 83, "cover_over_70pct_doy": 122, "maturation_doy": 164, "end_of_season_doy": 183, "init_crop_coeff": 0.20, "full_cover_coeff": 1.05, "final_crop_coeff": 0.30, "root_depth_start": 0.5, "max_managed_root_depth": 4.0, "management_allowed_depletion": 55},
    {"code": "cant", "label":"Cantaloupe", "emergence_doy": 136, "cover_over_10pct_doy": 153, "cover_over_70pct_doy": 195, "maturation_doy": 229, "end_of_season_doy": 243, "init_crop_coeff": 0.42, "full_cover_coeff": 0.71, "final_crop_coeff": 0.50, "root_depth_start": 0.5, "max_managed_root_depth": 3.0, "management_allowed_depletion": 50},
    {"code": "carr", "label":"Carrots", "emergence_doy": 91, "cover_over_10pct_doy": 119, "cover_over_70pct_doy": 160, "maturation_doy": 220, "end_of_season_doy": 243, "init_crop_coeff": 0.70, "full_cover_coeff": 0.85, "final_crop_coeff": 0.75, "root_depth_start": 0.2, "max_managed_root_depth": 2.0, "management_allowed_depletion": 35},
    {"code": "caul", "label":"Cauliflower", "emergence_doy": 91, "cover_over_10pct_doy": 119, "cover_over_70pct_doy": 160, "maturation_doy": 218, "end_of_season_doy": 243, "init_crop_coeff": 0.58, "full_cover_coeff": 0.87, "final_crop_coeff": 0.79, "root_depth_start": 0.2, "max_managed_root_depth": 2.0, "management_allowed_depletion": 35},
    {"code": "celr", "label":"Celery", "emergence_doy": 127, "cover_over_10pct_doy": 140, "cover_over_70pct_doy": 186, "maturation_doy": 220, "end_of_season_doy": 253, "init_crop_coeff": 0.65, "full_cover_coeff": 0.80, "final_crop_coeff": 0.80, "root_depth_start": 0.2, "max_managed_root_depth": 1.5, "management_allowed_depletion": 40},
    {"code": "cher", "label":"Cherries", "emergence_doy": 110, "cover_over_10pct_doy": 112, "cover_over_70pct_doy": 141, "maturation_doy": 220, "end_of_season_doy": 278, "init_crop_coeff": 0.39, "full_cover_coeff": 1.12, "final_crop_coeff": 0.50, "root_depth_start": 3.5, "max_managed_root_depth": 3.5, "management_allowed_depletion": 50},
    {"code": "clov", "label":"Clover", "emergence_doy": 91, "cover_over_10pct_doy": 95, "cover_over_70pct_doy": 117, "maturation_doy": 244, "end_of_season_doy": 278, "init_crop_coeff": 0.33, "full_cover_coeff": 0.92, "final_crop_coeff": 0.75, "root_depth_start": 2.0, "max_managed_root_depth": 2.5, "management_allowed_depletion": 45},
    {"code": "crng", "label":"Corn (grain)", "emergence_doy": 129, "cover_over_10pct_doy": 151, "cover_over_70pct_doy": 201, "maturation_doy": 236, "end_of_season_doy": 259, "init_crop_coeff": 0.25, "full_cover_coeff": 1.00, "final_crop_coeff": 0.75, "root_depth_start": 0.4, "max_managed_root_depth": 3.5, "management_allowed_depletion": 50},
    {"code": "crns", "label":"Corn (sweet)", "emergence_doy": 130, "cover_over_10pct_doy": 152, "cover_over_70pct_doy": 203, "maturation_doy": 230, "end_of_season_doy": 240, "init_crop_coeff": 0.25, "full_cover_coeff": 1.00, "final_crop_coeff": 0.86, "root_depth_start": 0.4, "max_managed_root_depth": 2.5, "management_allowed_depletion": 40},
    {"code": "cran", "label":"Cranberries", "emergence_doy": 121, "cover_over_10pct_doy": 122, "cover_over_70pct_doy": 144, "maturation_doy": 277, "end_of_season_doy": 278, "init_crop_coeff": 0.33, "full_cover_coeff": 0.75, "final_crop_coeff": 0.42, "root_depth_start": 0.5, "max_managed_root_depth": 0.5, "management_allowed_depletion": 40},
    {"code": "cucu", "label":"Cucumbers", "emergence_doy": 136, "cover_over_10pct_doy": 140, "cover_over_70pct_doy": 174, "maturation_doy": 240, "end_of_season_doy": 278, "init_crop_coeff": 0.50, "full_cover_coeff": 0.70, "final_crop_coeff": 0.70, "root_depth_start": 0.5, "max_managed_root_depth": 2.5, "management_allowed_depletion": 40},
    {"code": "garl", "label":"Garlic", "emergence_doy": 91, "cover_over_10pct_doy": 119, "cover_over_70pct_doy": 160, "maturation_doy": 218, "end_of_season_doy": 243, "init_crop_coeff": 0.58, "full_cover_coeff": 0.83, "final_crop_coeff": 0.57, "root_depth_start": 0.5, "max_managed_root_depth": 1.5, "management_allowed_depletion": 30},
    {"code": "grns", "label":"Grain (Spring)", "emergence_doy": 92, "cover_over_10pct_doy": 100, "cover_over_70pct_doy": 160, "maturation_doy": 195, "end_of_season_doy": 213, "init_crop_coeff": 0.25, "full_cover_coeff": 1.05, "final_crop_coeff": 0.70, "root_depth_start": 0.3, "max_managed_root_depth": 3.5, "management_allowed_depletion": 50},
    {"code": "grnw", "label":"Grain (Winter)", "emergence_doy": 66, "cover_over_10pct_doy": 85, "cover_over_70pct_doy": 128, "maturation_doy": 184, "end_of_season_doy": 196, "init_crop_coeff": 0.25, "full_cover_coeff": 1.05, "final_crop_coeff": 0.90, "root_depth_start": 1.0, "max_managed_root_depth": 3.5, "management_allowed_depletion": 50},
    {"code": "grpj", "label":"Grapes (juice)", "emergence_doy": 110, "cover_over_10pct_doy": 114, "cover_over_70pct_doy": 180, "maturation_doy": 277, "end_of_season_doy": 278, "init_crop_coeff": 0.25, "full_cover_coeff": 0.90, "final_crop_coeff": 0.75, "root_depth_start": 3.0, "max_managed_root_depth": 3.0, "management_allowed_depletion": 40},
    {"code": "grpw", "label":"Grapes (wine)", "emergence_doy": 110, "cover_over_10pct_doy": 135, "cover_over_70pct_doy": 210, "maturation_doy": 277, "end_of_season_doy": 278, "init_crop_coeff": 0.15, "full_cover_coeff": 0.70, "final_crop_coeff": 0.70, "root_depth_start": 3.0, "max_managed_root_depth": 5.0, "management_allowed_depletion": 65},
    {"code": "grsh", "label":"Grass (Hay)", "emergence_doy": 80, "cover_over_10pct_doy": 90, "cover_over_70pct_doy": 120, "maturation_doy": 209, "end_of_season_doy": 278, "init_crop_coeff": 0.50, "full_cover_coeff": 0.90, "final_crop_coeff": 0.72, "root_depth_start": 1.0, "max_managed_root_depth": 3.0, "management_allowed_depletion": 55},
    {"code": "grsp", "label":"Grass (Pasture)", "emergence_doy": 80, "cover_over_10pct_doy": 87, "cover_over_70pct_doy": 118, "maturation_doy": 244, "end_of_season_doy": 278, "init_crop_coeff": 0.25, "full_cover_coeff": 0.70, "final_crop_coeff": 0.50, "root_depth_start": 2.0, "max_managed_root_depth": 3.0, "management_allowed_depletion": 55},
    {"code": "grst", "label":"Grass (Tall Pasture)", "emergence_doy": 80, "cover_over_10pct_doy": 87, "cover_over_70pct_doy": 118, "maturation_doy": 244, "end_of_season_doy": 278, "init_crop_coeff": 0.25, "full_cover_coeff": 0.80, "final_crop_coeff": 0.50, "root_depth_start": 2.0, "max_managed_root_depth": 3.0, "management_allowed_depletion": 55},
    {"code": "grtu", "label":"Grass (Turf)", "emergence_doy": 72, "cover_over_10pct_doy": 80, "cover_over_70pct_doy": 108, "maturation_doy": 244, "end_of_season_doy": 278, "init_crop_coeff": 0.80, "full_cover_coeff": 0.80, "final_crop_coeff": 0.80, "root_depth_start": 1.0, "max_managed_root_depth": 1.5, "management_allowed_depletion": 50},
    {"code": "hops", "label":"Hops", "emergence_doy": 110, "cover_over_10pct_doy": 158, "cover_over_70pct_doy": 230, "maturation_doy": 250, "end_of_season_doy": 274, "init_crop_coeff": 0.25, "full_cover_coeff": 1.05, "final_crop_coeff": 0.20, "root_depth_start": 3.0, "max_managed_root_depth": 4.0, "management_allowed_depletion": 50},
    {"code": "lent", "label":"Lentils", "emergence_doy": 105, "cover_over_10pct_doy": 115, "cover_over_70pct_doy": 155, "maturation_doy": 182, "end_of_season_doy": 215, "init_crop_coeff": 0.25, "full_cover_coeff": 1.02, "final_crop_coeff": 0.30, "root_depth_start": 0.5, "max_managed_root_depth": 2.5, "management_allowed_depletion": 50},
    {"code": "lett", "label":"Lettuce", "emergence_doy": 95, "cover_over_10pct_doy": 96, "cover_over_70pct_doy": 110, "maturation_doy": 123, "end_of_season_doy": 125, "init_crop_coeff": 0.58, "full_cover_coeff": 0.83, "final_crop_coeff": 0.79, "root_depth_start": 0.2, "max_managed_root_depth": 1.5, "management_allowed_depletion": 25},
    {"code": "meln", "label":"Melons", "emergence_doy": 136, "cover_over_10pct_doy": 140, "cover_over_70pct_doy": 174, "maturation_doy": 240, "end_of_season_doy": 278, "init_crop_coeff": 0.25, "full_cover_coeff": 0.80, "final_crop_coeff": 0.60, "root_depth_start": 0.5, "max_managed_root_depth": 2.5, "management_allowed_depletion": 40},
    {"code": "must", "label":"Mustard", "emergence_doy": 76, "cover_over_10pct_doy": 83, "cover_over_70pct_doy": 122, "maturation_doy": 164, "end_of_season_doy": 183, "init_crop_coeff": 0.25, "full_cover_coeff": 0.85, "final_crop_coeff": 0.30, "root_depth_start": 0.5, "max_managed_root_depth": 2.0, "management_allowed_depletion": 55},
    {"code": "ondr", "label":"Onions (dry)", "emergence_doy": 90, "cover_over_10pct_doy": 122, "cover_over_70pct_doy": 162, "maturation_doy": 212, "end_of_season_doy": 239, "init_crop_coeff": 0.50, "full_cover_coeff": 1.07, "final_crop_coeff": 0.50, "root_depth_start": 0.2, "max_managed_root_depth": 1.5, "management_allowed_depletion": 35},
    {"code": "ongr", "label":"Onions (green)", "emergence_doy": 74, "cover_over_10pct_doy": 99, "cover_over_70pct_doy": 129, "maturation_doy": 139, "end_of_season_doy": 144, "init_crop_coeff": 0.50, "full_cover_coeff": 1.00, "final_crop_coeff": 1.00, "root_depth_start": 0.5, "max_managed_root_depth": 1.5, "management_allowed_depletion": 35},
    {"code": "peac", "label":"Peaches", "emergence_doy": 110, "cover_over_10pct_doy": 112, "cover_over_70pct_doy": 145, "maturation_doy": 220, "end_of_season_doy": 278, "init_crop_coeff": 0.39, "full_cover_coeff": 1.12, "final_crop_coeff": 0.50, "root_depth_start": 3.5, "max_managed_root_depth": 3.5, "management_allowed_depletion": 50},
    {"code": "pear", "label":"Pears", "emergence_doy": 110, "cover_over_10pct_doy": 112, "cover_over_70pct_doy": 149, "maturation_doy": 226, "end_of_season_doy": 278, "init_crop_coeff": 0.39, "full_cover_coeff": 1.15, "final_crop_coeff": 0.50, "root_depth_start": 3.5, "max_managed_root_depth": 3.5, "management_allowed_depletion": 50},
    {"code": "peas", "label":"Peas", "emergence_doy": 90, "cover_over_10pct_doy": 97, "cover_over_70pct_doy": 163, "maturation_doy": 174, "end_of_season_doy": 198, "init_crop_coeff": 0.30, "full_cover_coeff": 1.00, "final_crop_coeff": 0.50, "root_depth_start": 0.5, "max_managed_root_depth": 2.5, "management_allowed_depletion": 40},
    {"code": "ppmt", "label":"Peppermint", "emergence_doy": 86, "cover_over_10pct_doy": 93, "cover_over_70pct_doy": 156, "maturation_doy": 270, "end_of_season_doy": 278, "init_crop_coeff": 0.25, "full_cover_coeff": 0.98, "final_crop_coeff": 0.85, "root_depth_start": 1.5, "max_managed_root_depth": 2.0, "management_allowed_depletion": 40},
    {"code": "pepr", "label":"Peppers", "emergence_doy": 136, "cover_over_10pct_doy": 153, "cover_over_70pct_doy": 195, "maturation_doy": 232, "end_of_season_doy": 243, "init_crop_coeff": 0.50, "full_cover_coeff": 0.85, "final_crop_coeff": 0.71, "root_depth_start": 0.5, "max_managed_root_depth": 2.0, "management_allowed_depletion": 35},
    {"code": "plum", "label":"Plums", "emergence_doy": 110, "cover_over_10pct_doy": 112, "cover_over_70pct_doy": 149, "maturation_doy": 239, "end_of_season_doy": 278, "init_crop_coeff": 0.20, "full_cover_coeff": 1.05, "final_crop_coeff": 0.50, "root_depth_start": 3.5, "max_managed_root_depth": 3.5, "management_allowed_depletion": 50},
    {"code": "pota", "label":"Potatoes", "emergence_doy": 127, "cover_over_10pct_doy": 140, "cover_over_70pct_doy": 186, "maturation_doy": 220, "end_of_season_doy": 253, "init_crop_coeff": 0.40, "full_cover_coeff": 0.85, "final_crop_coeff": 0.60, "root_depth_start": 1.0, "max_managed_root_depth": 2.0, "management_allowed_depletion": 35},
    {"code": "pmpk", "label":"Pumpkin", "emergence_doy": 136, "cover_over_10pct_doy": 161, "cover_over_70pct_doy": 212, "maturation_doy": 250, "end_of_season_doy": 278, "init_crop_coeff": 0.42, "full_cover_coeff": 0.83, "final_crop_coeff": 0.67, "root_depth_start": 0.5, "max_managed_root_depth": 3.0, "management_allowed_depletion": 45},
    {"code": "rdsh", "label":"Radishes", "emergence_doy": 95, "cover_over_10pct_doy": 96, "cover_over_70pct_doy": 110, "maturation_doy": 123, "end_of_season_doy": 125, "init_crop_coeff": 0.53, "full_cover_coeff": 0.72, "final_crop_coeff": 0.67, "root_depth_start": 0.5, "max_managed_root_depth": 1.0, "management_allowed_depletion": 40},
    {"code": "rasp", "label":"Raspberries", "emergence_doy": 90, "cover_over_10pct_doy": 95, "cover_over_70pct_doy": 144, "maturation_doy": 227, "end_of_season_doy": 278, "init_crop_coeff": 0.20, "full_cover_coeff": 1.08, "final_crop_coeff": 0.70, "root_depth_start": 3.5, "max_managed_root_depth": 4.0, "management_allowed_depletion": 50},
    {"code": "saff", "label":"Safflower", "emergence_doy": 90, "cover_over_10pct_doy": 98, "cover_over_70pct_doy": 143, "maturation_doy": 193, "end_of_season_doy": 220, "init_crop_coeff": 0.20, "full_cover_coeff": 1.08, "final_crop_coeff": 0.25, "root_depth_start": 0.5, "max_managed_root_depth": 5.0, "management_allowed_depletion": 55},
    {"code": "sorg", "label":"Sorghum", "emergence_doy": 130, "cover_over_10pct_doy": 150, "cover_over_70pct_doy": 185, "maturation_doy": 230, "end_of_season_doy": 260, "init_crop_coeff": 0.25, "full_cover_coeff": 0.90, "final_crop_coeff": 0.85, "root_depth_start": 0.5, "max_managed_root_depth": 2.0, "management_allowed_depletion": 55},
    {"code": "soyb", "label":"Soybeans", "emergence_doy": 121, "cover_over_10pct_doy": 140, "cover_over_70pct_doy": 175, "maturation_doy": 235, "end_of_season_doy": 260, "init_crop_coeff": 0.36, "full_cover_coeff": 0.96, "final_crop_coeff": 0.30, "root_depth_start": 0.5, "max_managed_root_depth": 3.0, "management_allowed_depletion": 55},
    {"code": "spmt", "label":"Spearmint", "emergence_doy": 110, "cover_over_10pct_doy": 124, "cover_over_70pct_doy": 165, "maturation_doy": 212, "end_of_season_doy": 243, "init_crop_coeff": 0.25, "full_cover_coeff": 1.03, "final_crop_coeff": 0.80, "root_depth_start": 1.5, "max_managed_root_depth": 2.0, "management_allowed_depletion": 40},
    {"code": "spin", "label":"Spinach", "emergence_doy": 88, "cover_over_10pct_doy": 120, "cover_over_70pct_doy": 168, "maturation_doy": 206, "end_of_season_doy": 215, "init_crop_coeff": 0.55, "full_cover_coeff": 0.80, "final_crop_coeff": 0.75, "root_depth_start": 0.5, "max_managed_root_depth": 1.5, "management_allowed_depletion": 25},
    {"code": "sqsh", "label":"Squash", "emergence_doy": 136, "cover_over_10pct_doy": 161, "cover_over_70pct_doy": 212, "maturation_doy": 250, "end_of_season_doy": 278, "init_crop_coeff": 0.40, "full_cover_coeff": 0.80, "final_crop_coeff": 0.60, "root_depth_start": 0.5, "max_managed_root_depth": 3.5, "management_allowed_depletion": 50},
    {"code": "stbr", "label":"Strawberries", "emergence_doy": 80, "cover_over_10pct_doy": 93, "cover_over_70pct_doy": 164, "maturation_doy": 207, "end_of_season_doy": 278, "init_crop_coeff": 0.33, "full_cover_coeff": 0.70, "final_crop_coeff": 0.55, "root_depth_start": 1.0, "max_managed_root_depth": 1.5, "management_allowed_depletion": 30},
    {"code": "sugb", "label":"Sugar beets", "emergence_doy": 117, "cover_over_10pct_doy": 135, "cover_over_70pct_doy": 195, "maturation_doy": 239, "end_of_season_doy": 276, "init_crop_coeff": 0.25, "full_cover_coeff": 1.05, "final_crop_coeff": 0.70, "root_depth_start": 0.5, "max_managed_root_depth": 4.5, "management_allowed_depletion": 50},
    {"code": "sunf", "label":"Sunflowers", "emergence_doy": 105, "cover_over_10pct_doy": 130, "cover_over_70pct_doy": 165, "maturation_doy": 210, "end_of_season_doy": 234, "init_crop_coeff": 0.25, "full_cover_coeff": 0.92, "final_crop_coeff": 0.29, "root_depth_start": 0.5, "max_managed_root_depth": 4.5, "management_allowed_depletion": 65},
    {"code": "toma", "label":"Tomatoes", "emergence_doy": 136, "cover_over_10pct_doy": 153, "cover_over_70pct_doy": 195, "maturation_doy": 229, "end_of_season_doy": 243, "init_crop_coeff": 0.50, "full_cover_coeff": 0.95, "final_crop_coeff": 0.70, "root_depth_start": 0.5, "max_managed_root_depth": 3.0, "management_allowed_depletion": 40},
    {"code": "tubr", "label":"Tubers", "emergence_doy": 80, "cover_over_10pct_doy": 93, "cover_over_70pct_doy": 164, "maturation_doy": 207, "end_of_season_doy": 278, "init_crop_coeff": 0.42, "full_cover_coeff": 0.92, "final_crop_coeff": 0.79, "root_depth_start": 0.5, "max_managed_root_depth": 3.5, "management_allowed_depletion": 40},
    {"code": "watr", "label":"Watermelon", "emergence_doy": 105, "cover_over_10pct_doy": 130, "cover_over_70pct_doy": 165, "maturation_doy": 210, "end_of_season_doy": 234, "init_crop_coeff": 0.33, "full_cover_coeff": 0.85, "final_crop_coeff": 0.85, "root_depth_start": 0.5, "max_managed_root_depth": 3.5, "management_allowed_depletion": 50}
    ]

includeList = [
            "broccoli",
            "cabbage",
            "carrots",
            "cauliflower",
            "celery",
            "crucifers",
            "lettuce",
            "onions dry",
            "onions green",
            "onions seed",
            "spinach",
            "radish",
            "eggplant",
            "sweet peppers bell",
            "tomato",
            "cantaloupe",
            "cucumber",
            "pumpkin winter squash",
            "squash zucchini",
            "sweet melons",
            "water melons",
            "beets table",
            "potato",
            "sweet potato",
            "sugarbeet",
            "beans green",
            "beans dry",
            "green gram cowpeas",
            "lentil",
            "peas",
            "soybeans",
            "artichoke",
            "asparagus",
            "flax",
            "safflower",
            "sesame",
            "sunflower",
            "barley oats wheat",
            "winter wheat",
            "grains small",
            "maize grain",
            "maize sweet",
            "millet",
            "sorghum",
            "rice",
            "alfalfa total season",
            "alfalfa first cutting cycle",
            "alfalfa other cutting cycles",
            "grass pasture",
            "grapes",
            "hops",
            "deciduous orchard",
            "pistachios",

            "small vegetables",
            "brussel sprouts",
            "garlic",
            "cucumber",
            "cucumber fresh market",
            "cucumber machine harvest",
            "watermelon",
            "parsnip",
            "turnip rutabaga",
            "sugar beet",
            "beans dry pulses",
            "chickpea",
            "peas fresh",
            "peas dry seed",
            "perennial vegetables winter dormancy bare mulched soil",
            "artichokes",
            "mint",
            "strawberries",
            "fiber crops",
            "canola",
            "cereals",
            "barley",
            "oats",
            "spring wheat",
            "winter wheat frozen soils",
            "winter wheat non-frozen soils",
            "alfalfa hay averaged cutting effects",
            "alfalfa hay individual cutting periods",
            "alfalfa for seed", 
            "bermuda hay averaged cutting effects",
            "bermuda hay spring crop for seed",
            "clover hay berseem averaged cutting effects",
            "clover hay individual cutting periods",
            "rye grass hay averaged cutting effects",
            "sudangrass hay annual averaged cutting effects",
            "sudangrass individual cutting periods",
            "grazing pasture rotated",
            "grazing pasture extensive",
            "turfgrass cool season",
            "turfgrass warm season",
            "berries bushes",
            "grapes wine",
            "almonds no ground cover",
            "apples cherries pears no ground cover killing frost",
            "apples cherries pears no ground cover no frosts",
            "apples cherries pears active ground cover killing frost",
            "apples cherries pears active ground cover no frosts",
            "apricots peaches stone fruit no ground cover killing frost",
            "apricots peaches stone fruit no ground cover no frosts",
            "apricots peaches stone fruit active ground cover killing frost",
            "apricots peaches stone fruit active ground cover no frosts",
            "conifer trees",
            "pistachios",
            "walnut orchard",
            ]

excludeList = [
            "cassava year 1",
            "cassava year 2",
            "banana first year",
            "banana second year",
            "soybeans",
            "cotton",
            "castor beans",
            "safflower",
            "sorghum",
            "rice",
            "rice",
            "sugarcane virgin",
            "sugarcane ratoon",
            "pineapple",
            "olives",
            "faba bean broad",
            "faba bean broad dry",
            "faba bean broad green",
            "green gram cowpeas",
            "groundnut",
            "lentil",
            "sesame",
            "millet",
            "citrus",
            "wetlands cattails bulrush",
            "wetlands cattails bulrush",
            "wetlands short vegetation",
            "faba bean broad fresh",
            "faba bean broad dry seed",
            "garbanzo",
            "green gram cowpeas harvested fresh",
            "green gram cowpeas harvested dry",
            "groundnut peanut",
            "sisal",
            "oil crops",
            "castorbean ricinus",
            "kiwi",
            "olives 40% to 60% ground coverage by canopy",
            "avocado no ground cover",
            "citrus no ground cover 70% canopy",
            "citrus no ground cover 50% canopy",
            "citrus no ground cover 20% canopy",
            "citrus with active ground cover or weeds 70% canopy",
            "citrus with active ground cover or weeds 50% canopy",
            "citrus with active ground cover or weeds 20% canopy",
            "palm trees",
            "pineapple multiyear crop bare soil",
            "pineapple multiyear crop with grass cover",
            "rubber trees",
            "tea nonshaded",
            "tea non-shaded",
            "tea shaded",
            "sugarcane",
            "cacao",
            "coffee bare ground cover",
            "coffee with weeds",
            "coffee",
            "date palms",
            "avocado",
            "citrus 70% canopy",
            "citrus 50% canopy",
            "citrus 20% canopy",
    "barley oats wheat",
    "cereals",
    "faba bean dry seed",
    "fiber crops",
    "groundnut peanut",
    "green gram cowpeas dry",
    "green gram cowpeas fresh",
    "legumes leguminosae",
    "perennial vegetables winter dormancy bare mulched soil",
    "roots tubers",
    "spring crop for seed",
    "vegetables cucumber family cucurbitaceae",
    "vegetables solanum family solanaceae",
    "winter wheat frozen soils",
    "winter wheat non-frozen soils",
]

"""Crop       - Crop description
Lini       - Length Stage Initial (days)       = cover_over_10pct_doy - emergence_doy
Ldev       - Length Stage Development (days)   = cover_over_70pct_doy - cover_over_10pct_doy
Lmid       - Length Stage Mid (days)           = maturation_doy - cover_over_70pct_doy
Llate      - Length Stage End (days)           = end_of_season_doy - maturation_doy
Total      - Length growing season (days)      = end_of_season_doy - emergence_doy
Plant Date - Month of planting                 = emergence_doy as YYYY-mm-dd format
Region     - Growing location                  = agrimet
"""
table11data = """
            broccoli                     ,  35,  45,  40,   15,  135, sep             , california desert usa
            cabbage                      ,  40,  60,  50,   15,  165, sep             , california desert usa
            carrots                      ,  20,  30,  30,   20,  100, oct jan         , arid climate
            carrots                      ,  30,  40,  60,   20,  150, feb mar         , mediterranean
            carrots                      ,  30,  50,  90,   30,  200, oct             , california desert usa
            cauliflower                  ,  35,  50,  40,   15,  140, sep             , california desert usa
            celery                       ,  25,  40,  95,   20,  180, oct             , semiarid
            celery                       ,  25,  40,  45,   15,  125, apr             , mediterranean
            celery                       ,  30,  55, 105,   20,  210, jan             , semiarid
            crucifers                    ,  20,  30,  20,   10,   80, apr             , mediterranean
            crucifers                    ,  25,  35,  25,   10,   95, feb             , mediterranean
            crucifers                    ,  30,  35,  90,   40,  195, oct nov         , mediterranean
            lettuce                      ,  20,  30,  15,   10,   75, apr             , mediterranean
            lettuce                      ,  30,  40,  25,   10,  105, nov jan         , mediterranean
            lettuce                      ,  25,  35,  30,   10,  100, oct nov         , arid region
            lettuce                      ,  35,  50,  45,   10,  140, feb             , mediterranean
            onion dry                    ,  15,  25,  70,   40,  150, apr             , mediterranean
            onion dry                    ,  20,  35, 110,   45,  210, oct jan         , arid region california
            onion green                  ,  25,  30,  10,    5,   70, apr may         , mediterranean
            onion green                  ,  20,  45,  20,   10,   95, oct             , arid region
            onion green                  ,  30,  55,  55,   40,  180, mar             , california usa
            onion seed                   ,  20,  45, 165,   45,  275, sep             , california desert usa
            spinach                      ,  20,  20,  20,    5,   65, apr sep oct     , mediterranean
            spinach                      ,  20,  30,  40,   10,  100, nov             , arid region
            radish                       ,   5,  10,  15,    5,   35, mar apr         , mediterranean europe
            radish                       ,  10,  10,  15,    5,   40, winter          , arid region
            eggplant                     ,  30,  40,  40,   20,  130, oct             , arid region
            eggplant                     ,  30,  45,  40,   25,  140, may jun         , mediterranean
            sweet peppers bell           ,  30,  35,  40,   20,  125, apr jun         , europe mediterranean
            sweet peppers bell           ,  30,  40, 110,   30,  210, oct             , arid region
            tomato                       ,  30,  40,  40,   25,  135, jan             , arid region
            tomato                       ,  35,  40,  50,   30,  155, apr may         , california usa
            tomato                       ,  25,  40,  60,   30,  155, jan             , california desert usa
            tomato                       ,  35,  45,  70,   30,  180, oct nov         , arid region
            tomato                       ,  30,  40,  45,   30,  145, apr may         , mediterranean
            cantaloupe                   ,  30,  45,  35,   10,  120, jan             , california usa
            cantaloupe                   ,  10,  60,  25,   25,  120, aug             , california usa
            cucumber                     ,  20,  30,  40,   15,  105, june aug        , arid region
            cucumber                     ,  25,  35,  50,   20,  130, nov feb         , arid region
            pumpkin winter squash        ,  20,  30,  30,   20,  100, mar aug         , mediterranean
            pumpkin winter squash        ,  25,  35,  35,   25,  120, jun             , europe
            squash zucchini              ,  25,  35,  25,   15,  100, apr dec         , mediterranean arid region
            squash zucchini              ,  20,  30,  25,   15,   90, may jun         , mediterranean europe
            sweet melons                 ,  25,  35,  40,   20,  120, may             , mediterranean
            sweet melons                 ,  30,  30,  50,   30,  140, mar             , california usa
            sweet melons                 ,  15,  40,  65,   15,  135, aug             , california desert usa
            sweet melons                 ,  30,  45,  65,   20,  160, dec jan         , arid region
            water melons                 ,  20,  30,  30,   30,  110, apr             , italy
            water melons                 ,  10,  20,  20,   30,   80, may aug         , near east desert
            beets table                  ,  15,  25,  20,   10,   70, apr may         , mediterranean
            beets table                  ,  25,  30,  25,   10,   90, feb mar         , mediterranean arid
            cassava year 1               ,  20,  40,  90,   60,  210, rainy season    , tropical regions
            cassava year 2               , 150,  40, 110,   60,  360, rainy season    , tropical regions
            potato                       ,  25,  30,  40,   30,  125, jan nov         , semiarid climate
            potato                       ,  25,  30,  45,   30,  130, may             , continental climate
            potato                       ,  30,  35,  50,   30,  145, apr             , europe
            potato                       ,  45,  30,  70,   20,  165, apr may         , idaho usa
            potato                       ,  30,  35,  50,   25,  140, dec             , california desert usa
            sweet potato                 ,  20,  30,  60,   40,  150, apr             , mediterranean
            sweet potato                 ,  15,  30,  50,   30,  125, rainy season    , tropical regions
            sugarbeet                    ,  30,  45,  90,   15,  180, mar             , california usa
            sugarbeet                    ,  25,  30,  90,   10,  155, jun             , california usa
            sugarbeet                    ,  25,  65, 100,   65,  255, sep             , california desert usa
            sugarbeet                    ,  50,  40,  50,   40,  180, apr             , idaho usa
            sugarbeet                    ,  25,  35,  50,   50,  160, may             , mediterranean
            sugarbeet                    ,  45,  75,  80,   30,  230, nov             , mediterranean
            sugarbeet                    ,  35,  60,  70,   40,  205, nov             , arid regions
            beans green                  ,  20,  30,  30,   10,   90, feb mar         , california mediterranean
            beans green                  ,  15,  25,  25,   10,   75, aug sep         , california egypt lebanon
            beans dry                    ,  20,  30,  40,   20,  110, may jun         , continental climates
            beans dry                    ,  15,  25,  35,   20,   95, jun             , pakistan california
            beans dry                    ,  25,  25,  30,   20,  100, jun             , idaho usa
            faba bean broad              ,  15,  25,  35,   15,   90, may             , europe
            faba bean broad              ,  20,  30,  35,   15,  100, mar apr         , mediterranean
            faba bean broad dry          ,  90,  45,  40,   60,  235, nov             , europe
            faba bean broad green        ,  90,  45,  40,    0,  175, nov             , europe
            green gram cowpeas           ,  20,  30,  30,   20,  110, mar             , mediterranean
            groundnut                    ,  25,  35,  45,   25,  130, dry season      , west africa
            groundnut                    ,  35,  35,  35,   35,  140, may             , high latitudes
            groundnut                    ,  35,  45,  35,   25,  140, may jun         , mediterranean
            lentil                       ,  20,  30,  60,   40,  150, apr             , europe
            lentil                       ,  25,  35,  70,   40,  170, oct nov         , arid region
            peas                         ,  15,  25,  35,   15,   90, may             , europe
            peas                         ,  20,  30,  35,   15,  100, mar apr         , mediterranean
            peas                         ,  35,  25,  30,   20,  110, apr             , idaho usa
            soybeans                     ,  15,  15,  40,   15,   85, dec             , tropics
            soybeans                     ,  20,  35,  60,   25,  140, may             , central usa
            soybeans                     ,  20,  25,  75,   30,  150, jun             , japan
            artichoke                    ,  40,  40, 250,   30,  360, apr first year  , california
            artichoke                    ,  20,  25, 250,   30,  325, may second year , california
            asparagus                    ,  50,  30, 100,   50,  230, feb             , warm winter
            asparagus                    ,  90,  30, 200,   45,  365, feb             , mediterranean
            cotton                       ,  30,  50,  60,   55,  195, mar may         , egypt pakistan california
            cotton                       ,  45,  90,  45,   45,  225, mar             , california desert usa
            cotton                       ,  30,  50,  60,   55,  195, sep             , yemen
            cotton                       ,  30,  50,  55,   45,  180, apr             , texas
            flax                         ,  25,  35,  50,   40,  150, apr             , europe
            flax                         ,  30,  40, 100,   50,  220, oct             , arizona
            castor beans                 ,  25,  40,  65,   50,  180, mar             , semiarid climates
            castor beans                 ,  20,  40,  50,   25,  135, nov             , indonesia
            safflower                    ,  20,  35,  45,   25,  125, apr             , california usa
            safflower                    ,  25,  35,  55,   30,  145, mar             , high latitudes
            safflower                    ,  35,  55,  60,   40,  190, oct nov         , arid region
            sesame                       ,  20,  30,  40,   20,  100, jun             , china
            sunflower                    ,  25,  35,  45,   25,  130, apr may         , mediterranean california
            barley oats wheat            ,  15,  25,  50,   30,  120, nov             , central india
            barley oats wheat            ,  20,  25,  60,   30,  135, mar apr         , 35-45 degrees latitude
            barley oats wheat            ,  15,  30,  65,   40,  150, jul             , east africa
            barley oats wheat            ,  40,  30,  40,   20,  130, apr             , east africa
            barley oats wheat            ,  40,  60,  60,   40,  200, nov             , east africa
            barley oats wheat            ,  20,  50,  60,   30,  160, dec             , california desert usa
            winter wheat                 ,  20,  60,  70,   30,  180, dec             , california usa
            winter wheat                 ,  30, 140,  40,   30,  240, nov             , mediterranean
            winter wheat                 , 160,  75,  75,   25,  335, oct             , idaho usa
            grains small                 ,  20,  30,  60,   40,  150, apr             , mediterranean
            grains small                 ,  25,  35,  65,   40,  165, oct nov         , pakistan arid region
            maize grain                  ,  30,  50,  60,   40,  180, apr             , east africa
            maize grain                  ,  25,  40,  45,   30,  140, dec jan         , arid climate
            maize grain                  ,  20,  35,  40,   30,  125, jun             , nigeria humid
            maize grain                  ,  20,  35,  40,   30,  125, oct             , india dry cool
            maize grain                  ,  30,  40,  50,   30,  150, apr             , spain spring summer california
            maize grain                  ,  30,  40,  50,   50,  170, apr             , idaho usa
            maize sweet                  ,  20,  20,  30,   10,   80, mar             , philippines
            maize sweet                  ,  20,  25,  25,   10,   80, may jun         , mediterranean
            maize sweet                  ,  20,  30,  30,   10,   90, oct dec         , arid climate
            maize sweet                  ,  30,  30,  30,   10,  110, apr             , idaho usa
            maize sweet                  ,  20,  40,  70,   10,  140, jan             , california desert usa
            millet                       ,  15,  25,  40,   25,  105, jun             , pakistan
            millet                       ,  20,  30,  55,   35,  140, apr             , central usa
            sorghum                      ,  20,  35,  40,   30,  130, may june        , usa pakistan mediterranean
            sorghum                      ,  20,  35,  45,   30,  140, mar apr         , arid region
            rice                         ,  30,  30,  60,   30,  150, dec may         , tropics mediterranean
            rice                         ,  30,  30,  80,   40,  180, may             , tropics
            alfalfa total season         ,  10,  30,    ,     ,     ,                 , last -4oC in spring until first -4oC in fall
            alfalfa first cutting cycle  ,  10,  20,  20,   10,   60, jan             , california usa
            alfalfa first cutting cycle  ,  10,  30,  25,   10,   75, apr last -4oC   , idaho usa
            alfalfa other cutting cycles ,   5,  10,  10,    5,   30, mar             , california usa
            alfalfa other cutting cycles ,   5,  20,  10,   10,   45, jun             , idaho usa
            bermuda for seed             ,  10,  25,  35,   35,  105, mar             , california desert usa
            bermuda hay several cuttings ,  10,  15,  75,   35,  135,                 , california desert usa
            grass pasture                ,  10,  20,    ,     ,     ,                 , 7 days before last -4oC in spring until 7 days after first -4oC in fall
            sudan first cutting cycle    ,  25,  25,  15,   10,   75, apr             , california desert usa
            sudan other cutting cycles   ,   3,  15,  12,    7,   37, jun             , california desert usa
            sugarcane virgin             ,  35,  60, 190,  120,  405,                 , low latitudes
            sugarcane virgin             ,  50,  70, 220,  140,  480,                 , tropics
            sugarcane virgin             ,  75, 105, 330,  210,  720,                 , hawaii usa
            sugarcane ratoon             ,  25,  70, 135,   50,  280,                 , low latitudes
            sugarcane ratoon             ,  30,  50, 180,   60,  320,                 , tropics
            sugarcane ratoon             ,  35, 105, 210,   70,  420,                 , hawaii usa
            banana first year            , 120,  90, 120,   60,  390, mar             , mediterranean
            banana second year           , 120,  60, 180,    5,  365, feb             , mediterranean
            pineapple                    ,  60, 120, 600,   10,  790,                 , hawaii usa
            grapes                       ,  20,  40, 120,   60,  240, apr             , low latitudes
            grapes                       ,  20,  50,  75,   60,  205, mar             , california usa
            grapes                       ,  20,  50,  90,   20,  180, may             , high latitudes
            grapes                       ,  30,  60,  40,   80,  210, apr             , mid latitudes wine
            hops                         ,  25,  40,  80,   10,  155, apr             , idaho usa
            citrus                       ,  60,  90, 120,   95,  365, jan             , mediterranean
            deciduous orchard            ,  20,  70,  90,   30,  210, mar             , high latitudes
            deciduous orchard            ,  20,  70, 120,   60,  270, mar             , low latitudes
            deciduous orchard            ,  30,  50, 130,   30,  240, mar             , california usa
            olives                       ,  30,  90,  60,   90,  270, mar             , mediterranean
            pistachios                   ,  20,  60,  30,   40,  150, feb             , mediterranean
            walnuts                      ,  20,  10, 130,   30,  190, apr             , utah usa
            wetlands cattails bulrush    ,  10,  30,  80,   20,  140, may             , utah usa killing frost
            wetlands cattails bulrush    , 180,  60,  90,   35,  365, nov             , florida usa
            wetlands short vegetation    , 180,  60,  90,   35,  365, nov             , frost-free climate"""
            
table11 = pd.read_csv(io.StringIO(table11data),
                                   names=['Crop','Lini','Ldev','Lmid','Llate','Total','Plant Date','Region'],
                                   dtype=str)
for col in table11.columns:
    table11[col] = table11[col].str.strip()
    
columns = table11.columns.tolist()
columns = ['CropCategory'] + columns

#FAO-56 Table 12. Single (time-averaged) crop coefficients, Kcm, and mean maximum plant
#heights for non stressed, well-managed crops in subhumid climates (RHmin=45%, u2=2m/s)
#for use with the FAO Penman-Monteith ETo.
#   Crop                                                          ,Kcini,Kcmid,Kcend,hmax
table12data = """
    small vegetables                                              , 0.7 , 1.05, 0.95, 
    broccoli                                                      , 0.7 , 1.05, 0.95, 0.3
    brussel sprouts                                               , 0.7 , 1.05, 0.95, 0.4
    cabbage                                                       , 0.7 , 1.05, 0.95, 0.4
    carrots                                                       , 0.7 , 1.05, 0.95, 0.3
    cauliflower                                                   , 0.7 , 1.05, 0.95, 0.4
    celery                                                        , 0.7 , 1.05, 1.00, 0.6
    garlic                                                        , 0.7 , 1.00, 0.70, 0.3
    lettuce                                                       , 0.7 , 1.00, 0.95, 0.3
    onions dry                                                    , 0.7 , 1.05, 0.75, 0.4
    onions green                                                  , 0.7 , 1.00, 1.00, 0.3
    onions seed                                                   , 0.7 , 1.05, 0.80, 0.5
    spinach                                                       , 0.7 , 1.00, 0.95, 0.3
    radish                                                        , 0.7 , 0.90, 0.85, 0.3
    eggplant                                                      , 0.6 , 1.05, 0.90, 0.8
    sweet peppers bell                                            , 0.6 , 1.05, 0.90, 0.7
    tomato                                                        , 0.6 , 1.15, 0.80, 0.6
    vegetables cucumber family cucurbitaceae                      , 0.5 , 1.00, 0.80, 
    cantaloupe                                                    , 0.5 , 0.85, 0.60, 0.3
    cucumber fresh market                                         , 0.6 , 1.00, 0.75, 0.3
    cucumber machine harvest                                      , 0.5 , 1.00, 0.90, 0.3
    pumpkin winter squash                                         , 0.5 , 1.00, 0.80, 0.4
    squash zucchini                                               , 0.5 , 0.95, 0.75, 0.3
    sweet melons                                                  , 0.5 , 1.05, 0.75, 0.4
    watermelon                                                    , 0.4 , 1.00, 0.75, 0.4
    roots tubers                                                  , 0.5 , 1.10, 0.95, 
    beets table                                                   , 0.5 , 1.05, 0.95, 0.4
    parsnip                                                       , 0.5 , 1.05, 0.95, 0.4
    potato                                                        , 0.5 , 1.15, 0.75, 0.6
    sweet potato                                                  , 0.5 , 1.15, 0.65, 0.4
    turnip rutabaga                                               , 0.5 , 1.10, 0.95, 0.6
    sugar beet                                                    , 0.35, 1.20, 0.70, 0.5
    legumes leguminosae                                           , 0.4 , 1.15, 0.55, 
    beans green                                                   , 0.5 , 1.05, 0.90, 0.4
    beans dry pulses                                              , 0.4 , 1.15, 0.35, 0.4
    chickpea                                                      , 0.4 , 1.00, 0.35, 0.4
    faba bean broad fresh                                         , 0.5 , 1.15, 1.10, 0.8
    faba bean broad dry seed                                      , 0.5 , 1.15, 0.30, 0.8
    garbanzo                                                      , 0.4 , 1.15, 0.35, 0.8
    green gram cowpeas harvested fresh                            , 0.4 , 1.05, 0.60, 0.4
    green gram cowpeas harvested dry                              , 0.4 , 1.05, 0.35, 0.4
    groundnut peanut                                              , 0.4 , 1.15, 0.60, 0.4
    lentil                                                        , 0.4 , 1.10, 0.30, 0.5
    peas fresh                                                    , 0.5 , 1.15, 1.10, 0.5
    peas dry seed                                                 , 0.5 , 1.15, 0.30, 0.5
    soybeans                                                      , 0.5 , 1.15, 0.50, 0.75
    perennial vegetables winter dormancy bare mulched soil        , 0.5 , 1.00, 0.80, 
    artichokes                                                    , 0.5 , 1.00, 0.95, 0.7
    asparagus                                                     , 0.5 , 0.95, 0.30, 0.5
    mint                                                          , 0.60, 1.15, 1.10, 0.7
    strawberries                                                  , 0.40, 0.85, 0.75, 0.2
    fiber crops                                                   , 0.35,     ,     , 
    cotton                                                        , 0.35, 1.17, 0.60, 1.35
    flax                                                          , 0.35, 1.10, 0.25, 1.2
    sisal                                                         , 0.35, 0.55, 0.55, 1.5
    oil crops                                                     , 0.35, 1.15, 0.35, 
    castorbean ricinus                                            , 0.35, 1.15, 0.55, 0.3
    canola                                                       , 0.35, 1.10, 0.35, 0.6
    safflower                                                     , 0.35, 1.10, 0.25, 0.8
    sesame                                                        , 0.35, 1.10, 0.25, 1.0
    sunflower                                                     , 0.35, 1.10, 0.35, 2.0
    cereals                                                       , 0.3 , 1.15, 0.4 , 
    barley                                                        , 0.3 , 1.15, 0.25, 1
    oats                                                          , 0.3 , 1.15, 0.25, 1
    spring wheat                                                  , 0.3 , 1.15, 0.25, 1
    winter wheat frozen soils                                     , 0.4 , 1.15, 0.25, 1
    winter wheat non-frozen soils                                 , 0.7 , 1.15, 0.25, 1
    maize grain                                                   , 0.3 , 1.20, 0.35, 2
    maize sweet                                                   , 0.3 , 1.15, 1.05, 1.5
    millet                                                        , 0.3 , 1.00, 0.30, 1.5
    sorghum                                                       , 0.3 , 1.05, 0.55, 1.5
    rice                                                          , 1.05, 1.20, 0.75, 1
    alfalfa hay averaged cutting effects                          , 0.40, 0.95, 0.90, 0.7
    alfalfa hay individual cutting periods                        , 0.40, 1.20, 1.15, 0.7
    alfalfa for seed                                              , 0.40, 0.50, 0.50, 0.7
    bermuda hay averaged cutting effects                          , 0.55, 1.00, 0.85, 0.35
    bermuda hay spring crop for seed                              , 0.35, 0.90, 0.65, 0.4
    clover hay berseem averaged cutting effects                   , 0.40, 0.90, 0.85, 0.6
    clover hay individual cutting periods                         , 0.40, 1.15, 1.10, 0.6
    rye grass hay averaged cutting effects                        , 0.95, 1.05, 1.00, 0.3
    sudangrass hay annual averaged cutting effects                , 0.50, 0.90, 0.85, 1.2
    sudangrass individual cutting periods                         , 0.50, 1.15, 1.10, 1.2
    grazing pasture rotated                                       , 0.40, 0.90, 0.85, 0.22
    grazing pasture extensive                                     , 0.30, 0.75, 0.75, 0.10
    turfgrass cool season                                         , 0.90, 0.95, 0.95, 0.10
    turfgrass warm season                                         , 0.80, 0.85, 0.85, 0.10
    berries bushes                                                , 0.30, 1.05, 0.50, 1.5
    grapes wine                                                   , 0.30, 0.70, 0.45, 1.75
    hops                                                          , 0.3 , 1.05, 0.85, 5
    almonds no ground cover                                       , 0.40, 0.90, 0.65, 5
    apples cherries pears no ground cover killing frost           , 0.45, 0.95, 0.70, 4
    apples cherries pears no ground cover no frosts               , 0.60, 0.95, 0.75, 4
    apples cherries pears active ground cover killing frost       , 0.50, 1.20, 0.95, 4
    apples cherries pears active ground cover no frosts           , 0.80, 1.20, 0.85, 4
    apricots peaches stone fruit no ground cover killing frost    , 0.45, 0.90, 0.65, 3
    apricots peaches stone fruit no ground cover no frosts        , 0.55, 0.90, 0.65, 3
    apricots peaches stone fruit active ground cover killing frost, 0.50, 1.15, 0.90, 3
    apricots peaches stone fruit active ground cover no frosts    , 0.80, 1.15, 0.85, 3
    conifer trees                                                 , 1.00, 1.00, 1.00, 10
    kiwi                                                          , 0.40, 1.05, 1.05, 3
    olives 40% to 60% ground coverage by canopy                   , 0.65, 0.70, 0.70, 4
    pistachios no ground cover                                    , 0.40, 1.10, 0.45, 4
    walnut orchard                                                , 0.50, 1.10, 0.65, 4.5
    """
    
table12 = pd.read_csv(io.StringIO(table12data),
                           names=['Crop','Kcmini','Kcmmid','Kcmend','hmax'],
                           dtype=str)
for col in table12.columns:
    table12[col] = table12[col].str.strip()

columns.extend(table12.columns.tolist()[1:])

#FAO-56 Table 17. Basal crop coefficients, Kcb, for non stressed, well-managed crops in
#subhumid climates (RHmin = 45%, u2 = 2 m/s) for use with the FAO Penman-Montieth ETo
#   Crop                                                          Kcbini,Kcbmid,Kcbend
table17data = """
    small vegetables                                              , 0.15,  0.95,  0.85
    broccoli                                                      , 0.15,  0.95,  0.85
    brussel sprouts                                               , 0.15,  0.95,  0.85
    cabbage                                                       , 0.15,  0.95,  0.85
    carrots                                                       , 0.15,  0.95,  0.85
    cauliflower                                                   , 0.15,  0.95,  0.85
    celery                                                        , 0.15,  0.95,  0.90
    garlic                                                        , 0.15,  0.90,  0.60
    lettuce                                                       , 0.15,  0.90,  0.90
    onions dry                                                    , 0.15,  0.95,  0.65
    onions green                                                  , 0.15,  0.90,  0.90
    onions seed                                                   , 0.15,  1.05,  0.70
    spinach                                                       , 0.15,  0.90,  0.85
    radishes                                                      , 0.15,  0.85,  0.75
    vegetables solanum family solanaceae                          , 0.15,  1.10,  0.70
    eggplant                                                      , 0.15,  1.00,  0.80
    sweet peppers bell                                            , 0.15,  1.00,  0.80
    tomato                                                        , 0.15,  1.10,  0.70
    vegetables cucumber family cucurbitaceae                      , 0.15,  0.95,  0.70
    cantaloupe                                                    , 0.15,  0.75,  0.50
    cucumber fresh market                                         , 0.15,  0.95,  0.70
    cucumber machine harvest                                      , 0.15,  0.95,  0.80
    pumpkin winter squash                                         , 0.15,  0.95,  0.70
    squash zucchini                                               , 0.15,  0.90,  0.70
    sweet melons                                                  , 0.15,  1.00,  0.70
    watermelon                                                    , 0.15,  0.95,  0.70
    roots tubers                                                  , 0.15,  1.00,  0.85
    beets table                                                   , 0.15,  0.95,  0.85
    cassava year 1                                                , 0.15,  0.70,  0.20
    cassava year 2                                                , 0.15,  1.00,  0.45
    parsnip                                                       , 0.15,  0.95,  0.85
    potato                                                        , 0.15,  1.10,  0.65
    sweet potato                                                  , 0.15,  1.10,  0.55
    turnip rutabaga                                               , 0.15,  1.00,  0.85
    sugar beet                                                    , 0.15,  1.15,  0.50
    legumes leguminosae                                           , 0.15,  1.10,  0.50
    beans green                                                   , 0.15,  1.00,  0.80
    beans dry pulses                                              , 0.15,  1.10,  0.25
    chickpea                                                      , 0.15,  0.95,  0.25
    faba bean broad fresh                                         , 0.15,  1.10,  1.05
    faba bean dry seed                                            , 0.15,  1.10,  0.20
    garbanzo                                                      , 0.15,  1.05,  0.25
    green gram cowpeas fresh                                      , 0.15,  1.00,  0.55
    green gram cowpeas dry                                        , 0.15,  1.00,  0.25
    groundnut peanut                                              , 0.15,  1.10,  0.50
    lentil                                                        , 0.15,  1.05,  0.20
    peas fresh                                                    , 0.15,  1.10,  1.05
    peas dry seed                                                 , 0.15,  1.10,  0.20
    soybeans                                                      , 0.15,  1.10,  0.30
    artichokes                                                    , 0.15,  0.95,  0.90
    asparagus                                                     , 0.15,  0.90,  0.20
    mint                                                          , 0.40,  1.10,  1.05
    strawberries                                                  , 0.30,  0.80,  0.70
    fiber crops                                                   , 0.15,      , 
    cotton                                                        , 0.15,  1.12,  0.45
    flax                                                          , 0.15,  1.05,  0.20
    sisal                                                         , 0.15,  0.55,  0.55
    oil crops                                                     , 0.15,  1.10,  0.25
    castorbean ricinus                                            , 0.15,  1.10,  0.45
    canola                                               , 0.15,  1.10,  0.25
    safflower                                                     , 0.15,  1.10,  0.20
    sesame                                                        , 0.15,  1.05,  0.20
    sunflower                                                     , 0.15,  1.10,  0.25
    cereals                                                       , 0.15,  1.10,  0.25
    barley                                                        , 0.15,  1.10,  0.15
    oats                                                          , 0.15,  1.10,  0.15
    spring wheat                                                  , 0.15,  1.10,  0.15
    winter wheat                                                  , 0.15,  1.10,  0.15
    maize field grain corn 18% moisture                           , 0.15,  1.15,  0.15
    maize field grain corn harvested wet                          , 0.15,  1.15,  0.50
    maize sweet corn fresh                                        , 0.15,  1.10,  1.00
    maize sweet corn dry                                          , 0.15,  1.10,  0.15
    millet                                                        , 0.15,  0.95,  0.20
    sorghum grain                                                 , 0.15,  1.00,  0.35
    sorghum sweet                                                 , 0.15,  1.15,  1.00
    rice                                                          , 1.00,  1.15,  0.57
    alfalfa hay individual cutting periods                        , 0.30,  1.15,  1.10
    alfalfa hay for seed                                          , 0.30,  0.45,  0.45
    bermuda hay averaged cutting effects                          , 0.50,  0.95,  0.80
    bermuda hay spring crop for seed                              , 0.15,  0.85,  0.60
    clover hay berseem individual cutting periods                 , 0.30,  1.10,  1.05
    rye grass hay averaged cutting effects                        , 0.85,  1.00,  0.95
    sudangrass hay annual individual cutting periods              , 0.30,  1.10,  1.05
    grazing pasture rotated grazing                               , 0.30,  0.90,  0.80
    grazing pasture extensive grazing                             , 0.30,  0.70,  0.70
    turfgrass cool season                                         , 0.85,  0.90,  0.90
    turfgrass warm season                                         , 0.75,  0.80,  0.80
    sugarcane                                                     , 0.15,  1.20,  0.70
    banana first year                                             , 0.15,  1.05,  0.90
    banana second year                                            , 0.60,  1.10,  1.05
    cacao                                                         , 0.90,  1.00,  1.00
    coffee bare ground cover                                      , 0.80,  0.90,  0.90
    coffee with weeds                                             , 1.00,  1.05,  1.05
    date palms                                                    , 0.80,  0.85,  0.85
    palm trees                                                    , 0.85,  0.90,  0.90
    pineapple multiyear crop bare soil                            , 0.15,  0.25,  0.25
    pineapple multiyear crop with grass cover                     , 0.30,  0.45,  0.45
    rubber trees                                                  , 0.85,  0.90,  0.90
    tea nonshaded                                                 , 0.90,  0.95,  0.90
    tea shaded                                                    , 1.00,  1.10,  1.05
    berries bushes                                                , 0.20,  1.00,  0.40
    grapes table raisin                                           , 0.15,  0.80,  0.40
    grapes wine                                                   , 0.15,  0.65,  0.40
    hops                                                          , 0.15,  1.00,  0.80
    almonds no ground cover                                       , 0.20,  0.85,  0.60
    apples cherries pears no ground cover killing frost           , 0.35,  0.90,  0.65
    apples cherries pears no ground cover no frosts               , 0.50,  0.90,  0.70
    apples cherries pears active ground cover killing frost       , 0.45,  1.15,  0.90
    apples cherries pears active ground cover no frosts           , 0.75,  1.15,  0.80
    apricots peaches stone fruit no ground cover killing frost    , 0.35,  0.85,  0.60
    apricots peaches stone fruit no ground cover no frosts        , 0.45,  0.85,  0.60
    apricots peaches stone fruit active ground cover killing frost, 0.45,  1.10,  0.85
    apricots peaches stone fruit active ground cover no frosts    , 0.75,  1.10,  0.80
    avocado no ground cover                                       , 0.50,  0.80,  0.70
    citrus no ground cover 70% canopy                             , 0.65,  0.60,  0.65
    citrus no ground cover 50% canopy                             , 0.60,  0.55,  0.60
    citrus no ground cover 20% canopy                             , 0.45,  0.40,  0.50
    citrus with active ground cover or weeds 70% canopy           , 0.75,  0.70,  0.75
    citrus with active ground cover or weeds 50% canopy           , 0.75,  0.75,  0.75
    citrus with active ground cover or weeds 20% canopy           , 0.80,  0.80,  0.85
    conifer trees                                                 , 0.95,  0.95,  0.95
    kiwi                                                          , 0.20,  1.00,  1.00
    olives 40% to 60% ground coverage by canopy                   , 0.55,  0.65,  0.65
    pistachios no ground cover                                    , 0.20,  1.05,  0.40
    walnut orchard                                                , 0.40,  1.05,  0.60
    """

table17 = pd.read_csv(io.StringIO(table17data),
                           names=['Crop','Kcbini','Kcbmid','Kcbend'],
                           dtype=str)
for col in table17.columns:
    table17[col] = table17[col].str.strip()

columns.extend(table17.columns.tolist()[1:])

#FAO-56 Table 22. Ranges of maximum effective rooting depth (Zr)
#and soil water depletion fraction for no stress (p) for common
#crops
#   Crop                                      Zrmax1,Zrmax2,pbase
table22data = """
    broccoli                                   , 0.4,   0.6, 0.45
    brussel sprouts                            , 0.4,   0.6, 0.45
    cabbage                                    , 0.5,   0.8, 0.45
    carrots                                    , 0.5,   1.0, 0.35
    cauliflower                                , 0.4,   0.7, 0.45
    celery                                     , 0.3,   0.5, 0.20
    garlic                                     , 0.3,   0.5, 0.30
    lettuce                                    , 0.3,   0.5, 0.30
    onions dry                                 , 0.3,   0.6, 0.30
    onions green                               , 0.3,   0.6, 0.30
    onions seed                                , 0.3,   0.6, 0.35
    spinach                                    , 0.3,   0.5, 0.20
    radishes                                   , 0.3,   0.5, 0.30
    eggplant                                   , 0.7,   1.2, 0.45
    sweet peppers bell                         , 0.5,   1.0, 0.30
    tomato                                     , 0.7,   1.5, 0.40
    cantaloupe                                 , 0.9,   1.5, 0.45
    cucumber fresh market                      , 0.7,   1.2, 0.50
    cucumber machine harvest                   , 0.7,   1.2, 0.50
    pumpkin winter squash                      , 1.0,   1.5, 0.35
    squash zucchini                            , 0.6,   1.0, 0.50
    sweet melons                               , 0.8,   1.5, 0.40
    watermelon                                 , 0.8,   1.5, 0.40
    beets table                                , 0.6,   1.0, 0.50
    cassava year 1                             , 0.5,   0.8, 0.35
    cassava year 2                             , 0.7,   1.0, 0.40
    parsnip                                    , 0.5,   1.0, 0.40
    potato                                     , 0.4,   0.6, 0.35
    sweet potato                               , 1.0,   1.5, 0.65
    turnip rutabaga                            , 0.5,   1.0, 0.50
    sugar beet                                 , 0.7,   1.2, 0.55
    beans green                                , 0.5,   0.7, 0.45
    beans dry pulses                           , 0.6,   0.9, 0.45
    beans lima large vines                     , 0.8,   1.2, 0.45
    chickpea                                   , 0.6,   1.0, 0.50
    faba bean broad fresh                      , 0.5,   0.7, 0.45
    faba bean broad dry seed                   , 0.5,   0.7, 0.45
    garbanzo                                   , 0.6,   1.0, 0.45
    green gram cowpeas                         , 0.6,   1.0, 0.45
    groundnut peanut                           , 0.5,   1.0, 0.50
    lentil                                     , 0.6,   0.8, 0.50
    peas fresh                                 , 0.6,   1.0, 0.35
    peas dry seed                              , 0.6,   1.0, 0.40
    soybeans                                   , 0.6,   1.3, 0.50
    artichokes                                 , 0.6,   0.9, 0.45
    asparagus                                  , 1.2,   1.8, 0.45
    mint                                       , 0.4,   0.8, 0.40
    strawberries                               , 0.2,   0.3, 0.20
    cotton                                     , 1.0,   1.7, 0.65
    flax                                       , 1.0,   1.5, 0.50
    sisal                                      , 0.5,   1.0, 0.80
    castorbean ricinus                         , 1.0,   2.0, 0.50
    canola                            , 1.0,   1.5, 0.60
    safflower                                  , 1.0,   2.0, 0.60
    sesame                                     , 1.0,   1.5, 0.60
    sunflower                                  , 0.8,   1.5, 0.45
    barley                                     , 1.0,   1.5, 0.55
    oats                                       , 1.0,   1.5, 0.55
    spring wheat                               , 1.0,   1.5, 0.55
    winter wheat                               , 1.5,   1.8, 0.55
    maize field grain corn                     , 1.0,   1.7, 0.55
    maize sweet corn                           , 0.8,   1.2, 0.50
    millet                                     , 1.0,   2.0, 0.55
    sorghum grain                              , 1.0,   2.0, 0.55
    sorghum sweet                              , 1.0,   2.0, 0.50
    rice                                       , 0.5,   1.0, 0.20
    alfalfa for hay                            , 1.0,   2.0, 0.55
    alfalfa for seed                           , 1.0,   3.0, 0.60
    bermuda for hay                            , 1.0,   1.5, 0.55
    spring crop for seed                       , 1.0,   1.5, 0.60
    clover hay berseem                         , 0.6,   0.9, 0.50
    rye grass hay                              , 0.6,   1.0, 0.60
    sudangrass hay annual                      , 1.0,   1.5, 0.55
    grazing pasture rotated                    , 0.5,   1.5, 0.60
    grazing pasture extensive                  , 0.5,   1.5, 0.60
    turfgrass cool season                      , 0.5,   1.0, 0.40
    turfgrass warm season                      , 0.5,   1.0, 0.50
    sugarcane                                  , 1.2,   2.0, 0.65
    banana first year                          , 0.5,   0.9, 0.35
    banana second year                         , 0.5,   0.9, 0.35
    cacao                                      , 0.7,   1.0, 0.30
    coffee                                     , 0.9,   1.5, 0.40
    date palms                                 , 1.5,   2.5, 0.50
    palm trees                                 , 0.7,   1.1, 0.65
    pineapple                                  , 0.3,   0.6, 0.50
    rubber trees                               , 1.0,   1.5, 0.40
    tea non-shaded                             , 0.9,   1.5, 0.40
    tea shaded                                 , 0.9,   1.5, 0.45
    berries bushes                             , 0.6,   1.2, 0.50
    grapes table raisin                        , 1.0,   2.0, 0.35
    grapes wine                                , 1.0,   2.0, 0.45
    hops                                       , 1.0,   1.2, 0.50
    almonds                                    , 1.0,   2.0, 0.40
    apples cherries pears                      , 1.0,   2.0, 0.50
    apricots peaches stone fruit               , 1.0,   2.0, 0.50
    avocado                                    , 0.5,   1.0, 0.70
    citrus 70% canopy                          , 1.2,   1.5, 0.50
    citrus 50% canopy                          , 1.1,   1.5, 0.50
    citrus 20% canopy                          , 0.8,   1.1, 0.50
    conifer trees                              , 1.0,   1.5, 0.70
    kiwi                                       , 0.7,   1.3, 0.35
    olives 40% to 60% ground coverage by canopy, 1.2,   1.7, 0.65
    pistachios                                 , 1.0,   1.5, 0.40
    walnut orchard                             , 1.7,   2.4, 0.50"""

table22 = pd.read_csv(io.StringIO(table22data),
                           names=['Crop','Zrmax1','Zrmax2','pbase'],
                           dtype=str)
for col in table22.columns:
    table22[col] = table22[col].str.strip()

columns.extend(table22.columns.tolist()[1:])


# list crops in table11 that are not on the includeList
crops = table11[~table11['Crop'].isin(excludeList)]['Crop'].tolist()
crops += table12[~table12['Crop'].isin(excludeList)]['Crop'].tolist()
crops += table17[~table17['Crop'].isin(excludeList)]['Crop'].tolist()
crops += table22[~table22['Crop'].isin(excludeList)]['Crop'].tolist()

crops = [crop.strip() for crop in crops if crop.strip()]  # this is a list of crops from all tables, excluding those on the excludeList
crop = set(crops)   # get unique crops

crops = list(crops)
crops = sorted(crops)

def ConvertAgrimet():
    agrimet_crops = pd.DataFrame(data=agrimet_crop_data)
    agrimet_crops['Crop'] = agrimet_crops['label'].str.strip()
    agrimet_crops.drop(columns=['label'], inplace=True)
    agrimet_crops['Lini'] = agrimet_crops['cover_over_10pct_doy']-agrimet_crops['emergence_doy']
    agrimet_crops['Ldev'] = agrimet_crops['cover_over_70pct_doy']-agrimet_crops['cover_over_10pct_doy']
    agrimet_crops['Lmid'] = agrimet_crops['maturation_doy']-agrimet_crops['cover_over_70pct_doy']
    agrimet_crops['Llate'] = agrimet_crops['end_of_season_doy']-agrimet_crops['maturation_doy']
    agrimet_crops['Total'] = agrimet_crops['end_of_season_doy'] - agrimet_crops['emergence_doy']
    agrimet_crops['Plant Date'] = agrimet_crops['emergence_doy']
    agrimet_crops['Region'] = "agrimet"
    
    agrimet_crops["Kcini"] = agrimet_crops["init_crop_coeff"]
    agrimet_crops["Kcmid"] = agrimet_crops["full_cover_coeff"]
    agrimet_crops["Kcend"] = agrimet_crops["final_crop_coeff"]
    #agrimet_crops["hmax"] = agrimet_crops["max_root_depth_ft"] * 0.3048  # convert feet to meters
    
    agrimet_crops["Kcbini"] = agrimet_crops["init_crop_coeff"]
    agrimet_crops["Kcbmid"] = agrimet_crops["full_cover_coeff"]
    agrimet_crops["Kcbend"] = agrimet_crops["final_crop_coeff"]
    
    agrimet_crops["Zrmax1"] = agrimet_crops["root_depth_start"] * 0.3048  # convert feet to meters
    agrimet_crops["Zrmax2"] = agrimet_crops["max_managed_root_depth"] * 0.3048  # convert feet to meters
    agrimet_crops["pbase"] = agrimet_crops["management_allowed_depletion"]

    agrimet_crops = agrimet_crops[['Crop','Lini','Ldev','Lmid','Llate','Total','Plant Date','Region','Kcini', 'Kcmid', 'Kcend',
                                  'Kcbini', 'Kcbmid', 'Kcbend','Zrmax1', 'Zrmax2', 'pbase']]
    return agrimet_crops


df = ConvertAgrimet()
#df.to_csv('Agrimet_Crop_Parameters.csv', index=False)
df.to_json('Agrimet_Crop_Parameters.json', orient='records', lines=True)




crop_mappings = {
    "fruit_nut_crops":
        {
        "almonds": ["almonds no ground cover"],
        "apples cherries pears": [],
        "apples cherries pears active ground cover killing frost": [],
        "apples cherries pears active ground cover no frosts": [],
        "apples cherries pears no ground cover killing frost": [],
        "apples cherries pears no ground cover no frosts": [],
        "apricots peaches stone fruit": [],
        "apricots peaches stone fruit active ground cover killing frost": [],
        "apricots peaches stone fruit active ground cover no frosts": [],
        "apricots peaches stone fruit no ground cover killing frost": [],
        "apricots peaches stone fruit no ground cover no frosts": [],
        "deciduous orchard": [],
        "pistachios": ["pistachios no ground cover"],
        "walnut orchard": ["walnuts"],
        },
        
    "vegetable_crops":
        {
        "artichoke": ["artichokes"],
        "asparagus": [],
        "beans dry": ["beans dry pulses"],
        "beans green": [],
        "beans lima large vines": [],
        "beets": ["beets table"],
        "broccoli": [],
        "brussel sprouts": [],
        "cabbage": [],
        "cantaloupe": [],
        "carrots": [],
        "cauliflower": [],
        "celery": [],
        "chickpea": [],
        "crucifers": [],
        "cucumber": ["cucumber fresh market", "cucumber machine harvest"],
        "eggplant": [],
        "garlic": [],
        "lettuce": [],
        "onions": ["onion green","onions dry"],
        "onions (seed)": ["onion seed"],
        "parsnip": [],
        "peas dry seed": [],
        "peas fresh": ["peas"],
        "pumpkin winter squash": [],
        "radish": ["radishes"],
        "spinach": [],
        "squash zucchini": [],
        "strawberries": [],
        "sweet melons": [],
        "sweet peppers bell": [],
        "sweet potato": [],
        "tomato": [],
        "turnip rutabaga": [],
        "watermelon": ["water melons"],
        },
        
    "hay_pasture_crops":
        {
        "alfalfa first cutting cycle": ["alfalfa for hay", "alfalfa for seed", "alfalfa hay averaged cutting effects","alfalfa hay for seed"],
        "alfalfa other cutting cycles": ["alfalfa hay individual cutting periods","alfalfa total season"],
        "bermuda for hay": ["bermuda hay", "bermuda hay averaged cutting effects", "bermuda hay several cuttings"],
        "bermuda for seed": ["bermuda for seed","bermuda hay spring crop for seed"],
        "clover hay berseem": ["clover hay berseem averaged cutting effects", "clover hay berseem individual cutting periods","clover hay individual cutting periods"],
        "grass pasture": ["grazing pasture extensive","grazing pasture extensive grazing","grazing pasture rotated", "grazing pasture rotated grazing"],
        "rye grass hay": ["rye grass hay averaged cutting effects"],
        "sudan first cutting cycle": [],
        "sudan other cutting cycles": ["sudangrass hay annual","sudangrass hay annual averaged cutting effects","sudangrass hay annual individual cutting periods","sudangrass individual cutting periods"],
        },
        
    "field_crops":
        {
        "flax": [],
        "maize grain": ["maize field grain corn","maize field grain corn 18% moisture","maize field grain corn harvested wet"],
        "maize sweet": ["maize sweet corn", "maize sweet corn dry", "maize sweet corn fresh"],
        "potato": [],
        "sorghum grain": [],
        "sorghum sweet": [],
        "sunflower": [],
        },
        
    "grain_crops":
        {
        "grains small": [],
        "oats": [],
        "barley": [],
        "spring wheat": [],
        "winter wheat": [],
        },

    "berry_vine_crops":
        {     
        "berries bushes": [],
        "grapes table raisin": [],
        "grapes wine": ["grapes"],
        "hops": [],
        },
        
    "other_crops":
        {
        "canola": [],
        "conifer trees": [],
        "mint": [],
        "sugarbeet": ["sugar beet"],
        "turfgrass cool season": [],
        "turfgrass warm season": [],
        }
}

def AppendCropData(cropData, crop_name, variants, dfTable, excludeList):
    if crop_name not in excludeList:
        # get any rows in dfTable matching this crop
        dfCropData = dfTable.query(f"Crop =='{crop_name}'")
        dfCropData.drop(columns=['Crop'], inplace=True)
        
        # look in variants
        for variant in variants:
            dfVariantData = dfTable.query(f"Crop =='{variant}'")
            dfVariantData.drop(columns=['Crop'], inplace=True)
            if len(dfVariantData) > 0:
                dfCropData = pd.concat([dfCropData, dfVariantData])

        # iterate through columns in dfCropData table - for each column, resolve mulitple entries
        for col in dfCropData.columns:
            value = None
            if len(dfCropData) == 0:
                pass
            elif len(dfCropData) == 1:
                value = dfCropData[col].values[0]
            else:
                # if there are multiple entries for this crop in this table, take the average of the values
                # logic: if any of the records 'Region' contains 'mediterranean', then take the average of those records only
                scores = []
                for i, row in dfCropData.iterrows():
                    if "Region" in dfCropData.columns and "mediterranean" in row['Region']:
                        scores.append(2)
                        break
                        
                    elif "Region" in dfCropData.columns and "semi-arid" in row['Region']:
                        scores.append(1)
                        break

                    else:
                        scores.append(0)

                # get index of highest score
                best = 0
                for i, score in enumerate(scores):
                    if score > scores[best]:
                        best = i

                value = dfCropData.iloc[best][col]

            cropData[col] = value
                
    return cropData


# iterate through each crop category's crop, if the crop and its variants are not on the exclusion list,
# build up a list of parameters from each  table

cropDatas = []    # key=cropName, # value = array of parameters from each table

for category, crops in crop_mappings.items():
    # crops is a dictionary of crop: [variants]
    # get all records matching the crop or its variants from each table
    for crop, variants in crops.items():
        cropData = {"CropCategory": category, "Crop": crop}
        # first add the main crop
        cropData = AppendCropData(cropData, crop, variants, table11, excludeList)
        cropData = AppendCropData(cropData, crop, variants, table12, excludeList)
        cropData = AppendCropData(cropData, crop, variants, table17, excludeList)
        cropData = AppendCropData(cropData, crop, variants, table22, excludeList)
        
        # now add any variants
        #for variant in variants:
        #    cropData = AppendCropData(cropData, variant, table11, excludeList)
        #    cropData = AppendCropData(cropData, variant, table12, excludeList)
        #    cropData = AppendCropData(cropData, variant, table17, excludeList)
        #    cropData = AppendCropData(cropData, variant, table22, excludeList)

        # only add the crop if we found some data for it
        if any(len(v) > 0 for k,v in cropData.items() if k != 'Crop'):
            cropDatas.append(cropData)

# convert cropDatas to a dataframe
dfCrops = pd.DataFrame(cropDatas)

# order the columns
dfCrops = dfCrops[columns]

#dfCrops.set_index('crop', inplace=True)
#dfCrops.sort_index(inplace=True)
# save to csv
dfCrops.to_csv('crop_parameters.csv', index=False)





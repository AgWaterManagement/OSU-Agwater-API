"""
########################################################################
The cornE12FF2022.py module contains a function to setup and run pyfao56
for the (fully irrigated) E12 plot in a 2022 corn field study at the
Limited Irrigation Research Farm (LIRF) in Greeley, Colorado. Routines
related to the SoilProfile classes were also tested.

The cornE12FF2022.py module contains the following:
    run - function to setup and run pyfao56 for the E12 plot in a 2022
          corn field study in Greeley, Colorado.

11/30/2022 Scripts developed for running pyfao56 for 2022 corn data
########################################################################
"""

import pyfao56 as fao
import pyfao56.custom as custom
import os
import json

def to_json(model_results):
    """Convert model results to JSON format."""
    return model_results.to_dict(orient='records')

def run():
    """Setup and run pyfao56 for a 2022 corn field study"""

    # Get the module directory
    module_dir = os.path.dirname(os.path.abspath(__file__))

    # Specify the model parameters from parameters file
    par_file = os.path.join(module_dir, 'agwater.par')
    par = fao.Parameters()
    par.loadfile(par_file)

    # Specify the model weather data from weather file
    wth_file = os.path.join(module_dir, 'agwater.wth')
    wth = fao.Weather(wth_file)

    # Specify the irrigation schedule from irrigation file
    irr_file = os.path.join(module_dir, 'agwater.irr')
    irr = fao.Irrigation(irr_file)

    # Use ExampleSoil class to customload soil profile information
    depths = [100]
    thetaFC = [0.29]
    thetaIN = [0.26]
    thetaWP = [thetaFC[0] / 2]
    sol = custom.ExampleSoil()
    sol.customload(depths,thetaFC,thetaWP,thetaIN)
    #sol.savefile(os.path.join(module_dir, 'agwater.sol'))

    # Specify Kcb from overhead canopy images via an update file
    upd_file = os.path.join(module_dir, 'agwater.upd')
    upd = fao.Update(upd_file)

    # Running the model without Update or SoilProfile classes
    # mdl = fao.Model('2022-129', '2022-299', par, wth, irr=irr,
    #                 cons_p=True)
    # mdl.run()
    # print(mdl)
    # mdl.savefile(os.path.join(module_dir,'E12FF2022_default.out'))
    # mdl.savesums(os.path.join(module_dir,'E12FF2022_default.sum'))

    # Running the model with SoilProfile class
    # mdl_sol = fao.Model('2022-129', '2022-299', par, wth, irr=irr,
    #                     sol=sol, cons_p=True)
    # mdl_sol.run()
    # print(mdl_sol)
    # mdl_sol.savefile(os.path.join(module_dir,'E12FF2022_Soil.out'))
    # mdl_sol.savesums(os.path.join(module_dir,'E12FF2022_Soil.sum'))

    #Running the model with Update class
    # mdl_kcb = fao.Model('2022-129', '2022-299', par, wth, irr=irr,
    #                     upd=upd, cons_p=True)
    # mdl_kcb.run()
    # print(mdl_kcb)
    # mdl_kcb.savefile(os.path.join(module_dir,'E12FF2022_CCKcb.out'))
    # mdl_kcb.savesums(os.path.join(module_dir,'E12FF2022_CCKcb.sum'))

    ##########################################################################################
    # Run the model with Update and SoilProfile classes
    # cons_p=True is used to conserve the soil water content at the end of the simulation
    # aq_Ks=True uses curvilinear crop coefficients, False=linear
    ##########################################################################################
    mdl_all = fao.Model('2022-129', '2022-299', par, wth, irr=irr,
                        sol=sol, upd=upd, aq_Ks=True, cons_p=True)
    mdl_all.run()
    #print(mdl_all)
    #mdl_all.savefile(os.path.join(module_dir,'agwater.out'))
    #mdl_all.savesums(os.path.join(module_dir,'agwater.sum'))
    
    cnames = mdl_all.cnames
    odata = mdl_all.odata
    
    odata = odata.iloc[:,:-4]
    
    print(f'shape of odata before: {odata.shape}')
    
    odata = odata.reset_index(drop=True).drop_duplicates()
    print(f'shape of odata after duplicates removed: {odata.shape}')
    
    
    duplicate_columns = odata.columns[odata.columns.duplicated()]
    if not duplicate_columns.empty:
        print("Duplicate column names found:", duplicate_columns.tolist())
    
    
    #for col in odata.columns:
    #    print(f"{col}")  # Print the last value of each column
    
    
    odata = json.dumps(odata.to_dict(orient='records'))
    swbdata = json.dumps(mdl_all.swbdata)
    
    print("Column Names:", cnames)
    print("Model Output Data (JSON):", odata)
    print("Cumulative Seasonal Water Balance Data (JSON):", swbdata)
    

if __name__ == '__main__':
    run()

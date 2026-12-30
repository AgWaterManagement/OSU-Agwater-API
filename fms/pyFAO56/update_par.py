
# NEEDS WORK

def update_par(
   Kcmini= 0.2400,  # Kc Initial (FAO-56 Table 12)
   Kcmmid= 0.9700,  # Kc Mid (FAO-56 Table 12)
   Kcmend= 0.5500,  # Kc End (FAO-56 Table 12)
   Kcbini= 0.1500,  # Kcb Initial (FAO-56 Table 17)
   Kcbmid= 0.9600,  # Kcb Mid (FAO-56 Table 17)
   Kcbend= 0.5000   # Kcb End (FAO-56 Table 17)
   Lini=    30,     # Length Stage Initial (days) (FAO-56 Table 11)
   Ldev=    40,     # Length Stage Development (days) (FAO-56 Table 11)
   Lmid=    50,     # Length Stage Mid (days) (FAO-56 Table 11)
   Lend=    50,     # Length Stage End (days) (FAO-56 Table 11)
   hini=  0.0500,   # Plant Height Initial (m)
   hmax=  2.0000,   # Plant Height Maximum (m) (FAO-56 Table 12)
   thetaFC= 0.2070, # Vol. Soil Water Content, Field Capacity (cm3/cm3)
   thetaWP= 0.1035, # Vol. Soil Water Content, Wilting Point (cm3/cm3)
   theta0= 0.2070,  # Vol. Soil Water Content, Initial (cm3/cm3)
   Zrini= 0.2000,   # Rooting Depth Initial (m)
   Zrmax= 1.0500,   # Rooting Depth Maximum (m) (FAO-56 Table 22)
   pbase= 0.5000,   # Depletion Fraction (p) (FAO-56 Table 22)
   Ze= 0.0773,      # Depth of surface evaporation layer (m) (FAO-56 Table 19 and Page 144)
   REW= 8.0000      # Total depth Stage 1 evaporation (mm) (FAO-56 Table 19)
):
    """
    Update the parameter file with new values.
    """
    import os
    import fao56 as fao
    import custom

    file = f'''
************************************************************************
pyfao56: FAO-56 in Python
Parameter Data
************************************************************************
   {Kcmini:.4f} Kcmini, Kc Initial (FAO-56 Table 12)
   {Kcmmid:.4f} Kcmmid, Kc Mid (FAO-56 Table 12)
   {Kcmend:.4f} Kcmend, Kc End (FAO-56 Table 12)
   {Kcbini:.4f} Kcbini, Kcb Initial (FAO-56 Table 17)
   {Kcbmid:.4f} Kcbmid, Kcb Mid (FAO-56 Table 17)
   {Kcbend:.4f} Kcbend, Kcb End (FAO-56 Table 17)
   {Lini:2i} Lini, Length Stage Initial (days) (FAO-56 Table 11)
   {Ldev:2i} Ldev, Length Stage Development (days) (FAO-56 Table 11)
   {Lmid:2i} Lmid, Length Stage Mid (days) (FAO-56 Table 11)
   {Lend:2i} Lend, Length Stage End (days) (FAO-56 Table 11)
   {hini:.4f} hini, Plant Height Initial (m)
   {hmax:.4f} hmax, Plant Height Maximum (m) (FAO-56 Table 12)
   {thetaFC:.4f} thetaFC, Vol. Soil Water Content, Field Capacity (cm3/cm3)
   {thetaWP:.4f} thetaWP, Vol. Soil Water Content, Wilting Point (cm3/cm3)
   {theta0:.4f} theta0, Vol. Soil Water Content, Initial (cm3/cm3)
   {Zrini:.4f} Zrini, Rooting Depth Initial (m)
   {Zrmax:.4f} Zrmax, Rooting Depth Maximum (m) (FAO-56 Table 22)
   {pbase:.4f} pbase, Depletion Fraction (p) (FAO-56 Table 22)
   {Ze:.4f} Ze, Depth of surface evaporation layer (m) (FAO-56 Table 19 and Page 144)
   {REW:.4f} REW, Total depth Stage 1 evaporation (mm) (FAO-56 Table 19)
   '''


    module_dir = os.path.dirname(__file__)

    # Specify the model parameters from parameters file
    par_file = os.path.join(module_dir, 'agwater.par')
    par = fao.Parameters()
    par.loadfile(par_file)




from CoolProp.CoolProp import PropsSI

def get_gas_properties(gas):
    C_p = PropsSI ("Cpmass", "T", 300, "P", 100000, gas) / 1000

    # Use ideal-gas cp at 300 K throughout the run. Convert J to kJ here.
    C_p0 = PropsSI ("CP0MASS", "T", 300, "P", 100000, gas) / 1000

    M = PropsSI ("M", gas)

    R_u = PropsSI ("GAS_CONSTANT", gas)

    R = R_u / M / 1000

    C_v = C_p0 - R

    return R, C_p0, C_v

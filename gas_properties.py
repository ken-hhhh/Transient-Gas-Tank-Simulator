from functools import lru_cache

# CoolProp 7.2.0 values for dry air at the reference state used below.
# Air is the only gas in Orbit Rescue. Defer loading CoolProp for other gases.
AIR = (0.2870491267875601, 1.0047760912939265, 0.7177269645063664)


@lru_cache(maxsize=16)
def get_gas_properties(gas):
    if gas == "Air":
        return AIR
    from CoolProp.CoolProp import PropsSI

    # Use ideal-gas cp at 300 K throughout the run. Convert J to kJ here.
    C_p0 = PropsSI ("CP0MASS", "T", 300, "P", 100000, gas) / 1000

    M = PropsSI ("M", gas)

    R_u = PropsSI ("GAS_CONSTANT", gas)

    R = R_u / M / 1000

    C_v = C_p0 - R

    return R, C_p0, C_v

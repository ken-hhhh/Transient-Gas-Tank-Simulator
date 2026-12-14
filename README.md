# Transient-Gas-Tank-Simulator

Transient thermodynamic analysis of an aerospace gas storage tank using Python.

## Operating the receiver

Start the app with `streamlit run app.py`. In **Free Play**, set the supply and
discharge pressures and the valve openings, then run the simulation. **Apply
valves & advance** carries the final gas state into the next interval so you can
fill, isolate, and vent one vessel. **Prescribed mass flow** accepts inlet and
outlet flow rates directly.

**Equipment** shows valve position, flow direction, and the pressure and
temperature instruments. **Piping diagram** traces the connections. Select a
component to inspect it or zoom the drawing on smaller screens. **Flow detail** enlarges the receiver section at its physical aspect ratio.
Color shows modeled mean speed in m/s. Streaks and direction arrows show the inlet
jet, its near-wall return, and flow toward an open outlet. The field uses the
simulated port mass flows and bulk density. At each axial section its net flux
accounts for gas accumulating downstream. It assumes axisymmetry and responds
quasi-steadily to valve changes. Turbulent fluctuations, jet startup and decay,
and shocks lie outside this model. Pressure and temperature are tank averages.
CNG uses its modeled jet and return-flow field in the receiver cutaway.

In pressure-driven mode, flow is one-way through a 6 mm equivalent bore with
a discharge coefficient of 0.72 and effective area proportional to the opening.
The inlet and outlet use upstream gas properties and the compressible
[isentropic mass-flow relation](https://www.grc.nasa.gov/www/k-12/airplane/mflchk.html).
Run `python -m unittest verification_valves verification_cng_fill verification_receiver_flow` to check the
flow regimes, balances, valve transitions, and CNG challenges.

## Device Lab

Select **Device Lab** to compare a turbine, converging nozzle, subsonic diffuser,
and throttle. Set the inlet gas, absolute pressure, temperature, and mass flow.
After a Free Play run, **Use last Free Play state** copies the final gas,
pressure, and temperature. The device then runs at that fixed inlet state.

The devices use steady, adiabatic energy balances. The turbine produces shaft
work. The nozzle exchanges enthalpy for speed up to Mach 1. The diffuser slows
the gas to recover static pressure. The throttle holds enthalpy constant and
offers both an ideal-gas calculation and a CoolProp real-gas calculation.
The nozzle and diffuser size the passage for the specified mass flow. Valve and
rotor motion are illustrative. Run `python -m unittest verification_devices`
to check the energy balances, sonic limit, and property calculations.

In **Turbine**, try increasing the mass flow from 0.100 to 0.200 kg/s with
the other settings at their defaults. Shaft power doubles from 5.37 to 10.74 kW.
Over 10 s, total shaft work doubles from 53.70 to 107.40 kJ. Each kilogram
still delivers 53.70 kJ. Changing **Operating time** alone changes total work
while power stays constant.

## CNG Filling Challenge

In **Mission Mode**, select **CNG Filling Challenge**. Set the inlet
mass flow, then run the fill and watch the tank. In Beginner, choose a flow that
reaches the pressure target within 120 s and keeps peak gas temperature at 41 °C
or below. Intermediate adds supply temperature. Advanced adds a pressure
cutoff, gas budget, and optional staged flow.

Every difficulty uses the same 70 L tank, real-methane properties, a wall heat
balance, and a 25 s closed-inlet hold. The cutaway and plots follow the values
used to score each attempt. The initial conditions and tank dimensions come
from the [published CNG reference case](https://www.mdpi.com/2076-3417/10/21/7555#sec5-applsci-10-07555).

The cutaway estimates a round jet using a 16 mm effective inlet and the
tank-average density. A reduced-order return flow balances entrainment and
gas accumulation. Run `python verification_cng_fill.py` to check the bulk
balances, jet spreading, and flow conservation.

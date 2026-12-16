# Transient-Gas-Tank-Simulator

Transient thermodynamic analysis of an aerospace gas storage tank using Python.

## Orbit Rescue

Run `streamlit run app.py` to open the game. **Play** starts a fictional
rescue on the International Space Station. Choose **Skip to thermodynamics
practice** or open `?view=practice` for the original simulator.

In **Air for Ken**, use the pump slider or the + and − buttons
to keep the white marker in the green. When more crew members need air,
increase the pump speed. Ease off when demand drops.

Pip explains what to change as the flight progresses. **Guide** pauses
the flight and compares the current air supply with crew demand. The
lesson below the controls explains what is happening in the tank.
**Learn more** opens Free Play. Select the Orbit Rescue logo during a
flight to pause and return to the title. **Sound** controls the original
space music and mission effects. Music starts after you press Play or
open Sound and plays locally in the browser.

Earn at least one star to see Professor Penkova's animated congratulations.
With mission sounds on, a short computer-generated voice clip says
“Excellent!” The illustration and message are part of the game.

Drag the dial or slider at either valve, or use **−** and **+** for steps of
5 percentage points. The metal gate lifts as the valve opens. The dial shows
the opening even when no air is moving. A red × means the valve is closed.
On small screens the sliders and buttons sit just below the diagram.
The blue inlet admits air and the green outlet
supplies the crew. Check the actual flows in g/s. The crew regulator only
draws the requested amount, even when the outlet can pass more.

**Missions** offers four timed flights and a sandbox. Each flight adds a new
problem, from a leaking tank to a power outage or a failed cooler. You earn
points for the fraction of the flight spent meeting the crew's flow request
with the storage tank between 190 and 230 kPa. Solar storm also requires
10–50 °C. Complete repairs and score 70, 85 or 97 points for one, two or
three stars. Best stars are stored locally when browser storage is available.

**Workshop** lets you change tank volume, compressor pressure and cooling
capacity. **Engineering** shows live plots, energy and mass balances. The
game uses the receiver's air properties and valve parameters. A browser-side
solver advances the same mass and energy equations in 0.02 s steps. Pressure
is absolute. Mission ranges describe a fictional supply tank, separate from
the crew cabin. The animation illustrates flow direction and relative rate.

Run `python -m unittest verification_orbit` to check the game. The physics
and playability tests use Node.js when installed. Playing only requires
the usual Streamlit environment and a browser.

## Operating the receiver

In **Free Play**, set the supply and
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

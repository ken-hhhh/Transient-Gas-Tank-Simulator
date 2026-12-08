# Transient-Gas-Tank-Simulator

Transient thermodynamic analysis of an aerospace gas storage tank using Python.

## CNG Filling Challenge

Run `streamlit run app.py` and select **CNG Filling Challenge**. Set the inlet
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

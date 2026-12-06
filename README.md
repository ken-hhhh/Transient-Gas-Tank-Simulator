# Transient-Gas-Tank-Simulator
Transient thermodynamic analysis of an aerospace gas storage tank using Python.

## Compressed Natural Gas CFD

Run `streamlit run app.py` and select **Compressed Natural Gas CFD**. Set the
inlet reservoir pressure, temperature, and simulation duration, then select
**Run CFD Simulation**. The cutaway shows velocity magnitude, absolute pressure,
or temperature from the center plane of the 3D solution. Drag to rotate the
tank and use the timeline to inspect a point during the fill.

The model uses ideal methane and adiabatic walls on a fixed Cartesian mesh.
It covers the early, low-pressure part of filling. The
[NVIDIA PhysicsNeMo tank-filling example](https://docs.nvidia.com/physicsnemo/26.08/physicsnemo/examples/cfd/transient_conjugate_heat_transfer_tank_fill/README.html)
is the reference for the field visualization.

Run `python verification_cng.py` to check the stationary state and the mass
and energy balances.

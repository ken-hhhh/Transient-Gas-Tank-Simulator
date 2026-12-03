import math
from gas_properties import get_gas_properties
supported_gases = ["Air", "Nitrogen", "Oxygen", "Helium", "Argon", "Hydrogen"]
def get_positive_float(prompt):
    while True:
        try:
            value = float(input(prompt))

            if not math.isfinite(value):
                print("Please enter a finite number")
            elif value <= 0:
                print("Value must be greater than zero.")
            else:
                return value
        
        except ValueError:
            print("Please enter a valid number.")


# Zero is a valid flow rate when the inlet or outlet is closed.
def get_nonnegative_float(prompt):
    while True:
        try:
            value = float(input(prompt))

            if not math.isfinite(value):
                            print("Please enter a finite number")
            elif value < 0:
                print("Value must be positive")
            else:
                return value

        except ValueError:
            print("Please enter a valid number")

def get_valid_timestep(prompt, t_end):
    while True:
        try:
            value = float(input(prompt))
            if not math.isfinite(value):
                            print("Please enter a finite number")
            elif value > t_end:
                print("Timestep must be shorter than the duration")
            elif value <= 0:
                print("Timestep must be greater than zero")
            else:
                return value
        except ValueError:
            print("Please enter a valid number")

def get_valid_gas(prompt):
        while True:
            gas = input("Enter gas species: ").strip().capitalize()

            if gas in supported_gases:
                R, C_p, C_v = get_gas_properties(gas)
                return gas, R, C_p, C_v
            else:
                print("Unsupported gas species")
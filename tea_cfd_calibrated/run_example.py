"""Change the four numbers and run:  python run_example.py"""
from calibrated_cfd import brew

r = brew(tea_g=3.125, water_ml=250, temp=85, time=4)
print(f"strength     {r['A_per_cm']:.3f} A/cm  ({r['mg_per_mL']:.3f} mg/mL)")
print(f"tea temp end {r['T_end_C']:.1f} C")

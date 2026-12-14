"""Run one calibrated CFD brew. Change the four inputs, then:  python run_cfd.py"""
from tea_cfd import brew, camera_A

tea_g, water_ml, temp_C, time_min = 3.125, 250, 85, 4

r = brew(tea_g, water_ml, temp_C, time_min)
print(f"strength      {r['A_per_cm']:.3f} A/cm   ({r['mg_per_mL']:.3f} mg/mL)")
print(f"camera, 7 cm  {camera_A(r['A_per_cm'], 7.0) / 7.0:.3f} A/cm  (what our phone method would read)")
print(f"tea temp end  {r['T_end_C']:.1f} C")

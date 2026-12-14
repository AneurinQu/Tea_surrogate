import sys,json; import os; d=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,os.path.join(d,'..','simulator')); sys.path.insert(0,d)
import convection_sim as cs, teabag_mug_sim as m
from brew_data import ROWS
f=float(sys.argv[2]); b=sys.argv[1]
for k in ('U_INNER','H_TOP','H_TOP_RAD','H_OUTER'): setattr(m,k,getattr(m,k)*f)
r=[x for x in ROWS if x[0]==b][0]
s,info=cs.simulate_brew(3.125,r[4],r[5],r[3],return_fields=True)
print(json.dumps(dict(b=b,f=f,cfd=s,top=info['strength_top_unstirred'],Tcfd=info['T_mean'])),flush=True)

import json,numpy as np
from scipy.optimize import least_squares
from brew_data import ROWS
H={}
for l in open(__import__('os').path.join(__import__('os').path.dirname(__file__),'cfd_runs_heatscan.jsonl')):
    d=json.loads(l)
    if d['f']==0.75: H[d['b']]=d
R={r[0]:r for r in ROWS}
cal=[b for b in R if R[b][1]!='held']; held=[b for b in R if R[b][1]=='held']
def arr(bs): return (np.array([H[b]['cfd'] for b in bs]),np.array([R[b][8]/R[b][7] for b in bs]),np.array([R[b][7] for b in bs]))
C,y,L=arr(cal)
# linear through origin on A/cm
k=(C@y)/(C@C)
def sat(p,C,L): k,Am=p; return -np.log10(10**(-k*C*L)+10**(-Am))/L
fs=least_squares(lambda p: sat(p,C,L)-y,[1.0,3.5],bounds=([0,1],[20,6]))
ks,Am=fs.x
def rep(name,f):
    for grp,bs in (('cal',cal),('held',held)):
        c,yy,ll=arr(bs); p=f(c,ll); e=(p-yy)/yy*100
        print(name,grp,'RMS A/cm %.3f'%np.sqrt(np.mean((p-yy)**2)),'median|%%err| %.0f'%np.median(abs(e)))
        if grp=='held':
            for b,pp,yy_,ee in zip(bs,p,yy,e): print('  ',b,'pred %.3f meas %.3f err %+.0f%%'%(pp,yy_,ee))
print('k_lin=%.3f (A/cm per mg/mL)'%k); rep('linear',lambda c,l:k*c)
print('k_sat=%.3f Amax=%.2f'%(ks,Am)); rep('sat',lambda c,l:sat([ks,Am],c,l))
print('corr cal',np.corrcoef(C,y)[0,1])
# robust: drop B04
m=[b for b in cal if b!='B04']; c2,y2,_=arr(m); k2=(c2@y2)/(c2@c2); print('k_lin no B04 %.3f'%k2); rep('lin-noB04',lambda c,l:k2*c)
for b in R: print(b,R[b][1],'C=%.3f A/cm=%.3f T_end meas %.1f cfd %.1f'%(H[b]['cfd'],R[b][8]/R[b][7],R[b][6],H[b]['Tcfd']))

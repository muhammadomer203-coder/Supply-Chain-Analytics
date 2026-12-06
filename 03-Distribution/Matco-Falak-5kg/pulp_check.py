"""Optional independent CBC check of the base-case MILP: pip install pulp; python pulp_check.py."""
from pathlib import Path
import pandas as pd
import pulp as pl
d=Path(__file__).resolve().parent/'data'
def table(n):return pd.read_csv(d/(n+'.csv'))
q=table('demand_monthly').groupby('zone').demand.mean().round()
dc=table('dc_costs').set_index('node');rt=table('freight_rates').set_index('lane');ln=table('lanes_and_distances').set_index('lane')
s=table('supply').iloc[0]
m=pl.LpProblem('Matco',pl.LpMinimize)
y=pl.LpVariable.dicts('open',dc.index,cat='Binary')
edges=[(h,z) for h in dc.index for z in q.index if ln.at[h+'_'+z,'lead_days']<=4.9 and (z!='Z0' or h=='H0')]
x=pl.LpVariable.dicts('packs',edges,lowBound=0)
m+=y['H0']==1
for z in q.index:m+=pl.lpSum(x[h,j] for h,j in edges if j==z)==q[z]
for h in dc.index:m+=pl.lpSum(x[i,z] for i,z in edges if i==h)<=dc.at[h,'throughput_packs']*y[h]
m+=pl.lpSum(x.values())<=s.capacity_packs
m+=pl.lpSum(x[h,z]*(s.unit_cost+rt.at['P0_'+h,'PKR_pack']+.96*rt.at[h+'_'+z,'PKR_pack']+dc.at[h,'handling_PKR_pack']) for h,z in edges)+pl.lpSum(y[h]*(dc.at[h,'monthly_fixed_PKR']+dc.at[h,'safety_holding_PKR']) for h in dc.index)
m.solve(pl.PULP_CBC_CMD(msg=False))
assert pl.LpStatus[m.status]=='Optimal'
expected=table('network_comparison').query("scenario=='Base' and policy=='Location MILP'").total.iloc[0]
assert abs(pl.value(m.objective)-expected)<.1
print('CBC agrees:',pl.value(m.objective))


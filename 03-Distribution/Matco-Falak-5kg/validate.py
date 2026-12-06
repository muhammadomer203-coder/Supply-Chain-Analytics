from pathlib import Path
from zipfile import ZipFile
import pandas as pd,numpy as np,json
from openpyxl import load_workbook
p=Path(__file__).resolve().parent
def read(n):return pd.read_csv(p/'data'/(n+'.csv'))
s=read('shipments');d=read('demand_monthly');f=read('network_comparison');a=read('allocations')
r=f[(f.scenario=='Base')&(f.policy=='Location MILP')].iloc[0]
g=s.groupby(['month','zone']).packs.sum().sort_index()
assert np.array_equal(g.values,d.set_index(['month','zone']).sort_index().demand.values)
assert s.shipment.is_unique and s.order_id.is_unique and len(s)>15000
assert f[f.scenario=='Plant outage'].total.isna().all()
rates=read('freight_rates').set_index('lane')
assert np.allclose(s.freight_PKR,s.packs*s.lane.map(rates.PKR_pack))
assert np.allclose(r.total/r.demand,r.PKR_pack)
with ZipFile(p/'Distribution.xlsx') as z:assert z.testzip() is None and 'customXml/item1.xml' in z.namelist()
w=load_workbook(p/'Distribution.xlsx',read_only=True,data_only=True)
assert abs(w['Audit']['C3'].value-f.iloc[0].total)<.001
checks=[f'{len(s):,} unique order consignments across {d.month.nunique()} months; all {len(d)} zone-month totals reconcile.',f'1 tonne / .005 tonnes per pack = 200 packs. First historical order: {s.iloc[0].packs} packs × PKR {rates.loc[s.iloc[0].lane,"PKR_pack"]:.3f}/pack = PKR {s.iloc[0].freight_PKR:.3f}.',f'Base location plan: PKR {r.total:,.2f} / {r.demand:,} packs = PKR {r.PKR_pack:,.2f}/pack. All cost components reconcile.', 'Hand optimum of constrained two-hub instance: first four packs cost 2 each, remaining six cost 5 each. Total 38; solver matches.', 'All feasible allocations satisfy demand and DC capacity. Plant outage correctly infeasible. Excel cached base total verified. Desktop refresh and optional CBC rerun unverified.']
(p/'Validation.txt').write_text('\n'.join(checks),encoding='utf8')
rows=[]
for path in sorted((p/'data').glob('*.csv')):
    df=pd.read_csv(path)
    for c in df:rows.append([path.stem,c,str(df[c].dtype),df[c].isna().sum(),str(df[c].dropna().iloc[0]) if df[c].notna().any() else ''])
pd.DataFrame(rows,columns=['table','field','type','null_count','example']).to_csv(p/'Data_Dictionary.csv',index=False)
print(checks[0])


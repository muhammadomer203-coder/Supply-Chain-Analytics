"""Fixed seed 42. Exact fixed-charge network design by footprint enumeration and min-cost flow."""
from pathlib import Path
import itertools, math, json
import numpy as np
import pandas as pd
P=Path(__file__).resolve().parent
D=P/'data';D.mkdir(exist_ok=True)
def save(name,rows):
    a=pd.DataFrame(rows);a.to_csv(D/(name+'.csv'),index=False);return a
rng=np.random.default_rng(42)
cities=['Karachi','Hyderabad','Sukkur','Quetta','Multan','Faisalabad','Lahore','Gujranwala','Rawalpindi','Peshawar']
coords=[(24.86,67.01),(25.40,68.36),(27.71,68.86),(30.18,67.01),(30.20,71.47),(31.42,73.08),(31.52,74.36),(32.16,74.19),(33.60,73.05),(34.01,71.58)]
weights=np.array([24,10,8,6,11,8,14,5,8,6])/100
hubs=[0,1,2,4,6]; caps=[42000,8500,10500,12500,11000]; fixed=[60000,31000,39000,47000,52000]
bom=pd.read_csv(P/'inputs/bom_lines.csv').set_index('component_id')
rice=bom.loc['READY','gross_usage']*bom.loc['RICE','gross_usage'];bags=bom.loc['BAG','gross_usage']
value=rice*300+bags*42;hold=pd.read_csv(P/'inputs/costs_and_policy.csv').hold_rate.iloc[0]
def km(i,j):
    a,b=map(math.radians,coords[i]);c,d=map(math.radians,coords[j])
    return round(22+1.28*6371*2*math.asin(math.sqrt(math.sin((a-c)/2)**2+math.cos(a)*math.cos(c)*math.sin((b-d)/2)**2)))
nodes=[dict(node='P0',city=cities[0],type='finishing plant',lat=coords[0][0],lon=coords[0][1],capacity=40500,status='assumed SKU capacity')]
lanes=[];rates=[]
def lane(o,d,dist,mode,rate):
    lid=o+'_'+d
    lanes.append(dict(lane=lid,origin=o,destination=d,road_km=dist,mode=mode,lead_days=dist/550+.15,feasible=1))
    rates.append(dict(lane=lid,currency='PKR',PKR_pack_km=rate,PKR_pack=rate*dist,fuel_index=1,truck_packs=2000 if mode=='trunk' else 400,minimum_charge=0,discount=0))
for i,h in enumerate(hubs):
    nodes.append(dict(node='H'+str(i),city=cities[h],type='DC',lat=coords[h][0],lon=coords[h][1],capacity=caps[i],status='existing-style' if not i else 'candidate'))
    lane('P0','H'+str(i),0 if i==0 else km(0,h),'trunk',.041)
    for j in range(10):lane('H'+str(i),'Z'+str(j),km(h,j),'pooled road',.092)
for j,c in enumerate(cities):nodes.append(dict(node='Z'+str(j),city=c,type='zone',lat=coords[j][0],lon=coords[j][1],capacity=None,status='synthetic distributor catchment'))
save('nodes',nodes);ld=save('lanes_and_distances',lanes).set_index('lane');rt=save('freight_rates',rates).set_index('lane')
hist=pd.read_csv(P/'inputs/monthly_scale.csv')
hist['seasonality']=hist.groupby(hist.index//12).packs.transform(lambda s:s/s.mean())
orders=[];dem=[]
for t,row in hist.iterrows():
    zoneqty=rng.multinomial(int(row.packs),weights)
    for j,q in enumerate(zoneqty):
        count=min(q,max(10,round(q/40)))
        for units in rng.multinomial(q-count,np.ones(count)/count)+1:
            day=pd.Timestamp(row.month+'-01')+pd.Timedelta(days=int(rng.integers(0,28)))
            lid='H0_Z'+str(j);kmj=ld.at[lid,'road_km'];prom=day+pd.Timedelta(days=math.ceil(ld.at[lid,'lead_days']))
            late=int(rng.random()<.045+.00002*kmj);damage=int(rng.random()<.008)
            orders.append([len(orders)+1,'ORD'+str(len(orders)+1),lid,'Z'+str(j),row.month,str(day.date()),str(prom.date()),str((prom+pd.Timedelta(days=late)).date()),units,units*rt.at[lid,'PKR_pack'],damage,int(not late and not damage)])
        dem.append([row.month,'FX5','Z'+str(j),q,q,row.seasonality,int(row.promo)])
orders=save('shipments',pd.DataFrame(orders,columns='shipment order_id lane zone month dispatch promised delivered packs freight_PKR damaged_packs OTIF'.split()))
dem=save('demand_monthly',pd.DataFrame(dem,columns='month sku zone demand dispatched seasonality event'.split()))
dem['fulfilled']=dem.dispatched-orders.groupby(['month','zone']).damaged_packs.sum().reindex(pd.MultiIndex.from_frame(dem[['month','zone']])).values
dem.to_csv(D/'demand_monthly.csv',index=False)
demand=dem.groupby('zone').demand.mean().round().astype(int).values
sd=hist.packs.std(ddof=1)/30
stock=np.ceil(1.645*sd*np.sqrt([1,2,2,3,4])).astype(int)
save('inventory_params',[dict(sku='FX5',node=f'H{i}',service=.95,lead_days=L,safety_packs=stock[i],ROP_packs=math.ceil(sum(demand)/30*L+stock[i]),annual_hold_rate=hold,calibration='pooled network daily-equivalent SD proxy; conservative full-network buffer at each open DC') for i,L in enumerate([1,2,2,3,4])])
save('dc_costs',[dict(node=f'H{i}',monthly_fixed_PKR=fixed[i],handling_PKR_pack=4 if not i else 8,throughput_packs=caps[i],storage_packs=math.ceil(caps[i]/4),safety_holding_PKR=stock[i]*value*hold/12,existing=int(i==0)) for i in range(5)])
plantcap=min(1350*30,int(205000/rice),int(41500/bags))
save('supply',[dict(plant='P0',line_packs=40500,rice_kg_available=205000,bags_available=41500,capacity_packs=plantcap,unit_cost=value,minimum_dispatch=0)])
# Integral min-cost flow: successive shortest augmentations with reverse arcs for reallocation.
def flow(q,opened,prices,eligible):
    N=17;edges=[[] for _ in range(N)];refs={}
    def arc(a,b,c,v):
        edges[a].append([b,len(edges[b]),c,v]);edges[b].append([a,len(edges[a])-1,0,-v]);return edges[a][-1]
    for i in opened:
        arc(0,1+i,caps[i],0)
        for j in range(10):
            if eligible[i,j]:refs[i,j]=arc(1+i,6+j,int(q[j]),prices[i,j])
    for j,v in enumerate(q):arc(6+j,16,int(v),0)
    sent=0
    while sent<sum(q):
        dist=[float('inf')]*N;dist[0]=0;prev={}
        for _ in range(N-1):
            changed=False
            for a in range(N):
                for k,(b,rev,cap,w) in enumerate(edges[a]):
                    if cap and dist[b]>dist[a]+w+1e-9:dist[b]=dist[a]+w;prev[b]=(a,k);changed=True
            if not changed:break
        if 16 not in prev:return None
        path=[];b=16
        while b: a,k=prev[b];path.append((a,k));b=a
        qty=min(edges[a][k][2] for a,k in path)
        for a,k in path:
            b,rev,_,_=edges[a][k];edges[a][k][2]-=qty;edges[b][rev][2]+=qty
        sent+=qty
    x=np.zeros((5,10),dtype=int)
    for (i,j),edge in refs.items():x[i,j]=q[j]-edge[2]
    return x
scens={'Base':{},'Fuel +15%':{'fuel':1.15},'Demand +20%':{'demand':1.2},'Plant outage':{'plant':0},'Multan DC closed':{'closed':3},'Volume contract':{'contract':True}}
for var in ['fuel','demand','fixed','handling','holding']:
    for v in [.8,1.2]:scens.setdefault(f'{var} x{v}',{var:v})
save('scenarios',[dict(scenario=n,settings=json.dumps(v)) for n,v in scens.items()])
res=[];alloc=[]
def solve(name,par,policy):
    q=np.rint(demand*par.get('demand',1)).astype(int);tot=q.sum()
    baseline=policy=='As-is';f=par.get('fuel',1)
    # Existing footprint LP can choose spot or pooled contract on direct lanes.
    freight=np.array([[(rt.at[f'P0_H{i}','PKR_pack']+rt.at[f'H{i}_Z{j}','PKR_pack']*(1 if baseline else .96))*f for j in range(10)] for i in range(5)])
    if par.get('contract') and q[0]>=4500:freight[0,0]*=.88
    hand=np.array([4,8,8,8,8])*par.get('handling',1)
    eligible=np.array([[ld.at[f'H{i}_Z{j}','lead_days']<=4.9 and (j!=0 or i==0) for j in range(10)] for i in range(5)])
    best=None
    if tot<=plantcap*par.get('plant',1):
        for bits in itertools.product([0,1],repeat=4) if policy=='Location MILP' else [(0,0,0,0)]:
            op=[0]+[i+1 for i,b in enumerate(bits) if b]
            if par.get('closed') in op:continue
            x=flow(q,op,freight+hand[:,None],eligible)
            if x is None:continue
            costs=[tot*value,float((x*freight).sum()),float(x.sum(axis=1)@hand),sum(fixed[i] for i in op)*par.get('fixed',1),sum(stock[i] for i in op)*value*hold/12*par.get('holding',1)]
            if best is None or sum(costs)<best[0]:best=(sum(costs),op,x,costs)
    rec=dict(scenario=name,policy=policy,demand=tot,status='optimal' if best and not baseline else 'feasible' if best else 'infeasible',unserved=0 if best else tot)
    if best:
        total,op,x,cs=best;assert np.array_equal(x.sum(axis=0),q) and all(x.sum(axis=1)<=caps)
        rec.update(dict(zip(['production','freight','handling','fixed','holding'],cs)),total=total,PKR_pack=total/tot,open_DCs=' + '.join(cities[hubs[i]] for i in op),service_coverage=1,plant_util=tot/plantcap)
        for i,j in zip(*np.where(x)):alloc.append(dict(scenario=name,policy=policy,dc='H'+str(i),zone='Z'+str(j),packs=x[i,j],lane_freight=x[i,j]*freight[i,j],dc_util=x[i].sum()/caps[i]))
    res.append(rec)
for n,v in scens.items():
    for p in ['As-is','Fixed footprint LP','Location MILP']:solve(n,v,p)
out=save('network_comparison',res);save('allocations',alloc)
save('constraints',[dict(constraint=k,value=v) for k,v in [('Plant packs/month',plantcap),('Maximum last-leg days',4.9),('Contract minimum local packs for discount',4500),('Local zone must use Karachi',1),('DC capacity includes pooled fleet dispatch slots',1)]])
assert len(orders)>=15000 and orders.shipment.is_unique and len(hist)==36
assert orders.packs.sum()==dem.demand.sum() and np.allclose(hist.groupby(hist.index//12).seasonality.mean(),1)
assert (orders.dispatch<=orders.promised).all() and (orders.promised<=orders.delivered).all()
assert all(orders.lane.isin(ld.index))
assert np.allclose(out.dropna(subset=['total']).total,out.dropna(subset=['total'])[['production','freight','handling','fixed','holding']].sum(axis=1))
# Hand instance: supply 10, cheap DC capacity 4, costs 2 and 5 => 4*2+6*5=38.
testq=np.array([10]+[0]*9);testcost=np.zeros((5,10));testcost[0]=5;testcost[1]=2
old=caps[1];caps[1]=4;xx=flow(testq,[0,1],testcost,np.ones((5,10),bool));caps[1]=old
assert (xx*testcost).sum()==38
print(out[out.scenario=='Base'].to_string(index=False))
from report import build
build(P,orders,dem,out,pd.DataFrame(alloc),nodes,ld,rt)


"""Matco teaching model. Python 3.11+, seed 42. All event dates are calendar dates."""
from pathlib import Path
from collections import defaultdict
from datetime import date,timedelta
import math
import numpy as np
import pandas as pd
ROOT=Path(__file__).resolve().parent
D=ROOT/'data';D.mkdir(exist_ok=True)
rng=np.random.default_rng(42)
T=defaultdict(list)
def add(table,keys,*values):
    assert len(keys.split())==len(values),table
    T[table].append(dict(zip(keys.split(),values)))
def dt(s):return date.fromisoformat(str(s)[:10])
def plus(day,n):return day+timedelta(days=int(n))
def cash(x):return round(float(x),2)
end=dt('2026-09-27')
src=pd.read_csv(ROOT/'inputs/replenishment_orders.csv')
prod=pd.read_csv(ROOT/'inputs/production.csv')
master=pd.read_csv(ROOT/'00_BOM/material_master.csv').set_index('id')
types=['RICE','BAG','BELT','SEAL'];names=['Primary','Alternate','Reserve']
for i,k in enumerate(types):
    for j in range(3):
        v=f'S{i+1}{j+1}'
        add('supplier_master','supplier name category sourcing_region fx_share terms_days service_class provenance',v,k.title()+' '+names[j],k,'import-linked' if k in types[2:] or (k=='BAG' and j==2) else 'local',.8 if k in types[2:] else .35 if k=='BAG' and j==2 else 0,30+15*(j==1),names[j],'SYNTHETIC')
        add('contracts_price_agreements','contract supplier material currency benchmark qty_discount threshold effective_from effective_to',v+'-C',v,k,'PKR',master.loc[k,'assumed_PKR_per_unit'],.02,master.loc[k,'MOQ'],'2023-09-01','2026-12-31')
for dept in ['Buying','Quality','Production','Maintenance','Payables']:
    add('company_sites_departments','company site department function currency','MFL','KHI',dept,dept+' at Karachi finishing site','PKR')
sup=pd.DataFrame(T['supplier_master']).set_index('supplier')
totalweights=np.where(src.material=='RICE',src.quantity/600,np.where(src.material=='BAG',src.quantity/250,0))
ideal=(9988-(totalweights>0).sum())*totalweights/totalweights.sum()
counts=1+np.floor(ideal).astype(int)
idx=np.argsort(-(ideal-np.floor(ideal)),kind='stable')[:10000-counts.sum()]
counts[idx]+=1
facts=[];line_no=0
for ix,r in enumerate(src.itertuples()):
    k=r.material;i=types.index(k);unit='kg' if k=='RICE' else 'each';machine={'BELT':'GRADER','SEAL':'PACKER'}.get(k,'')
    po=r.po_id;pr=r.pr_id;rfq=r.rfq_id;issue=dt(r.approval_date);approved=dt(r.order_date);req=plus(approved,-int(rng.integers(6,13)));prap=plus(req,int(rng.integers(1,4)))
    target=dt(r.promised_date);method='competitive RFQ' if rng.random()<.77 else 'contract call-off';nb=3 if method.startswith('competitive') else 1
    base=float(r.unit_price_PKR);quotes=[]
    for j in range(nb):
        vendor=f'S{i+1}{j+1}';price=cash(base*(1+.045*np.sin(ix/16)+rng.normal(.006*j,.022)))
        tech=min(100, max(50, rng.normal(94-2*j,3)))
        quotes.append((vendor,price,tech))
    vals=[]
    for vendor,price,tech in quotes:
        com=100*min(z[1] for z in quotes)/price;score=.55*tech+.45*com
        bid=rfq+'-'+vendor
        add('supplier_bids','bid rfq supplier bid_date unit_price currency valid_days',bid,rfq,vendor,plus(approved,-1),price,'PKR',30)
        add('bid_evaluations','bid tech_score commercial_score technical_weight commercial_weight weighted_score',bid,tech,com,.55,.45,score)
        vals.append(score)
    winner=int(np.argmax(vals));vendor,price,_=quotes[winner];award=rfq+'-AW';agr=.02 if r.quantity>=master.loc[k,'MOQ'] else 0
    add('pr_headers','pr site department created requester priority',pr,'KHI','Maintenance' if machine else 'Production',req,'Role-'+k,'critical' if machine else 'routine')
    add('pr_lines','pr_line pr material quantity uom required_by bom_id bom_version equipment',pr+'-1',pr,k,r.quantity,unit,target,'FX-B01','1.0',machine)
    add('pr_approvals','approval pr approved decision approver elapsed_days',pr+'-A',pr,prap,'approved','Budget owner',(prap-req).days)
    add('rfq_events','rfq pr_line method released closed bids_received',rfq,pr+'-1',method,prap,plus(approved,-1),nb)
    add('sourcing_awards','award rfq winning_bid awarded supplier reason',award,rfq,rfq+'-'+vendor,approved,vendor,'highest weighted score' if nb>1 else 'framework call-off')
    add('po_headers','po pr award supplier contract site created issued currency commitment_quantity',po,pr,award,vendor,vendor+'-C','KHI',approved,issue,'PKR',r.quantity)
    add('po_approval_history','event po decision_date decision approver release_sequence',po+'-A',po,issue,'released','Procurement lead',1)
    qty=rng.multinomial(int(r.quantity)-counts[ix],np.ones(counts[ix])/counts[ix])+1
    for j,q in enumerate(qty):
        line_no+=1;line=f'L{line_no:05d}';q=int(q);due=plus(target,j//5);lot=po+'-LOT'+str(j+1);net=cash(price*(1-agr))
        add('po_lines','line po pr_line award supplier material equipment delivery_lot item_sequence issue_date promised qty uom list_price agreed_discount net_price committed bom_id bom_version',line,po,pr+'-1',award,vendor,k,machine,lot,j+1,issue,due,q,unit,price,agr,net,cash(net*q),'FX-B01','1.0')
        rec=acc=rej=pend=ontime=0;invnet=tax=credits=paid=overdue=real_leak=0.;mismatch=ncr=0;last=None
        delay=int(rng.choice([-2,-1,0,1,3,7],p=[.12,.17,.49,.1,.08,.04]))+int(winner==2)
        eventday=max(plus(issue,1),plus(due,delay))
        split=q>3 and rng.random()<.18
        chunks=[q//2,q-q//2] if split else [q]
        for chunk,amount in enumerate(chunks):
            day=plus(eventday,chunk*3);grn=line+'-G'+str(chunk);asn=grn+'A'
            if plus(day,-1)<=end:add('shipments_asn','asn line dispatch expected shipped_qty delivery_lot',asn,line,plus(day,-1),day,amount,lot)
            if day>end:continue
            last=day;rec+=amount
            bad=min(amount,max(1,int(amount*.04))) if rng.random()<(.045+.015*winner) else 0
            pending=(amount-bad) if day>=plus(end,-1) else 0;good=amount-bad-pending
            acc+=good;rej+=bad;pend+=pending;ontime+=good if day<=due else 0
            acct=plus(day,1) if pending==0 else None
            add('grn_headers','grn asn site receipt_date receiver',grn,asn,'KHI',day,'Stores')
            add('grn_lines','grn_line grn line received accepted rejected pending uom',grn+'1',grn,line,amount,good,bad,pending,unit)
            defect={'RICE':'Foreign matter above sample tolerance','BAG':'Seal strength below sample specification','BELT':'Incorrect drive profile','SEAL':'Element resistance outside specification'}[k]
            add('quality_inspections','inspection grn_line inspected decision_date accepted rejected pending defect',grn+'Q',grn+'1',day,acct,good,bad,pending,defect if bad else '')
            if bad:
                ncr+=1;nc=grn+'N';resolve=plus(day,int(rng.integers(5,17)));response=plus(day,3)
                add('ncr_cases','ncr inspection line supplier opened defect severity corrective_action resolved status',nc,grn+'Q',line,vendor,day,defect,'major','Quarantine lot; supplier to sort and verify replacement',resolve if resolve<=end else None,'closed' if resolve<=end else 'open')
                for typ,when,msg in [('notification',day,defect),('acknowledgement',plus(day,1),'Supplier logged complaint'),('response',response,'Containment and lot trace initiated')]:
                    if when<=end:add('supplier_communications','communication ncr supplier stage event_date narrative',nc+typ[:2],nc,vendor,typ,when,msg)
            billday=plus(day,int(rng.integers(2,7)))
            if billday>end or not good:continue
            inv=grn+'I';billed=good+bad if bad and rng.random()<.55 else good
            discount=0 if rng.random()<.065 else agr;ip=cash(price*(1-discount))
            amountnet=cash(billed*ip);itax=cash(amountnet*.05);gross=cash(amountnet+itax)
            terms=int(sup.loc[vendor,'terms_days']);paydue=plus(billday,terms)
            add('invoice_headers','invoice supplier invoice_date due_date terms_days currency net_PKR tax_PKR gross_PKR',inv,vendor,billday,paydue,terms,'PKR',amountnet,itax,gross)
            add('invoice_lines','invoice_line invoice line grn_line billed_qty accepted_qty invoice_discount net_unit_price net_PKR tax_PKR',inv+'1',inv,line,grn+'1',billed,good,discount,ip,amountnet,itax)
            invnet+=amountnet;tax+=itax;variance=cash(amountnet-good*net)
            credit=0
            if variance>.01:
                mismatch+=1;ex=inv+'X';fix=plus(billday,12);resolved=fix<=end and rng.random()<.65
                add('three_way_match_exceptions','exception invoice_line line reason disputed_net status',ex,inv+'1',line,'quantity and/or discount mismatch',variance,'credited' if resolved else 'unresolved')
                if resolved:
                    credit=cash(variance*1.05);credits+=credit
                    add('credit_debit_notes','note exception invoice type posted net_credit tax_credit gross_credit',ex+'C',ex,inv,'credit',fix,variance,cash(credit-variance),credit)
                real_leak+=0 if resolved else variance
            liability=cash(gross-credit);payday=plus(paydue,int(rng.integers(-2,18)));settled=0
            partial=rng.random()<.24
            for pn,amt in enumerate([cash(liability*.60),cash(liability-cash(liability*.60))] if partial else [liability]):
                actual=plus(payday,pn*12)
                if actual>end:continue
                pay=inv+'P'+str(pn);paid+=amt;settled+=amt
                add('payment_headers','payment supplier paid_date currency total_PKR method',pay,vendor,actual,'PKR',amt,'bank transfer')
                add('payment_allocations','allocation payment invoice invoice_line line applied_PKR',pay+'a',pay,inv,inv+'1',line,amt)
            if paydue<end:overdue+=liability-settled
        facts.append(dict(line=line,po=po,material=k,supplier=vendor,month=str(issue)[:7],qty=q,received=rec,accepted=acc,rejected=rej,pending=pend,open_qty=q-rec,due_line=int(due<=end),otif=int(ontime==q and due<=end),committed=cash(net*q),invoiced_net=cash(invnet),tax=cash(tax),credits_gross=cash(credits),paid=cash(paid),balance=cash(invnet+tax-credits-paid),overdue=cash(overdue),leakage=cash(real_leak),exceptions=mismatch,ncr=ncr,pr_po_days=(issue-req).days,bids=nb,contract_price_compliant=int(net<=base*(1-agr)+.01),negotiated_savings=cash((base-net)*q),realised_savings=cash((base-net)*acc-real_leak),ppv=cash((net-base)*q),late_days=(last-due).days if last else None,receipt_lead_days=(last-issue).days if last else None,fx_share=sup.loc[vendor,'fx_share']))
fact=pd.DataFrame(facts)
for name,rows in T.items():pd.DataFrame(rows).to_csv(D/(name+'.csv'),index=False)
fact.to_csv(D/'p2p_po_line_fact.csv',index=False)
pd.read_csv(ROOT/'00_BOM/bom_lines.csv').to_csv(D/'product_bom.csv',index=False)
pd.read_csv(ROOT/'00_BOM/material_master.csv').merge(pd.read_csv(ROOT/'00_BOM/equipment_material_links.csv'),left_on='id',right_on='material_id',how='left').to_csv(D/'materials_machines.csv',index=False)
from outputs import build
build(ROOT,fact,src,prod)


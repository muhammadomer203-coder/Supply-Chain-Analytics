from pathlib import Path
import json,math
import numpy as np
import pandas as pd
import xlsxwriter
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import simpleSplit
from reportlab.lib import colors
LABEL='Illustrative model built from public information and synthetic data. Not company internal data.'
URL='https://github.com/muhammadomer203-coder/Supply-Chain-Analytics'
def build(root,f,src,production):
    d=root/'data';out=root/'results';out.mkdir(exist_ok=True)
    def read(n):return pd.read_csv(d/(n+'.csv'))
    def save(df,n):df.to_csv(out/(n+'.csv'),index=False)
    po=read('po_lines');inv=read('invoice_lines');notes=read('credit_debit_notes')
    ii=inv.merge(po[['line','agreed_discount','net_price','list_price','material']],on='line',validate='many_to_one')
    ii['discount_shortfall']=ii.accepted_qty*(ii.net_unit_price-ii.net_price)
    ii['billing_excess']=(ii.billed_qty-ii.accepted_qty)*ii.net_unit_price
    bench=dict(zip(src.material,src.unit_price_PKR))
    ii['saving_before_credit']=ii.accepted_qty*ii.material.map(bench)-ii.net_PKR
    saved=ii.groupby('line').saving_before_credit.sum().add(notes.merge(inv[['invoice','line']],on='invoice',validate='one_to_one').groupby('line').net_credit.sum(),fill_value=0)
    f['realised_savings']=f.line.map(saved).fillna(0).round(2)
    f['discount_shortfall']=f.line.map(ii.groupby('line').discount_shortfall.sum()).fillna(0)
    f['billing_excess']=f.line.map(ii.groupby('line').billing_excess.sum()).fillna(0)
    f.to_csv(d/'p2p_po_line_fact.csv',index=False)
    total=f.committed.sum();months=f.month.nunique()
    g=f.groupby(['supplier','material']).agg(lines=('line','count'),committed=('committed','sum'),due=('due_line','sum'),good=('otif','sum'),received=('received','sum'),accepted=('accepted','sum'),open_qty=('open_qty','sum'),leakage=('leakage','sum'),lead_mean=('receipt_lead_days','mean'),lead_variance=('receipt_lead_days','var'),negotiated=('negotiated_savings','sum'),realised=('realised_savings','sum'),bids=('bids','mean'),compliance=('contract_price_compliant','mean')).reset_index()
    g['otif']=g.good/g.due;g['acceptance']=g.accepted/g.received;g['share']=g.committed/total
    g['segment']=np.select([g.material=='RICE',g.material.isin(['BELT','SEAL'])],['Strategic rice','Bottleneck spare'],default='Leverage packaging')
    save(g,'supplier_scorecard')
    mo=f.groupby(['month','material']).agg(lines=('line','size'),committed=('committed','sum'),invoiced=('invoiced_net','sum'),paid=('paid','sum'),overdue=('overdue','sum'),exceptions=('exceptions','sum'),ncr=('ncr','sum'),due=('due_line','sum'),good=('otif','sum'),cycle=('pr_po_days','mean'),open_qty=('open_qty','sum'),leakage=('leakage','sum'),realised=('realised_savings','sum')).reset_index()
    # Panels have a coherent monthly calendar even for intermittently purchased spares.
    mo=mo.set_index(['month','material']).reindex(pd.MultiIndex.from_product([sorted(f.month.unique()),['RICE','BAG','BELT','SEAL']],names=['month','material'])).reset_index()
    save(mo,'monthly')
    nc=read('ncr_cases');nc['recovery_days']=(pd.to_datetime(nc.resolved)-pd.to_datetime(nc.opened)).dt.days
    comm=read('supplier_communications').pivot(index='ncr',columns='stage',values='event_date').reset_index()
    save(nc.merge(comm,on='ncr',how='left'),'ncr_recovery')
    # One-year equivalent expected-cost comparison. Price/quality risks are valued once.
    annual=total*12/months;fx=(f.committed*f.fx_share).sum()/total
    top=g.nlargest(1,'committed').iloc[0];exposed=top['share'];unmatched=f.leakage.sum()*12/months
    defects=(f.rejected/f.qty*f.committed).sum()/total
    service=f.otif.sum()/f.due_line.sum()
    rows=[]
    for shock in ['Base','Supplier failure','FX +15%','Material +12%','Defects double','Lead time +25%']:
        for improved in [False,True]:
            moved=.2*exposed if improved else 0
            loss=(exposed-moved)/12 if shock=='Supplier failure' else 0
            if improved and shock=='Supplier failure':loss*=.65
            rate=defects*(2 if shock=='Defects double' else 1)*(.85 if improved else 1)
            price=annual*(1+(.15*fx if shock=='FX +15%' else 0)+(.12 if shock=='Material +12%' else 0))
            premium=annual*moved*.012;controls=160000 if improved else 0
            leakage=unmatched*(.22 if improved else 1);quality=price*rate*.6
            late=.08 if shock=='Lead time +25%' else 0
            if improved:late*=.65
            penalty=annual*(loss*.45+late*.025)
            rows.append(dict(scenario=shock,policy='Backup + match' if improved else 'Current',annual_material=price,premium=premium,annual_controls=controls,leakage=leakage,quality_cost=quality,disruption_cost=penalty,total_cost=price+premium+controls+leakage+quality+penalty,service_proxy=max(0,min(1,service-loss-late-(rate-defects))),fx_share=fx))
    sc=pd.DataFrame(rows);save(sc,'scenarios')
    # Three independently computed tests use event tables, not flattened Excel sums.
    checks=[]
    def valid(label,ok):
        assert ok,label
        checks.append('PASS '+label)
    valid('10,000 unique PO lines; all 318 parent quantities reconcile',len(po)==10000 and po.line.is_unique and np.array_equal(po.groupby('po').qty.sum().sort_index(),src.set_index('po_id').sort_index().quantity))
    gr=read('grn_lines');pa=read('payment_allocations');ph=read('payment_headers')
    valid('Receipt disposition and PO overreceipt', (gr.received==gr.accepted+gr.rejected+gr.pending).all() and (f.open_qty>=0).all())
    valid('Receipt, invoice and payment line foreign keys',all(v.line.isin(po.line).all() for v in [gr,inv,pa]))
    valid('PO value recalculated from quantity and net unit price',abs((po.qty*po.net_price).sum()-f.committed.sum())<.02)
    valid('Payables independently reconstructed from invoices, notes and bank headers',abs(read('invoice_headers').gross_PKR.sum()-notes.gross_credit.sum()-ph.total_PKR.sum()-f.balance.sum())<.02)
    valid('Payment allocations reconcile to payments',np.allclose(pa.groupby('payment').applied_PKR.sum().sort_index(),ph.set_index('payment').total_PKR.sort_index()))
    valid('Nonnegative outstanding and overdue within unpaid',((f.overdue<=f.balance+.01)&(f.balance>=-.01)).all())
    valid('Leakage equals quantity and discount excess less ex-tax credits',abs(f.leakage.sum()-ii.discount_shortfall.sum()-ii.billing_excess.sum()+notes.net_credit.sum())<.05)
    valid('Seen open PO and unpaid invoice cases',f.open_qty.sum()>0 and f.balance.sum()>0)
    valid('BOM rice consumption and integer bag explosion',np.allclose(production.rice_kg,production.completed*5/.98) and (production.bags_used==np.ceil(production.completed/.99-1e-10)).all())
    valid('All PO lines use approved material IDs and BOM version',set(po.material)==set(src.material) and po.bom_version.eq(1).all())
    for k,col in [('RICE','rice_kg'),('BAG','bags_used'),('BELT','belts_used'),('SEAL','seals_used')]:
        checks.append(f'{k}: M2 gross requirements actually issued {production[col].sum():,.2f}; procurement committed {f.loc[f.material==k,"qty"].sum():,.2f}. Timing, opening stock and open orders explain why totals differ.')
    (root/'Validation.txt').write_text('\n'.join(checks),encoding='utf8')
    cols=[]
    for path in sorted(d.glob('*.csv')):
        frame=pd.read_csv(path)
        for col in frame:cols.append([path.stem,col,str(frame[col].dtype),frame[col].isna().sum(),str(frame[col].dropna().iloc[0]) if frame[col].notna().any() else ''])
    pd.DataFrame(cols,columns=['table','field','type','missing','example']).to_csv(root/'Data_Dictionary.csv',index=False)
    wb=xlsxwriter.Workbook(root/'Procurement.xlsx');h=wb.add_format({'bold':1,'bg_color':'#16564b','font_color':'white'});title=wb.add_format({'bold':1,'font_size':19,'font_color':'#135347'});num=wb.add_format({'num_format':'#,##0.00'});green=wb.add_format({'bg_color':'#d9edcd','bold':1})
    defs=[('Procurement Manager',['committed','leakage','exceptions','cycle'],'Review unmatched discounts and overbilling by supplier before settlement.'),('COO',['open_qty','ncr','good','due'],'Compare open quantity within the selected material. Follow unresolved quality cases on critical spares.'),('CEO',['committed','invoiced','paid','overdue'],'Review contractual commitments and gross unpaid exposure separately. Payments include assumed tax.')]
    for role,fields,insight in defs:
        ws=wb.add_worksheet(role);ws.hide_gridlines(2);ws.set_column('A:E',21);ws.merge_range('A1:E1',role+' | Falak Extreme 5 kg',title);ws.merge_range('A2:E2',LABEL);ws.write('A4','Select material');ws.write('B4','RICE',green);ws.data_validation('B4',{'validate':'list','source':['RICE','BAG','BELT','SEAL']});ws.merge_range('A6:E6',insight);ws.write_row('A8',['PO issue month']+fields,h)
        for i,m in enumerate(sorted(f.month.unique()),8):
            ws.write(i,0,m);rr=mo[(mo.month==m)&(mo.material=='RICE')].iloc[0]
            for j,col in enumerate(fields,1):
                c=xlsxwriter.utility.xl_col_to_name(mo.columns.get_loc(col));ws.write_formula(i,j,f'=SUMIFS(Monthly!{c}$2:{c}${len(mo)+1},Monthly!A$2:A${len(mo)+1},A{i+1},Monthly!B$2:B${len(mo)+1},$B$4)',num,0 if pd.isna(rr[col]) else rr[col])
        ch=wb.add_chart({'type':'line'});ch.add_series({'name':fields[1],'categories':[role,8,0,7+months,0],'values':[role,8,2,7+months,2]});ch.set_title({'name':fields[1]+' by PO issue month'});ws.insert_chart('G4',ch)
    def sheet(name,df):
        ws=wb.add_worksheet(name);ws.freeze_panes(1,2);ws.set_column(0,len(df.columns)-1,18)
        for i,row in enumerate(df.itertuples(index=False,name=None),1):ws.write_row(i,0,[None if pd.isna(v) else v for v in row])
        ws.add_table(0,0,len(df),len(df.columns)-1,{'name':'T_'+name,'columns':[{'header':c} for c in df]})
    for name,df in [('Monthly',mo),('Scorecard',g),('Scenarios',sc),('LineFact',f),('Orders',po),('Receipts',gr),('Invoices',inv),('Allocations',pa),('Credits',notes),('Recovery',nc)]:sheet(name,df)
    ws=wb.add_worksheet('Audit');ws.set_column('A:D',23);ws.write_row('A1',['Measure PKR','Excel','Python','Difference'],h)
    for i,(name,form,val) in enumerate([('Committed','=SUMPRODUCT(T_Orders[qty],T_Orders[net_price])',f.committed.sum()),('Paid','=SUM(T_Allocations[applied_PKR])',f.paid.sum()),('Balance','=SUM(T_Invoices[net_PKR])+SUM(T_Invoices[tax_PKR])-SUM(T_Credits[gross_credit])-SUM(T_Allocations[applied_PKR])',f.balance.sum())],1):
        ws.write(i,0,name);ws.write_formula(i,1,form,num,val);ws.write(i,2,val,num);ws.write_formula(i,3,f'=B{i+1}-C{i+1}',num,0)
    wb.close()
    from power_query import embed
    embed(root)
    diff=sc.iloc[0].total_cost-sc.iloc[1].total_cost
    def new(name):
        return Canvas(str(root/name),pagesize=A4)
    def head(c,t):
        c.setFillColor(colors.HexColor('#16564b'));c.setFont('Helvetica-Bold',20);c.drawString(38,785,t);c.setFillColor(colors.black)
    def body(c,y,txt):
        c.setFont('Helvetica',10.5)
        for line in simpleSplit(txt,'Helvetica',10.5,510):c.drawString(38,y,line);y-=15
        return y-10
    c=new('Management_Recommendation.pdf');head(c,'Sourcing and payment decision | Matco Foods');y=748
    for t in ['Mohammad Omer Farooq | MGT-353 | Falak Extreme Basmati Rice 5 kg',LABEL,
        f'Commitments total PKR {total/1e6:,.2f}m over {months} issue months. The largest supplier, {top.supplier}, accounts for {exposed:.1%}. It supplies {top.material.lower()}. Concentration matters because replacing a rice supplier takes qualification and inventory cover.',
        f'Net invoices total PKR {f.invoiced_net.sum()/1e6:.2f}m before credits and tax. Actual gross payments total PKR {f.paid.sum()/1e6:.2f}m; open payables are PKR {f.balance.sum()/1e6:.2f}m, including PKR {f.overdue.sum()/1e6:.2f}m overdue at 27 September 2026. Do not compare gross payments directly with ex-tax committed spend.',
        f'Start with receipt-based invoice matching. Investigate PKR {f.leakage.sum():,.0f} in unresolved ex-tax price or quantity differences. Prioritise claims using the exception ledger and credit notes. Receipt approval, supplier correction and cash recovery are separate milestones.',
        f'The combined policy transfers 20% of the leading supplier allocation to a qualified backup at a 1.2% price premium, adds PKR 160,000 annual controls, and assumes 78% leakage prevention. Against current sourcing the base annual net saving is PKR {diff:,.0f} (negative means incremental cost). '+('Pilot the combined policy, then verify actual realised benefits.' if diff>0 else 'Negotiate a standby arrangement before committing to a permanent volume shift.'),
        f'At the assumed recovery and defect rates, the largest justifiable annual controls budget is PKR {diff+160000:,.0f} with the same backup premium. If this threshold is negative, the backup needs disruption protection or better terms to justify its cost. Validate freight, price, supplier recovery time and actual defect costs before implementation.',URL]:y=body(c,y,t)
    c.showPage();head(c,'Stress tests | annual expected cost');y=748
    for scn,sub in sc.groupby('scenario',sort=False):
        a,b=sub.iloc[0],sub.iloc[1];y=body(c,y,f'{scn}: current PKR {a.total_cost/1e6:.2f}m; backup + match PKR {b.total_cost/1e6:.2f}m. Service proxy {a.service_proxy:.1%} to {b.service_proxy:.1%}.')
    failure_gain=sc.iloc[2].total_cost-sc.iloc[3].total_cost
    trigger=-diff/(failure_gain-diff)
    y=body(c,y,f'Between a normal year and the specified failure year, the combined policy breaks even at a {trigger:.1%} annual probability of the modelled outage. Matching alone would save PKR {unmatched*.78-160000:,.0f} per year if it achieves the assumed recovery while bearing the entire control budget.')
    y=body(c,y,'Quality and service effects are scenario assumptions, not causal estimates. The failure case represents one month of leading-supplier unavailability. The new policy reduces stranded volume through prequalified cover. Demand, prices and order timing may vary in practice.')
    body(c,y,'Pilot measures: matched invoices before release, credit turnaround, alternate qualification lead time and actual cost per nonconforming lot. Data needed: approved vendor contracts, delivery schedules, incoming inspections, tax treatments, bank allocations and settlement disputes.');c.save()
    c=new('Dashboard_Export.pdf')
    for role,fields,ins in defs:
        head(c,role);y=body(c,744,LABEL);y=body(c,y,ins)
        for k,sub in f.groupby('material'):
            msg=(f'{sub.committed.sum()/1e6:.2f}m PKR committed; {sub.exceptions.sum()} invoice exceptions; PKR {sub.leakage.sum():,.0f} unrecovered.' if role.startswith('Procurement') else f'OTIF {sub.otif.sum()/sub.due_line.sum():.1%}, {sub.ncr.sum()} NCRs, {sub.open_qty.sum():,.0f} open '+('kg.' if k=='RICE' else 'pieces.') if role=='COO' else f'PKR {sub.paid.sum()/1e6:.2f}m paid; PKR {sub.overdue.sum()/1e6:.2f}m overdue.')
            y=body(c,y,k+' | '+msg)
        c.showPage()
    c.save()
    print('Lines',len(f),'committed',total,'overdue',f.overdue.sum(),'leakage',f.leakage.sum(),'annual delta',diff,'largest',top.supplier,exposed)


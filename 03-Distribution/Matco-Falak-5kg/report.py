import json, math
import numpy as np
import pandas as pd
import xlsxwriter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4,landscape
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.utils import simpleSplit
from pathlib import Path
LABEL='Illustrative model built from public information and synthetic data. Not company internal data.'
URL='https://github.com/muhammadomer203-coder/Supply-Chain-Analytics'
def build(P,orders,dem,out,alloc,nodes,ld,rt):
    data=P/'data';base=out.query("scenario=='Base'").reset_index(drop=True);a,lp,n=[r for _,r in base.iterrows()]
    monthly=orders.groupby(['zone','month']).agg(packs=('packs','sum'),freight=('freight_PKR','sum'),OTIF=('OTIF','mean'),orders=('order_id','count'),damaged=('damaged_packs','sum')).reset_index()
    monthly['road_km']=monthly.zone.map({z:ld.at['H0_'+z,'road_km'] for z in monthly.zone.unique()});monthly['cost_tkm']=monthly.freight/(monthly.packs*.005*monthly.road_km)
    # Pooled shipments: one contracted vehicle capacity applies to combined monthly volume.
    monthly['vehicle_equivalents']=np.ceil(monthly.packs/400);monthly['load_factor']=monthly.packs/(400*monthly.vehicle_equivalents)
    monthly.to_csv(data/'dashboard_fact.csv',index=False)
    wb=xlsxwriter.Workbook(P/'Distribution.xlsx');title=wb.add_format({'bold':1,'font_size':20,'font_color':'#07534D'});hdr=wb.add_format({'bold':1,'bg_color':'#15594C','font_color':'white','text_wrap':1});note=wb.add_format({'text_wrap':1,'valign':'vcenter'});num=wb.add_format({'num_format':'#,##0.00'});pct=wb.add_format({'num_format':'0.0%'});sel=wb.add_format({'bold':1,'bg_color':'#CDE6B9'})
    names=list(out.scenario.unique());roles=['Distribution Manager','COO','CEO'];zones=[x['city'] for x in nodes if x['type']=='zone']
    for ri,role in enumerate(roles):
        sh=wb.add_worksheet(role);sh.hide_gridlines(2);sh.set_column('A:A',24);sh.set_column('B:F',21);sh.merge_range('A1:F1',role+' | Falak Extreme 5 kg',title);sh.merge_range('A2:F2',LABEL,note)
        ops=zones if ri==0 else names[:6];sh.write('A4','Select zone' if ri==0 else 'Select scenario');sh.write('B4',ops[0],sel);sh.data_validation('B4',{'validate':'list','source':ops})
        sh.merge_range('A6:F7',['Monitor OTIF and damage before increasing pooled vehicle loads. Freight per tonne-km is an allocated tariff.','Review the footprint and dispatch headroom. A plant outage requires an alternate source capable of packing this SKU.','Compare the direct network with candidate DCs. Validate contracted volume and fixed costs before committing.'][ri],note)
        if not ri:
            labels=['Month','Packs','Freight PKR','OTIF','Load factor','Damaged packs'];sh.write_row('A9',labels,hdr)
            for i,month in enumerate(sorted(monthly.month.unique()),9):
                sh.write(i,0,month)
                for j,(col,field) in enumerate([('C','packs'),('D','freight'),('E','OTIF'),('K','load_factor'),('G','damaged')],1):
                    val=monthly.query("zone=='Z0' and month==@month")[field].iloc[0]
                    sh.write_formula(i,j,f'=SUMIFS(Trend!{col}$2:{col}$361,Trend!L$2:L$361,$B$4,Trend!B$2:B$361,A{i+1})',pct if j in [3,4] else num,val)
            chart=wb.add_chart({'type':'line'});chart.add_series({'name':'OTIF','categories':[role,9,0,44,0],'values':[role,9,3,44,3]});chart.set_title({'name':'Monthly on-time, in-full delivery'});sh.insert_chart('H8',chart)
        else:
            cols=['policy','open_DCs','plant_util','unserved','total','status'] if ri==1 else ['policy','total','PKR_pack','fixed','holding','unserved'];sh.write_row('A9',cols,hdr)
            for i,row in base.iterrows():
                sh.write(9+i,0,row.policy)
                for j,field in enumerate(cols[1:],1):
                    c=xlsxwriter.utility.xl_col_to_name(out.columns.get_loc(field)+1)
                    form=f'=IFERROR(INDEX(Plans!{c}$2:{c}${len(out)+1},MATCH($B$4&"|"&A{10+i},Plans!A$2:A${len(out)+1},0)),"")'
                    sh.write_formula(9+i,j,form,pct if field=='plant_util' else num,row[field])
            sh.write('A15','Monthly landed cost saving vs direct (PKR)');sh.write_formula('C15','=IF(B4="Plant outage","Infeasible",'+('E10-E12' if ri==1 else 'B10-B12')+')',num,a.total-n.total)
            ch=wb.add_chart({'type':'column'});c=4 if ri==1 else 1;ch.add_series({'name':'Monthly landed cost PKR','categories':[role,9,0,11,0],'values':[role,9,c,11,c]});sh.insert_chart('A18',ch)
    monthly['unused']=0;monthly['city']=monthly.zone.map(dict(zip(['Z'+str(i) for i in range(10)],zones)))
    # Align Excel columns to the dashboard references exactly.
    monthly=monthly[['zone','month','packs','freight','OTIF','orders','damaged','road_km','cost_tkm','vehicle_equivalents','load_factor','city']]
    plans=out.copy();plans.insert(0,'key',plans.scenario+'|'+plans.policy)
    def sheet(name,df):
        s=wb.add_worksheet(name);s.freeze_panes(1,1);s.set_column(0,len(df.columns)-1,18)
        for i,row in enumerate(df.itertuples(index=False,name=None),1):s.write_row(i,0,[None if pd.isna(x) else x for x in row])
        s.add_table(0,0,len(df),len(df.columns)-1,{'name':'T_'+name,'columns':[{'header':c} for c in df.columns]});return s
    sheet('Trend',monthly);sheet('Plans',plans);sheet('Flows',alloc);sheet('Shipments',orders);sheet('Lanes',ld.reset_index());sheet('Rates',rt.reset_index());sheet('Demand',dem);sheet('Supply',pd.read_csv(data/'supply.csv'));sheet('DCs',pd.read_csv(data/'dc_costs.csv'))
    sh=wb.add_worksheet('Audit');sh.set_column('A:A',40);sh.set_column('B:D',20);sh.write_row('A1',['Check','Excel formula','Python','Difference'],hdr)
    for i,(name,f,v) in enumerate([('All dispatched packs','=SUM(T_Shipments[packs])',orders.packs.sum()),('Base monthly cost components','=SUM(Plans!G2:K2)',a.total),('Packs in one tonne','=1000/5',200)],1):
        sh.write(i,0,name);sh.write_formula(i,1,f,num,v);sh.write(i,2,v);sh.write_formula(i,3,f'=B{i+1}-C{i+1}',num,0)
    wb.close()
    from power_query import embed
    embed(P)
    def page(c,title):
        c.setFillColor(colors.HexColor('#07554B'));c.setFont('Helvetica-Bold',22);c.drawString(40,785,title);c.setFillColor(colors.black)
    def body(c,y,msg):
        c.setFont('Helvetica',11)
        for line in simpleSplit(msg,'Helvetica',11,510):c.drawString(40,y,line);y-=16
        return y-9
    c=Canvas(str(P/'Management_Recommendation.pdf'),pagesize=A4);page(c,'Where should Matco distribute from?');y=745
    for msg in ['Mohammad Omer Farooq | MGT-353 | Matco Foods Limited (MFL)',LABEL,
        f'Pilot Multan and Lahore as regional distribution centres alongside Karachi. For {int(n.demand):,} packs in a representative month, the model lowers landed cost from PKR {a.PKR_pack:,.2f} to {n.PKR_pack:,.2f} per pack. Annualised savings are PKR {(a.total-n.total)*12/1e6:.2f} million at the same volume and rates.',
        f'Pooling on the existing footprint saves PKR {a.total-lp.total:,.0f} per month. Opening the two regional centres adds PKR {n.fixed-a.fixed:,.0f} in fixed monthly charges, but freight falls by PKR {a.freight-n.freight:,.0f}. Handling increases by PKR {n.handling-a.handling:,.0f} and safety-stock carrying cost increases by PKR {n.holding-a.holding:,.0f}.',
        f'The chosen footprint loses its advantage over the fixed-footprint LP if its combined incremental lease and operating charges rise by PKR {lp.total-n.total:,.0f} per month, all other allocations and rates held fixed. Reoptimise before signing a lease because another footprint may then win.',
        'Under a Multan closure, the model opens Sukkur and Lahore. This is a redesign option, not an immediate emergency response. A complete Karachi plant outage makes full service infeasible across all tested footprints. Regional DCs redistribute finished packs; they cannot replace lost production.',
        'Validate road distances, actual carrier tariffs and payloads, customer delivery windows, DC lease quotes, damage and actual lead-time distributions. Test alternative sourcing and the time required to activate each DC. Opening capex, taxes and one-time relocation costs are excluded. Annualised savings assume twelve comparable months.',
        URL]:y=body(c,y,msg)
    c.save()
    c=Canvas(str(P/'Dashboard_Export.pdf'),pagesize=A4)
    for role in roles:
        page(c,role+' | Base case');y=body(c,747,LABEL)
        if role==roles[0]:
            for z,g in monthly.groupby('city'):y=body(c,y,f'{z}: {g.packs.sum():,} packs; mean monthly OTIF {g.OTIF.mean():.1%}; pooled load {g.load_factor.mean():.1%}.')
            y=body(c,y,'Review damaged and late orders in the shipment ledger, starting with the lowest-service zones.')
        else:
            for _,row in (out[out.policy=='Location MILP'].head(6)).iterrows():y=body(c,y,f'{row.scenario}: '+(f'{row.open_DCs}; PKR {row.PKR_pack:,.2f}/pack; plant utilisation {row.plant_util:.1%}.' if pd.notna(row.total) else f'Infeasible; {row.unserved:,} packs exposed.'))
            y=body(c,y,'COO: qualify backup packing capacity. CEO: validate incremental lease and handling terms before approving the two-site pilot.')
        c.showPage()
    c.save()
    c=Canvas(str(P/'Network_Map.pdf'),pagesize=A4);page(c,'Finished-goods network');c.setFont('Helvetica',10);c.drawString(40,752,'Schematic projection of assumed city centroids. Green lines show the selected base allocation.')
    def xy(node):return 75+(node['lon']-67)*51,130+(node['lat']-24)*53
    nd={v['node']:v for v in nodes}
    for _,r in alloc.query("scenario=='Base' and policy=='Location MILP'").iterrows():c.setStrokeColor(colors.teal);c.line(*xy(nd[r.dc]),*xy(nd[r.zone]))
    for ndc in nodes:
        if ndc['type']=='zone':
            x,y=xy(ndc);c.circle(x,y,3,fill=1);c.drawString(x+5,y,ndc['city'])
    c.drawString(40,62,'Candidate DCs: Hyderabad, Sukkur, Multan, Lahore. Packing plant and base hub: Karachi.');c.save()


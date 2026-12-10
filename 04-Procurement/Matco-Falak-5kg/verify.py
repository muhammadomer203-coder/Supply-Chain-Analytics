from pathlib import Path
from zipfile import ZipFile
from xml.etree import ElementTree as ET
import pandas as pd
from pypdf import PdfReader
from openpyxl import load_workbook
r=Path(__file__).resolve().parent
def read(n):return pd.read_csv(r/'data'/(n+'.csv'))
logs=[]
def ck(c,v):
    assert v,c
    logs.append('PASS '+c)
for child,key,parent,pk in [('pr_lines','pr','pr_headers','pr'),('rfq_events','pr_line','pr_lines','pr_line'),('supplier_bids','rfq','rfq_events','rfq'),('bid_evaluations','bid','supplier_bids','bid'),('sourcing_awards','winning_bid','supplier_bids','bid'),('po_headers','award','sourcing_awards','award'),('po_lines','po','po_headers','po'),('shipments_asn','line','po_lines','line'),('grn_headers','asn','shipments_asn','asn'),('grn_lines','grn','grn_headers','grn'),('quality_inspections','grn_line','grn_lines','grn_line'),('ncr_cases','inspection','quality_inspections','inspection'),('supplier_communications','ncr','ncr_cases','ncr'),('invoice_lines','grn_line','grn_lines','grn_line'),('three_way_match_exceptions','invoice_line','invoice_lines','invoice_line'),('credit_debit_notes','exception','three_way_match_exceptions','exception'),('payment_allocations','invoice','invoice_headers','invoice')]:
    ck(f'{child}.{key} references unique {parent}.{pk}',read(parent)[pk].is_unique and read(child)[key].isin(read(parent)[pk]).all())
for name,earlier,later in [('po_lines','issue_date','promised'),('invoice_headers','invoice_date','due_date'),('rfq_events','released','closed')]:
    d=read(name);ck(name+' chronology',(d[earlier]<=d[later]).all())
payments=read('payment_allocations').merge(read('payment_headers'),on='payment').merge(read('invoice_headers'),on='invoice')
ck('Payment on or after invoice and by cutoff',((payments.paid_date>=payments.invoice_date)&(payments.paid_date<='2026-09-27')).all())
for name in ['Procurement.xlsx','Procurement_Pivots.xlsx']:
    with ZipFile(r/name) as z:
        ck(name+' archive integrity',z.testzip() is None)
        if 'Pivots' in name:ck('Three native slicer definitions',sum(x.startswith('xl/slicers/') and x.endswith('.xml') for x in z.namelist())==3)
        else:ck('Embedded Power Query package','customXml/item1.xml' in z.namelist())
        for n in z.namelist():
            if n.endswith('.xml'):ET.fromstring(z.read(n))
w=load_workbook(r/'Procurement.xlsx',read_only=True,data_only=True)
ck('Dashboard source contains 10,000 records',w['LineFact'].max_row==10001)
ck('Two-page decision memo and three dashboard pages',len(PdfReader(r/'Management_Recommendation.pdf').pages)==2 and len(PdfReader(r/'Dashboard_Export.pdf').pages)==3)
ck('Required breadth of fields',len({s for f in (r/'data').glob('*.csv') for s in pd.read_csv(f,nrows=0).columns})>=130)
(r/'File_checks.txt').write_text('\n'.join(logs),encoding='utf8');print(len(logs),'checks passed')


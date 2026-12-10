"""Causal limits: exposed packs are risk indicators, not realised lost output."""
from pathlib import Path
import pandas as pd
import numpy as np
root=Path(__file__).resolve().parent
def read(n):return pd.read_csv(root/'data'/(n+'.csv'))
def save(n,frame):frame.to_csv(root/'results'/(n+'.csv'),index=False)
po=read('po_lines');f=read('p2p_po_line_fact');gr=read('grn_lines').merge(read('grn_headers')[['grn','receipt_date']],on='grn',validate='many_to_one').merge(po[['line','promised']],on='line',validate='many_to_one')
good=gr[gr.receipt_date<=gr.promised].groupby('line').accepted.sum()
ex=po.merge(f[['line','open_qty','due_line']],on='line',validate='one_to_one')
ex['accepted_by_promise']=ex.line.map(good).fillna(0)
ex['short_by_promise']=np.where(ex.due_line==1,ex.qty-ex.accepted_by_promise,0)
ex['pack_equivalents_at_risk']=np.where(ex.material=='RICE',ex.short_by_promise*.98/5,np.where(ex.material=='BAG',ex.short_by_promise*.99,np.nan))
save('production_and_spare_exposure',ex[['line','po','material','equipment','promised','qty','open_qty','accepted_by_promise','short_by_promise','pack_equivalents_at_risk']])
cycle=read('pr_headers').merge(read('pr_approvals'),on='pr',validate='one_to_one').merge(read('po_headers'),on='pr',validate='one_to_one',suffixes=('_pr','_po')).merge(read('sourcing_awards'),on='award',validate='one_to_one').merge(read('rfq_events'),on='rfq',validate='one_to_one')
for col,a,b in [('PR_approval_days','created_pr','approved'),('RFQ_days','released','closed'),('award_to_issue_days','awarded','issued'),('PR_to_PO_days','created_pr','issued')]:cycle[col]=(pd.to_datetime(cycle[b])-pd.to_datetime(cycle[a])).dt.days
save('sourcing_cycles',cycle[['po','pr','rfq','method','bids_received','PR_approval_days','RFQ_days','award_to_issue_days','PR_to_PO_days']])
inv=read('invoice_headers')
inv['paid']=inv.invoice.map(read('payment_allocations').groupby('invoice').applied_PKR.sum()).fillna(0)
inv['credits']=inv.invoice.map(read('credit_debit_notes').groupby('invoice').gross_credit.sum()).fillna(0)
inv['outstanding']=(inv.gross_PKR-inv.paid-inv.credits).round(2)
inv['days_past_due']=(pd.Timestamp('2026-09-27')-pd.to_datetime(inv.due_date)).dt.days.clip(lower=0)
inv['settlement']=np.select([inv.outstanding==0,inv.paid>0],['settled','part-paid'],default='unpaid')
save('payables_aging',inv[inv.outstanding>0])


# Evidence, assumptions and AI review

Public context and earlier verification are recorded in 00_BOM/evidence.csv. The selected product is Falak Extreme Basmati Rice 5 kg, manufacturer Matco Foods Limited (MFL). The M4 supplier designations, awarded bids, payment terms, failure scenarios and attributed quality narratives are simulated. Approval applies to the illustrative model.

| Model driver | Low / base / high | Rationale |
|---|---|---|
| Backup allocation of leading supplier | 10% / 20% / 30% | Protect a portion of critical rice supply while retaining the core contract. |
| Backup premium | 0.5% / 1.2% / 2% | Extra qualification and lower committed volume. |
| Leakage prevented | 50% / 78% / 90% | A match control can catch missed discounts or billed rejects before settlement. |
| Annual control cost in PKR | 100,000 / 160,000 / 240,000 | Analyst time and exception management; replace with quotations. |
| Quality cost as fraction of rejected value | 0.3 / 0.6 / 1.0 | Handling, replacement and lost usable output sensitivity. |
| Defect multiplier | 1 / 1 / 2 | Stated deterioration stress. Improved case assumes 15% fewer defects. |
| Imported input FX shock | 0 / 0 / +15% | Applied to 80% of MRO price and 35% of reserve-converter bag price only. Local rice has zero direct FX exposure here. |
| Material inflation | 0 / 0 / +12% | Common cost shock across categories. |
| Backup residual coverage during failure | 15% / 35% / 55% | Emergency cover on remaining affected volume. |
| Failure duration and disruption cost | 0 / 1 / 2 months; penalty 25% / 45% / 65% of stranded value | One-month case is conditional and has no assumed annual probability. |
| Stress on promised lead times | 0 / 0 / +25% | Service proxy falls by an assumed eight percentage points; test with demand and actual buffers. |

**Working prompt.** Use approved FX-B01 v1.0 for Matco Foods' Falak Extreme 5 kg SKU, link rice and bags to output and belts/seals to equipment, retain M2 commitments, create exactly 10,000 scheduled PO lines over 36 issue months, and simulate auditable PR, award, receipt, quality, invoice, credit and settlement histories. Compare current sourcing and backup plus invoice matching. Preserve open cases at the cutoff and reconcile the Excel outputs with Python.

**Student input.** The student approved delivery-lot lines beneath the 318 M2 commitments. Earlier BOM approval and discovery are archived in 00_BOM. AI wrote and executed the scripts, generated the synthetic events and drafted the recommendation. Validation was performed programmatically. No independent student calculation or review beyond the recorded approvals is claimed.

**Corrections and checks.** Realised savings were computed over invoice-accepted quantities to exclude accepted stock awaiting billing. Credits were applied once and on the appropriate tax basis. Quantities were reconciled by parent PO instead of comparing only grand totals. Committed spend and invoiced spend use different populations and therefore their difference cannot stand in for savings. Unavailable company figures should be replaced by approved contracts, actual source-system timestamps, material inspection reports, credit registers and bank allocations before real use.


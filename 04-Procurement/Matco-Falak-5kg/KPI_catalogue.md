# KPI catalogue and dashboard layouts

| Decision metric | Formula, unit and denominator | Grain, filters and exclusions |
|---|---|---|
| Committed spend | Ordered quantity × agreed net unit price (PKR) | One scheduled PO line. Sum once; includes open orders. |
| Invoiced and paid spend | Net invoice value before credits and tax; payments = sum of actual gross allocations | Invoice line / allocation. Compare on consistent tax basis. Only events by cutoff. |
| Outstanding and overdue | Gross billed − gross credits − actual payments. Overdue = balance if due date < cutoff | Invoice basis, then aggregate to parent. Partial payments reduce exposure. |
| OTIF | Due lines with full accepted quantity received by promise / all due lines | Includes due open lines as misses; excludes future promises. Each line gets one vote. |
| Acceptance and lead variance | Accepted units / received units; sample variance of last receipt date minus issue date | Report within material and supplier; pending inspection counts in denominator. Lead variance uses observed receipt dates; partial/open lines can understate final lead. |
| PR approval / RFQ / release cycle | Date differences in calendar days | Prefer one row per bulk decision in sourcing_cycles. Dashboard PR cycle is schedule-line weighted. |
| Bid competitiveness | Count distinct bids per RFQ; 0.55 × technical + 0.45 × commercial determines award | Count RFQs once; distinguish direct call-offs. Annual spend-weighting gives a different decision metric. |
| Price compliance and PPV | Net unit price within discounted benchmark (0.01 PKR tolerance); PPV = (net PO price − prior benchmark) × ordered quantity | Supplier and category, one line. Contract ID alone does not establish price compliance. |
| Negotiated and realised savings | Committed benchmark less committed net price. Realised = billed accepted quantity × benchmark − net billed + net credits | Actual invoices only for realised savings. Open quantities and differing measurement bases make the raw gap unsuitable as a leakage estimate. |
| Discount and quantity leakage | Accepted invoiced quantity × missed unit discount + excess billed quantity × invoice unit price − ex-tax credits | Invoice/credit basis. Aggregate credits independently. Negative PPV is favourable. |
| Concentration and segmentation | Supplier committed spend / all committed spend; classify by material criticality and spend | Distinct supplier; exclude taxes and receipts. A low-spend spare can stop the packing line. |
| NCR and resolution | Distinct NCRs; resolved minus opened days | Exclude open cases from duration average; report open count separately. Review the response history before allocating fault. |
| Material availability | Accepted by promise, open quantities, shortage by material; risk equivalents = rice kg × 0.98 / 5 or bags × 0.99 | Separate material measures; no adding kg and pieces or interpreting late material as actual downtime. |
| Scenario cost and service | Annual benchmark spend + incremental premium + controls + residual leakage + quality and disruption costs | Filter by a single scenario/policy. Proxy service fraction is separate from historic contractual OTIF. |

**Procurement Manager.** Material slicer → monthly committed value, leakage, exceptions and elapsed PR-to-PO days → supplier scorecard and recovery ledger → challenge pricing and raise credits.

**COO.** Material slicer → open quantities, NCRs and due-versus-complete lines → critical spare and exposure records → prioritise a replacement or containment decision.

**CEO.** Material slicer → commitment, actual net invoices, gross settlements and overdue exposure → scenario comparison and supplier share → decide whether to fund controls and a backup commitment.


# Business value: why a parity gate matters for ad monetization

## Trustworthy ROAS drives correct spend decisions

ROAS is the primary signal advertisers and internal monetization teams use to allocate budget. When the BI dashboard shows gross ROAS (revenue before refunds) instead of net ROAS, every campaign with significant refund volume looks more profitable than it is. A team running on a 3.81 ROAS figure that is actually 3.47 will over-invest in underperforming campaigns and under-invest in better ones. The `adperf parity` gate catches this class of error before it reaches a stakeholder: it compiles the LookML measure SQL, evaluates it against the same seed data as the certified model, and fails CI if the numbers diverge by more than the configured tolerance. No warehouse credentials, no Looker license, no manual QA cycle.

## SLA enforcement means stakeholders know when numbers are stale

A certified metric is only useful if the data feeding it is fresh. The `adperf sla` command reads `sla_config.yml` (max age per source table) and compares the latest partition date in the warehouse against that threshold. If the pipeline was delayed overnight, `adperf sla --alert` prints a breach notice that can be routed to an on-call channel before the morning dashboard review. This eliminates the scenario where a stakeholder spends an hour analyzing "a drop in conversions" that is actually a missing data load. The evidence artifact (`evidence/sla_report.md`) gives an auditable record of when each source was last confirmed fresh.

## A self-service catalog reduces "which number is right?" tickets

Ad analytics teams consistently report that a large fraction of data-consumer questions are definitional: "Is this CTR raw clicks or billable clicks?", "Does revenue include refunds?". The `adperf catalog` command generates `docs/data_dictionary.md` (column-level definitions) and `docs/metric_catalog.md` (metric formulas with units) directly from the model and LookML, so the documentation is never out of sync with the code. Pairing that with `docs/reading-the-dashboards.md` — a plain-language guide to each KPI tile — means analysts and business partners can answer definitional questions themselves, reducing interrupts to the data engineering team and shortening the time from question to decision.

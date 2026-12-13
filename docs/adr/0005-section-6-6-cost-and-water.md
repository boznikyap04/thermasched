# ADR 0005: 6.6 goes on the site; water is priced on the water pumped round the cold plates

**Status:** Accepted, 2026-12-07 (the owner's request of that day). Replaces decisions D1
(6.6 on hold) and W1 (the priced water is the water used up) of
[ADR 0002](0002-macbook-rerun-water-and-model-size.md), and settles W2 (no water price).
**Source:** the thesis group's guide of 2026-12-04
([`references/thesisb_12-04.pdf`](../references/thesisb_12-04.pdf), kept locally), section
6.6; the group's messages of 2026-12-06 and 07 ("I think we'll use the existing schedule from
one of the scenarios instead so no need to do this", on a cost-only objective); the owner's
answers of 2026-12-07: 6.6 belongs on the site; for the water price and equation, "if they
stated this in the doc then okay"; which schedule stands for Test 6a is left for later.

## 1. Context

- ADR 0002 D1 put 6.6 on hold: with one electricity price all day, a run's cost is its kWh ×
  ₱15.2489, which the site shows for every run, and a cost-minimizing run would match the 6.4
  flat-carbon runs.
- The guide of 2026-12-04 asks for 6.6 with two tests, 6a (cost only: minimize p·E, p =
  ₱15.2489/kWh) and 6b (carbon only: the existing objective), each recording its electricity
  cost, water cost and emissions. It gives a water price, ₱0.11318/L (MWSS-RO approved tariff,
  Business Group 1, which includes commercial data centers), and the equation WC = price of
  water per litre × cold-plate inlet flow rate.
- The group then said it will use an existing schedule for 6a instead of a cost objective.

## 2. Decisions

| # | Decision |
|---|---|
| C1 | **6.6 is a page of the site**, "6.6 Cost and carbon", between 6.5 and 6.7. For every fleet and day it puts the Base's schedule (**Test 6b**, carbon only) beside the least-loaded baseline: electricity (kWh, ₱), water pumped and its cost, both costs together, and carbon, and what 6b saves. No new runs. |
| C2 | **Test 6a (cost only) is not settled.** The page says it is to come; the group names the existing schedule that stands for it. No cost objective is added to the model. |
| C3 | **Water is priced at ₱0.11318/L on the water pumped round the cold-plate loop** over the day (Σ flow × 5 min over plates and periods), as the guide's equation charges the inlet flow: about ₱96 a day on six servers, ₱0 on the 2-server fleet (no cold plate). The water used up stays shown, 0 L. Held in `scheduler/experiments.py` `WATER_PRICE_PHP_PER_L`. |

## 3. Consequences

- Every run's water cost on the site changes from "no price set" to a figure in ₱, with no
  re-solve: it is computed from the stored flows.
- The loop is closed, so this charges the same water each time it goes round; the thesis
  states the price as the guide's assumption.
- With one electricity price, the schedule that cuts carbon cuts the electricity bill by
  about the same share (12 to 16 % against the baseline on every fleet and day).
- When the group names 6a's schedule, the page adds it beside 6b; the choice is recorded here.

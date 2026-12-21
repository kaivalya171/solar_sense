---
marp: true
theme: default
paginate: true
title: SolarSense
description: Rooftop solar and Time-of-Day planner for Rajasthan
---

<!-- _class: lead -->

# SolarSense

### Rooftop solar and Time-of-Day power planner for Rajasthan

AWS Build with Kiro Hackathon · Problem Statement 05
SDG 7 (Affordable and Clean Energy) · SDG 13 (Climate Action)

<!--
Speaker notes:
SolarSense helps homes and institutions in Rajasthan see what rooftop solar will really save them, and plan each day's loads to save more.
-->

---

## The problem

Naive solar calculators use one formula:

> **PV size × fixed yield × average tariff rate**

In Rajasthan this overstates savings because it ignores:

- Telescopic consumption slabs
- Time-of-Day (ToD) peak surcharges and solar-hour rebates
- Desert dust on panels
- Export caps and reduced export rates
- Contract-demand penalties
- Battery wear

<!--
Speaker notes:
Every one of these lowers real savings. A consumer who trusts the naive number is disappointed, and a consumer who runs loads at the wrong time pays penalties.
-->

---

## Who it is for

| User group | Example | DISCOM |
|---|---|---|
| Domestic consumers | Jaipur home | JVVNL (Jaipur Vidyut Vitran Nigam Ltd) |
| Institutional consumers | Ajmer school, hostel, hospital | AVVNL (Ajmer Vidyut Vitran Nigam Ltd) |

Two preloaded Demo_Sites, each with a full stored year (2024) of hourly weather and air-quality data.

---

## What SolarSense does

1. **Reads the bill** (PDF, PNG or JPEG) and fills in the profile
2. **Selects the tariff rules** that apply, each with a citation
3. **Simulates a year** of hourly solar output, including dust
4. **Compares** the naive promise with real savings, factor by factor
5. **Forecasts tomorrow** and advises when cleaning pays
6. **Schedules** pumps, geysers, laundry and the battery under contract demand
7. **Asks before acting**: every plan change needs user approval
8. **Answers questions** through the Solar Advisor chat

---

## Core design rule

### Deterministic core, language model at the edge

| Deterministic Python (tested) | Language model (Claude on Amazon Bedrock) |
|---|---|
| Billing_Engine | Reads bills |
| Yield_Simulator | Explains tariff rules |
| Load_Profile_Builder | Answers chat questions |
| Reality_Check | Routes questions to tools |
| Planner (MILP) | |

**Number_Guard** checks every number an agent writes against that turn's tool results. The model never invents a rate, a kWh figure or a rupee amount.

<!--
Speaker notes:
All deterministic pages keep working with the model switched off.
-->

---

## Reality Check: naive vs real savings

Waterfall from the Naive_Estimate down to Real_Savings:

| Level | Meaning |
|---|---|
| N0 | Naive: kWp × 1,642 kWh/kWp × average rate |
| N1 | Clean simulated energy × average rate |
| N2 | Soiled simulated energy × average rate |
| N3 | Bill savings with slabs, no ToD, ideal netting |
| N4 | Adds ToD pricing |
| N5 | Real_Savings under the actual tariff |

Five factors, in order: **losses → soiling → slab position → ToD → export rules**.
They sum exactly to N0 − N5 (tested to within ₹1).

---

## Dust soiling and cleaning advice

- Soiling from PM2.5, PM10, rainfall and tilt using the published **HSU model** (pvlib)
- Soiling_Ratio stays between **0.6563 and 1**
- Ratio resets to 1 after heavy rain or a cleaning
- Soiled energy is never greater than clean energy

**Cleaning advice**
- Tests each of the next **7 days** as a cleaning day
- Values the energy recovered over the following **14 days**
- Recommends the earliest day where that value beats the cleaning cost, or says cleaning does not pay this week

---

## Day-ahead Planner

A mixed-integer linear program (PuLP + HiGHS, CBC fallback)

**Constraints**
- Each job runs once, fully, inside its allowed window
- Hourly energy balance: solar + import + discharge = load + export + charge + curtailment
- Apparent power within Contract_Demand, using a conservative linear bound **P + Q ≤ CD**
- Export at or below the Export_Cap every hour

**Objective:** minimise import cost − export value + battery wear cost

**Performance:** 10 jobs plus a battery in under 10 seconds
If no plan fits, it reports the smallest Contract_Demand that would.

---

## Battery vs wear

Battery_Wear_Cost per kWh discharged:

> **pack cost ÷ (cycle life × usable kWh)**

- No charging and discharging in the same hour
- State of charge stays inside its limits
- End-of-day charge is no lower than the start
- If wear cost exceeds the highest import and export rates, the battery stays idle

On the Plan page, a pack-cost slider and a Metering_Type toggle recompute the schedule live.

---

## Human in the loop

```
Proposed ──approve──▶ Approved ──(newer plan approved)──▶ Superseded
    └─────reject────▶ Rejected
```

- Only a user approval changes the Approved Plan
- **Hourly_Check** (EventBridge Scheduler, every hour):
  - Forecast differs by more than **15%** → new Proposed replan
  - Projected draw above **90% of Contract_Demand** → penalty warning naming the hour
- Alerts appear in the app and go out by email (Amazon SNS)
- **Inject_Cloud** demo control simulates arriving clouds on stage

---

## Solar Advisor chat

Coordinator agent (Strands Agents) with specialist agents as tools:

| Question type | Answered from |
|---|---|
| Scheduling | Planner and Forecast results |
| "Why is my bill high?" | Usage_Insights |
| What-if (PV, battery, shifted loads, metering, cleaning) | What_If simulation, no stored data changed |
| General solar practice | Guide_Library with source links |
| Off-topic | Polite refusal plus a suggested question |

- Adds an installer/DISCOM safety note and an "estimate, not financial advice" disclaimer automatically
- Schedule changes become Proposed Plans with Approve/Reject cards
- Target: **≥ 90%** on a 30-question evaluation set

---

## Trust and transparency

- Every tariff rule carries a **Citation** (document, clause, page, quote)
- **Verified / Unverified** badge on each rule
- **Assumption_Register** lists every unverified input with its source to check
  (e.g. grid emission factor 0.71 t/MWh, naive yield 1,642 kWh/kWp)
- **Assumptions page** shows them all
- Number_Guard flow: one rewrite if a number fails, then a templated summary from tool results

---

## Architecture on AWS

| Layer | Service |
|---|---|
| Frontend | React app in S3, served by CloudFront |
| API | FastAPI in one Lambda container image + Lambda Web Adapter (response streaming) |
| AI | Claude on Amazon Bedrock via Strands Agents |
| Plans, alerts, feedback | DynamoDB single table (SQLite locally) |
| Chat memory | S3 session bucket (30-day expiry) |
| Alerts | Amazon SNS email |
| Hourly check | EventBridge Scheduler |

Bills are processed in memory and never stored.
Reserved concurrency of 10 caps load and Bedrock spend.

---

## Tech stack

**Backend:** Python 3.12, FastAPI, Pydantic v2, pvlib, pandas, numpy, PuLP, HiGHS, Strands Agents, rank-bm25, reportlab

**Frontend:** React, Vite, TypeScript (strict), Tailwind CSS, Recharts, React Router

**Testing:** pytest, Hypothesis, Vitest, Testing Library, Playwright, strands-agents-evals

**Infrastructure:** AWS SAM, Lambda container image

**Data:** Open-Meteo (forecast, archive, air quality), NASA POWER fallback

---

## Built for a live demo

| If this fails | SolarSense does this |
|---|---|
| Live weather (error or > 10 s) | Uses stored data and shows a notice |
| Bedrock unavailable | Tariff, Reality, Tomorrow, Plan, Impact keep working; AI panels show "unavailable" |
| Planner infeasible | Shows the minimum Contract_Demand needed |
| SNS publish | Alert still stored and shown in the app |
| Too many requests | Busy message with Retry |
| Any request | Error banner naming the action, with Retry |

---

## Testing strategy

- **25 correctness properties** (Hypothesis, 100 examples each): slabs, bill totals, ToD, penalties, export caps, soiling bounds, waterfall, job placement, contract demand, battery, plan lifecycle, Number_Guard
- **Golden tests:** hand-calculated bills and Reality snapshots per Demo_Site
- **Integration tests:** Bill_Agent on four synthetic bills, Advisor routing, SNS
- **Advisor evaluation:** 30 questions, ≥ 90% pass rate
- **End-to-end (Playwright):** full onboarding-to-approval flow, plus a run with the model disabled
- **Smoke tests** after deploy

---

## Impact: SDG 7 and SDG 13

Impact page shows, per site:

- Annual solar energy used on site
- Annual solar energy exported
- Annual CO₂ avoided = reduction in grid import (MWh) × grid emission factor
- Energy of deferrable loads moved into solar hours by the plan

Cheaper bills for consumers (SDG 7) and lower grid emissions (SDG 13).

---

## Scope

**In scope**
- Two Demo_Sites, synthetic JVVNL and AVVNL bills
- Domestic and non-domestic tariff categories
- Day-ahead planning, approval, replanning and penalty warnings
- Solar Advisor chat

**Out of scope**
- Switching appliances, inverters or batteries
- Real bills, user accounts and login
- Agricultural tariffs and other DISCOMs
- Sizing sweeps, subsidy calculation, Hindi replies (stretch goals)

---

## Status and risks

**Status:** spec approved (requirements, design, tasks). Foundation tasks done: backend scaffold, domain models and Assumption_Register, frontend shell.

**Plan:** 17 dependency waves, so a team of 3–4 can work in parallel.

**Known risks**
- RERC tariff values not yet verified; all start as Unverified
- Meters record demand over 15–30 minutes; the Planner uses hourly steps
- The P + Q ≤ CD bound is conservative and may reject schedules that would fit
- Air-quality data is regional (~45 km, 3-hourly)

---

## Demo flow

1. Pick the Ajmer school, or upload a sample AVVNL bill
2. **Tariff:** cited rules with Verified/Unverified badges
3. **Reality:** waterfall from naive promise to real savings
4. **Tomorrow:** dusty forecast and cleaning advice
5. **Plan:** pump and laundry move into solar hours under the Contract_Demand line → Approve
6. **Inject_Cloud** → replan alert and penalty warning → Approve replan
7. **Advisor:** "Why is my May bill high?", "What if I add a 5 kWh battery?"

---

<!-- _class: lead -->

# Thank you

### SolarSense: real savings, planned with you

Questions?

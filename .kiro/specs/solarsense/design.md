# Design Document: SolarSense

## Overview

SolarSense is a web application with a Python backend that plans rooftop solar use for Rajasthan consumers served by JVVNL and AVVNL. It reads a bill, selects cited tariff rules, simulates a year of hourly solar output with dust soiling, compares a naive calculator's promise with real savings, forecasts the next day, schedules deferrable loads and a battery under contract demand, and manages plan approval, replanning and alerts. A chat Advisor answers questions by calling the same components.

The central design rule is **deterministic core, language model at the edge**. The Billing_Engine, Yield_Simulator, Load_Profile_Builder, Reality_Check, Planner and plan store are plain, tested Python. Agents built with Strands Agents on Amazon Bedrock call these as tools, extract bill fields and explain results in plain language. The Number_Guard checks every number an agent writes against that turn's tool results.

### Key decisions

| Decision | Choice | Reason |
|---|---|---|
| Backend runtime | FastAPI in one AWS Lambda container image, fronted by Lambda Web Adapter | pvlib, pandas, scipy and HiGHS exceed the 250 MB zip limit; container images allow 10 GB. Lambda Web Adapter supports response streaming for the Advisor and passes non-HTTP events (scheduler ticks) to `/events`. |
| Agents | Strands Agents inside the same Lambda, Claude on Amazon Bedrock | Python-native; supports agents as tools under an orchestrator; can move to Bedrock AgentCore later without code changes. |
| Optimiser | Mixed-integer linear program in PuLP, solved with HiGHS (CBC fallback) | Exact handling of job start binaries, battery exclusivity and a linear apparent-power bound; solves 24-hour problems in well under 10 seconds. |
| Apparent-power limit | Linear bound `P_import + Q ≤ Contract_Demand` | Since `sqrt(P² + Q²) ≤ P + Q` for non-negative P and Q, the bound is conservative and keeps the problem linear. |
| Soiling | `pvlib.soiling.hsu` with explicit cleaning resets | Validated published model; Soiling_Ratio bounded at about 0.6563 by its form. |
| Irradiance | Store GHI, DNI and DHI and transpose with pvlib | Works with both Open-Meteo and the NASA POWER fallback. |
| Data | One cached year (2024) per Demo_Site in the repo; live forecast behind a flag | Demo reliability. |
| Tariffs | Versioned `rerc.json` Tariff_Book with a Citation and verified flag on every rule | Lets the Rules_Agent cite without inventing; unverified values are labelled. |
| Frontend | React with Vite, TypeScript, Tailwind CSS, Recharts | Charts, approval cards and streaming chat. |
| Plan store | DynamoDB single table, SQLite adapter for local runs | Serverless with no idle cost; same interface locally. |
| Guide search | BM25 over 8–10 curated Markdown guides | No vector store to provision; deterministic. |
| Bills | Processed in memory and never stored | Satisfies 2.7 with no lifecycle setup. |

## Goals and Non-Goals

**Goals**
- Every acceptance criterion in requirements.md is met by a named component below.
- The deterministic pages (Tariff rule table, Reality, Tomorrow, Plan, Impact, Assumptions) work with the language model switched off.
- A team of 3–4 people can work in parallel after the foundation tasks.

**Non-Goals**
- Controlling appliances, inverters or batteries.
- User accounts, authentication and multi-tenant isolation.
- Agricultural tariffs and DISCOMs other than JVVNL and AVVNL.
- Sizing sweeps, subsidy calculation and Hindi replies.
- Sub-hourly (15 or 30 minute) demand metering. The Planner works in hourly steps (see Risks).

## Boundary Commitments

**This spec owns**
- The SolarSense backend (all API endpoints, deterministic engines, agents, plan store, alerts, scheduler handler).
- The Tariff_Book, Assumption_Register, Guide_Library, synthetic bills and cached site data under `data/`.
- The Web_App under `frontend/`.
- The AWS SAM template and container build under `infra/` and `backend/Dockerfile`.
- The Advisor_Eval_Set and its runner.

**Out of boundary**
- Official verification of tariff values. The team fills Citations from the RERC order; this spec only stores and displays them.
- Weather and air-quality forecasting. SolarSense consumes Open-Meteo and NASA POWER data.
- Email delivery beyond publishing to an SNS topic.
- AWS account setup, Bedrock model access approval and domain names.

**Allowed dependencies**
- External services: Amazon Bedrock (Claude via a cross-region inference profile), Open-Meteo forecast, archive and air-quality APIs, NASA POWER hourly API, Amazon DynamoDB, Amazon S3, Amazon SNS, Amazon EventBridge Scheduler, Amazon CloudFront.
- Libraries: FastAPI, Pydantic v2, pvlib, pandas, numpy, PuLP, highspy, strands-agents, strands-agents-evals, rank-bm25, boto3, PyYAML, reportlab, httpx, Hypothesis; React, React Router, Recharts, Tailwind CSS, Vitest, Testing Library, Playwright.
- Dependency direction inside the backend is fixed (see Architecture). Engines never import agents or API modules.

**Revalidation triggers**
- Any change to `data/tariffs/rerc.json` schema → re-run billing golden tests and Properties 1–7.
- Any change to the Planner formulation → re-run Properties 14–21 and the 10-second benchmark.
- Any change to agent prompts or tools → re-run the Advisor_Eval_Set (11.17) and Number_Guard tests.
- Any change to the plan state model → re-run Property 22.
- Changing the stored data year or Demo_Site coordinates → regenerate golden Reality values.

## Architecture

```mermaid
graph LR
    Browser --> CloudFront
    CloudFront --> StaticSite
    Browser --> FunctionURL
    FunctionURL --> WebAdapter
    WebAdapter --> FastAPI
    Scheduler --> WebAdapter
    FastAPI --> Agents
    FastAPI --> Engines
    Agents --> Engines
    Agents --> Bedrock
    Engines --> DataFiles
    FastAPI --> PlanStore
    PlanStore --> DynamoDB
    FastAPI --> Notifier
    Notifier --> SNS
    Agents --> SessionBucket
    Engines --> OpenMeteo
```

- **StaticSite** is an S3 bucket with the built Web_App, served by CloudFront with origin access control.
- **FunctionURL** is the Lambda Function URL with `InvokeMode: RESPONSE_STREAM`, CORS limited to the CloudFront domain and reserved concurrency of 10 (14.6).
- **Scheduler** is an EventBridge Scheduler rule that invokes the Lambda hourly with a JSON payload carrying a shared secret. Lambda Web Adapter forwards non-HTTP events to `POST /events`.
- **Engines** are the deterministic modules under `backend/app/core`.
- **SessionBucket** stores Advisor conversation sessions through the Strands S3 session manager.

### Dependency direction

`core/models` → `core/config` → `core/data` (sites, tariff book, assumptions) → `core/engines` (billing, pv, loadprofile, reality, optimizer, forecast, advisor tools) → `core/plans` (store, monitor, notifier) → `agents` → `api` → `main`.

Each layer imports only from layers to its left. `frontend` talks to the backend only over HTTP using the types in `frontend/src/api/types.ts`, which mirror the Pydantic response models.

### Technology stack

| Layer | Technology | Role |
|---|---|---|
| Frontend | React 18+, Vite, TypeScript (strict), Tailwind CSS, Recharts, React Router | Pages, charts, chat drawer |
| Frontend tests | Vitest, Testing Library, Playwright | Component and end-to-end tests |
| Backend | Python 3.12, FastAPI, Pydantic v2, uvicorn, managed with uv | API and validation |
| Modelling | pvlib, pandas, numpy | Solar position, transposition, temperature, PVWatts, HSU soiling |
| Optimisation | PuLP with highspy (HiGHS); CBC bundled with PuLP as fallback | Day-ahead MILP |
| Agents | strands-agents with BedrockModel; strands-agents-evals | Agents, orchestration, evaluation |
| Retrieval | rank-bm25 | Guide_Library search |
| Documents | reportlab | Synthetic bill PDFs |
| Backend tests | pytest, Hypothesis | Unit, property and integration tests |
| Infrastructure | AWS SAM, Lambda container image, Lambda Web Adapter, DynamoDB, S3, CloudFront, SNS, EventBridge Scheduler, Bedrock | Hosting and services |

Library versions are the latest stable releases at setup time, pinned in `uv.lock` and `package-lock.json`.

## System Flows

### Onboarding and Reality

```mermaid
sequenceDiagram
    participant U as User
    participant W as Web_App
    participant A as API
    participant B as Bill_Agent
    participant R as Rules
    participant RC as Reality_Check
    U->>W: Upload bill
    W->>A: POST bill extract
    A->>B: extract fields
    B-->>A: BillExtraction
    A-->>W: fields with gaps
    U->>W: Edit and confirm
    W->>A: POST sites
    A-->>W: site id
    W->>A: GET tariff rules
    A->>R: select rules
    R-->>W: RuleSelection with citations
    W->>A: GET reality
    A->>RC: simulate year and bills
    RC-->>W: waterfall and monthly data
```

### Hourly check, Inject_Cloud and approval

```mermaid
sequenceDiagram
    participant S as Scheduler or Inject_Cloud
    participant M as Monitor
    participant F as Forecast
    participant P as Planner
    participant St as PlanStore
    participant N as Notifier
    participant U as User
    S->>M: run check for site and date
    M->>St: get Approved plan and overrides
    M->>F: forecast remaining hours
    F-->>M: hourly PV
    M->>M: deviation and projected kVA
    alt deviation above 15 percent
        M->>P: replan remaining hours
        P-->>M: schedule
        M->>St: save Proposed plan
        M->>N: replan alert
    end
    alt projected kVA above 90 percent of CD
        M->>N: penalty warning
    end
    U->>St: approve or reject
    St-->>U: Approved plan changes only on approve
```

### Plan lifecycle

```mermaid
stateDiagram-v2
    [*] --> Proposed
    Proposed --> Approved: user approves
    Proposed --> Rejected: user rejects
    Approved --> Superseded: another plan approved for same site and date
    Rejected --> [*]
    Superseded --> [*]
```

## File Structure Plan

```
Makefile                                   # dev, test, build, deploy, smoke targets
backend/
  pyproject.toml                           # dependencies, ruff, pytest and Hypothesis settings
  Dockerfile                               # Lambda base image + Lambda Web Adapter extension
  app/
    main.py                                # FastAPI app factory, router registration, CORS, error handlers
    config.py                              # Settings from environment (model id, table, bucket, flags, secret)
    core/
      models.py                            # Shared Pydantic domain types (SiteProfile, Job, Battery, PV, Citation, ...)
      data/
        sites.py                           # Demo_Site registry, cached data loader, custom site store
        tariff_book.py                     # Tariff_Book schema, load, dump, validation
        assumptions.py                     # Assumption_Register load and lookup
        weather_client.py                  # Open-Meteo and NASA POWER clients with timeout and fallback
      billing/
        engine.py                          # compute_bill, marginal_rate, TariffVariant
        rules.py                           # select_rules (deterministic rule selection)
      pv/
        yield_sim.py                       # Clean hourly AC energy (transposition, temperature, PVWatts)
        soiling.py                         # HSU soiling with rain and cleaning resets
      loadprofile/
        builder.py                         # Hourly load from monthly units and appliance templates
        templates.py                       # Appliance shape templates
      reality/
        waterfall.py                       # Naive_Estimate, Real_Savings, five-factor decomposition
        impact.py                          # Self-consumption, export, CO2, shifted energy
      optimizer/
        milp.py                            # Day-ahead MILP build and solve
        baseline.py                        # Baseline_Schedule and cost, brute-force reference for tests
      forecast/
        tomorrow.py                        # Next-day PV with carried soiling, live or stored
        cleaning.py                        # Cleaning advice reference algorithm
      advisor/
        what_if.py                         # What_If simulation without side effects
        usage_insights.py                  # Usage_Insights computation
        guides.py                          # Guide_Library index and BM25 search
        postprocess.py                     # Disclaimer and safety-note insertion
      guard/
        numbers.py                         # Number_Guard extraction and check
      plans/
        store.py                           # PlanStore protocol, state transitions
        store_dynamo.py                    # DynamoDB adapter
        store_sqlite.py                    # SQLite adapter for local runs and tests
        monitor.py                         # Hourly_Check, deviation, warnings, Inject_Cloud overrides
        notifier.py                        # SNS publisher and in-app alert records
    agents/
      model.py                             # BedrockModel factory, availability probe
      bill_agent.py                        # Bill_Agent (vision + structured output)
      rules_agent.py                       # Rules_Agent explanation
      forecast_agent.py                    # Forecast_Agent tools wrapper
      planner_agent.py                     # Planner tools wrapper
      action_agent.py                      # Action_Agent tools wrapper (propose only)
      coordinator.py                       # Advisor orchestrator, tool trace collection, Number_Guard loop
      prompts.py                           # System prompts for every agent
    api/
      routes_health.py                     # GET /health, GET /status
      routes_sites.py                      # Sites and profile confirmation
      routes_bill.py                       # Bill extraction and bill computation
      routes_tariff.py                     # Rule selection and explanation
      routes_sim.py                        # Yield, Reality, Impact
      routes_forecast.py                   # Forecast and cleaning advice
      routes_plans.py                      # Plan preview, create, approve, reject, alerts, Inject_Cloud
      routes_chat.py                       # Streaming chat and feedback
      routes_assumptions.py                # Assumptions listing
      routes_events.py                     # Scheduler tick handler
  tests/
    unit/                                  # Example and edge-case tests per module
    property/                              # Hypothesis properties 1–25
    integration/                           # Bedrock and external API tests (marked, opt-in)
    golden/                                # Hand-calculated bills and Reality snapshots
data/
  sites/jaipur_home/site.json              # Location, default Site_Profile
  sites/jaipur_home/weather_2024.json      # Hourly GHI, DNI, DHI, temperature, wind, precipitation
  sites/jaipur_home/airq_2024.json         # Hourly PM2.5, PM10, dust
  sites/ajmer_school/...                   # Same three files
  tariffs/rerc.json                        # Tariff_Book
  assumptions.yaml                         # Assumption_Register
  guides/*.md                              # Guide_Library with front matter (title, source_url)
  bills/*.pdf                              # Four synthetic bills
scripts/
  fetch_site_data.py                       # Download and cache a year of site data
  make_bills.py                            # Generate synthetic bills
  smoke.sh                                 # Deployed smoke test
evals/
  advisor_golden.yaml                      # Advisor_Eval_Set (30 questions)
  run_evals.py                             # Scoring runner
frontend/
  package.json, vite.config.ts, tailwind.config.ts, tsconfig.json
  src/
    main.tsx, App.tsx                      # Router and layout shell
    api/client.ts                          # Typed fetch wrapper, retry, busy handling, SSE reader
    api/types.ts                           # Response types mirroring backend models
    state/SiteContext.tsx                  # Current site and profile
    components/Header.tsx                  # Nav and service status
    components/ErrorBanner.tsx             # Failure message with retry
    components/AssumptionLabel.tsx         # Assumption marker
    components/CitationChip.tsx            # Citation with verified badge
    components/Attribution.tsx             # Data source attribution
    components/charts/*.tsx                # Waterfall, MonthlyYield, PlanStack, JobTimeline, ForecastCurve
    components/advisor/*.tsx               # ChatDrawer, MessageList, Suggestions, PlanCard, WhatIfCard
    components/AlertsPanel.tsx             # Replan and penalty alerts
    pages/Onboard.tsx, Tariff.tsx, Reality.tsx, Tomorrow.tsx,
          Plan.tsx, Advisor.tsx, Impact.tsx, Assumptions.tsx
  tests/                                   # Vitest component tests
  e2e/                                     # Playwright flows
infra/
  template.yaml                            # SAM template for all AWS resources
```

## Components and Interfaces

### Component summary

| Component | Domain | Intent | Requirements | Key dependencies |
|---|---|---|---|---|
| SiteRegistry | Data | Demo_Sites, cached data, custom sites | 1.1–1.4, 2.3, 2.6 | data files, PlanStore table |
| WeatherClient | Data | Live forecast with fallback | 1.5, 1.6 | Open-Meteo, NASA POWER |
| TariffBook | Data | Load, validate, dump Tariff_Book | 3.4, 4.2 | rerc.json |
| AssumptionRegister | Data | Unverified inputs | 12.5, 12.7 | assumptions.yaml |
| RuleSelector | Engine | Deterministic rule selection | 3.1, 3.6 | TariffBook |
| BillingEngine | Engine | Itemised monthly bill | 4.1–4.9 | TariffBook |
| YieldSimulator | Engine | Clean and soiled hourly energy | 5.1–5.7 | pvlib |
| LoadProfileBuilder | Engine | Hourly load from monthly units | 6.5 | templates |
| RealityCheck | Engine | Naive vs real, impact | 6.1–6.4, 13.1, 13.2 | BillingEngine, YieldSimulator, LoadProfileBuilder |
| Planner | Engine | Day-ahead MILP | 7.5, 8.1–8.9, 9.1–9.6, 13.3 | BillingEngine (rates), ForecastEngine |
| ForecastEngine | Engine | Next-day PV and cleaning advice | 7.1–7.4 | YieldSimulator, WeatherClient |
| AdvisorTools | Engine | What_If, Usage_Insights, guide search, post-processing | 11.3–11.6, 11.8, 11.9 | RealityCheck, Planner, BillingEngine |
| NumberGuard | Engine | Check numbers in replies | 3.4, 12.2–12.4 | none |
| PlanStore | Plans | Plan lifecycle | 10.1–10.4 | DynamoDB or SQLite |
| Monitor | Plans | Hourly_Check, Inject_Cloud | 10.5, 10.6, 10.9, 10.10 | PlanStore, ForecastEngine, Planner |
| Notifier | Plans | Alerts and emails | 10.7, 10.8 | SNS, PlanStore table |
| BillAgent | Agents | Extract bill fields | 2.1, 2.5, 2.7, 2.9 | Bedrock |
| RulesAgent | Agents | Explain selected rules | 3.5 | RuleSelector, Bedrock |
| ForecastAgent | Agents | Forecast tools for the Advisor | 7.1–7.4, 11.2 | ForecastEngine |
| PlannerAgent | Agents | Planner tools for the Advisor | 11.2 | Planner |
| ActionAgent | Agents | Propose plans for the Advisor | 11.10 | PlanStore |
| Coordinator | Agents | Advisor orchestration, memory, guard loop | 11.1–11.10, 11.14, 11.17, 12.2–12.4 | all agents, AdvisorTools, NumberGuard, S3 |
| API | Interface | HTTP endpoints | all backend criteria, 14.6 | all of the above |
| Web_App | Interface | Pages and chat | 1.3, 1.4, 1.7, 1.8, 2.2, 2.4, 3.2, 3.3, 5.8, 6.6, 8.10, 9.7, 11.11–11.13, 11.15, 12.6, 12.7, 13.4, 14.1, 14.3–14.5, 14.7 | API |
| Infrastructure | Infra | AWS resources | 10.10, 14.2, 14.6 | AWS |
| EvalRunner | Validation | Score Advisor | 11.17 | Coordinator |
| SampleBills | Data | Synthetic bills | 2.8 | reportlab |

### Data layer

**SiteRegistry** (`core/data/sites.py`)

```python
class SiteRegistry:
    def list_sites(self) -> list[SiteSummary]: ...
    def get_profile(self, site_id: str) -> SiteProfile: ...          # raises SiteNotFound
    def get_year(self, site_id: str) -> SiteYear: ...                # hourly frame, Asia/Kolkata, 8784 rows
    def create_custom_site(self, profile: SiteProfile) -> str: ...   # returns "custom-<uuid>"
```

- A custom site stores the confirmed profile and a `data_site_id`: `jaipur_home` for JVVNL, `ajmer_school` for AVVNL (2.6).
- Only confirmed profiles are stored; calculation endpoints accept a `site_id`, never a raw profile (2.3).
- Custom profiles are kept in the plan table under `PK=SITE#<id>, SK=PROFILE`.

**WeatherClient** (`core/data/weather_client.py`)

```python
class WeatherClient:
    def next_day(self, lat: float, lon: float, day: date, timeout_s: float = 10.0) -> WeatherResult: ...
# WeatherResult.source: Literal["live", "stored"]; WeatherResult.notice: str | None
```

- Live mode requests Open-Meteo forecast (GHI, DNI, DHI, temperature, wind, precipitation) and air quality (PM2.5, PM10). Any HTTP error or timeout returns the stored-year slice for the same day with `source="stored"` (1.5, 1.6).

**TariffBook** (`core/data/tariff_book.py`)

```python
def load_tariff_book(path: Path) -> TariffBook: ...     # validates schema, unique rule ids, citation refs
def dump_tariff_book(book: TariffBook) -> str: ...      # canonical JSON
```

**AssumptionRegister** (`core/data/assumptions.py`)

```python
class AssumptionRegister:
    def get(self, key: str) -> Assumption: ...          # raises KeyError for unknown keys
    def all(self) -> list[Assumption]: ...
```

Initial keys, all `verified: false`: `tod_rules_2023` (solar hours ≥20% cheaper, peak ≥20% dearer for C&I and ≥10% for others, effective dates), `rerc_single_order`, `cleaning_cost_inr`, `cleaning_rain_threshold_mm`, `rain_accum_period_h`, `grid_emission_factor_t_per_mwh` (0.71), `naive_specific_yield_kwh_per_kwp` (1,642, which is 4.5 kWh/kWp/day), `average_rate_method` ("annual bill / annual units"), `battery_pack_cost_inr_per_kwh`, `battery_cycle_life`, `battery_round_trip_efficiency`, `pm_deposition_velocity`, `domestic_cd_default` (sanctioned kW treated as kVA), `default_power_factor_base`, `demand_interval_note` (hourly vs 15–30 minute metering), `pm_surya_ghar_subsidy`.

### Engines

**RuleSelector** (`core/billing/rules.py`)

```python
def select_rules(profile: SiteProfile, book: TariffBook) -> RuleSelection | NoMatch: ...
```

- Picks the single category whose `applies_when` conditions (DISCOM, category code, sanctioned-load range, Contract_Demand range) hold; then attaches every rule of that category whose own conditions hold (for example, ToD applies only above a load threshold) and the export rule for the profile's Metering_Type (3.1).
- `NoMatch.failed_fields` lists the profile fields that excluded every category (3.6).

**BillingEngine** (`core/billing/engine.py`)

```python
@dataclass(frozen=True)
class TariffVariant:
    tod_enabled: bool = True
    export_mode: Literal["actual", "ideal_net"] = "actual"

def compute_bill(
    rules: RuleSelection, profile: SiteProfile, month: YearMonth,
    hourly_import_kwh: Sequence[float], hourly_export_kwh: Sequence[float],
    variant: TariffVariant = TariffVariant(),
) -> Bill: ...

def slab_charge(slabs: Sequence[Slab], units: float) -> float: ...
def marginal_rate(rules: RuleSelection, month_to_date_units: float, hour: int) -> float: ...
def export_rate(rules: RuleSelection, hour: int) -> float: ...
```

Computation order for `compute_bill`:
1. **Fixed charge** per kW, kVA or connection as the rule states.
2. **Billed units.** Under net metering, billed units = max(Σimport − Σcredited export, 0); under gross metering and net billing, billed units = Σimport.
3. **Energy charge** = `slab_charge(slabs, billed_units)`, telescopic: Σ over slabs of `rate × clamp(units − from, 0, to − from)` (4.3, 4.7).
4. **ToD adjustment** (when `tod_enabled` and a ToD rule is selected): Σ over windows of `adjustment × in-window import units`, where adjustment is a percentage of the applicable energy rate or an absolute ₹/kWh, as the rule states (4.4). Under net metering the in-window units are scaled by billed units ÷ Σimport so that netted units are not adjusted twice.
5. **Demand charge** on `max(recorded max demand, billing floor % × Contract_Demand)`.
6. **Excess-demand penalty** when `max_demand > Contract_Demand × (1 + tolerance)`: `excess_kva × rate × multiplier` (4.5).
7. **Export credit.** Credited export = `min(Σexport, Export_Cap for the month)`. Net metering credits it as an offset in step 2 (line item shows the units and their value at the marginal slab rate); gross metering and net billing credit `credited export × export rate` (4.6). `ideal_net` ignores the cap and netting limit and is used only by the Reality waterfall.
8. **Electricity duty** and other charges per their rules.

Every `BillLine` carries `rule_id` and `citation` (4.2). `Bill.total` is computed as the sum of line amounts (4.9). The function is pure (4.8).

**YieldSimulator** (`core/pv/yield_sim.py`, `core/pv/soiling.py`)

```python
def clean_ac_energy(year: SiteYear, pv: PVSystem) -> pd.Series: ...      # kWh per hour
def soiling_ratio(year: SiteYear, pv: PVSystem, cleaning_hours: Sequence[datetime],
                  threshold_mm: float, accum_period_h: int) -> pd.Series: ...
def simulate(year: SiteYear, pv: PVSystem, cleaning_hours: Sequence[datetime]) -> YieldResult: ...
```

- `clean_ac_energy`: solar position → `get_total_irradiance` (isotropic or Hay-Davies) for the plane of array → cell temperature (Faiman model) → `pvwatts_dc` → `pvwatts_losses` for system losses → `inverter.pvwatts` (5.1, 5.2).
- `soiling_ratio`: converts PM from μg/m³ to g/m³ (× 1e-6), calls `pvlib.soiling.hsu` on segments split at each Cleaning_Event, so the ratio restarts at 1 at every cleaning hour (5.3–5.5). Rain resets come from the HSU model's cleaning threshold.
- Soiled energy = clean energy × Soiling_Ratio, so soiled ≤ clean (5.7). Ratios are clipped to [0.6563, 1] as a final guard (5.6).

**LoadProfileBuilder** (`core/loadprofile/builder.py`)

```python
def build_hourly_load(profile: SiteProfile, year: SiteYear) -> pd.Series: ...
```

- For each month: base shape from the category template (domestic or institutional, weekday and weekend) plus Deferrable_Jobs at their usual start hours, then the base part is scaled so the month total equals billed units exactly. If jobs alone exceed the billed units, the builder raises `ProfileInconsistent` naming the month (6.5).

**RealityCheck** (`core/reality/waterfall.py`, `core/reality/impact.py`)

```python
def reality(site_id: str) -> RealityResult: ...
def impact(site_id: str, plan: Plan | None) -> ImpactResult: ...
```

Waterfall levels (6.1–6.4), with `r_avg = annual bill without solar ÷ annual units`:
- `N0` = kWp × naive specific yield × r_avg (Naive_Estimate).
- `N1` = annual clean simulated energy × r_avg.
- `N2` = annual soiled simulated energy × r_avg.
- `N3` = savings with `TariffVariant(tod_enabled=False, export_mode="ideal_net")`.
- `N4` = savings with `TariffVariant(tod_enabled=True, export_mode="ideal_net")`.
- `N5` = Real_Savings with the actual tariff.
- Factors: losses `N0−N1`, soiling `N1−N2`, slab position `N2−N3`, ToD `N3−N4`, export rules `N4−N5`. They telescope to `N0−N5` exactly; amounts are rounded only for display.

Savings at each billing level = Σ months (bill with no PV − bill with soiled PV), with PV-only operation and jobs at usual times. Impact (13.1, 13.2): on-site solar = Σ min(PV, load); exported = Σ export; CO₂ avoided = (annual import without PV − annual import with PV) MWh × emission factor. Shifted energy (13.3) = Σ job energy inside solar-hour ToD windows in the plan − same for the Baseline_Schedule.

**Planner** (`core/optimizer/milp.py`, `core/optimizer/baseline.py`)

```python
def plan_day(inp: PlanInput) -> PlanResult | Infeasible: ...
def baseline(inp: PlanInput) -> BaselineResult: ...
def brute_force(inp: PlanInput) -> float: ...          # test reference, no battery, small instances
```

`PlanInput`: site id, date, 24 hourly PV kWh (default: Forecast_Agent next-day result, 7.5), 24 hourly base load kWh, jobs, battery or none, Contract_Demand kVA, base power factor, hourly import rates, hourly export rates, Export_Cap per hour, initial SoC, fixed jobs (for replans), first hour (0 for day-ahead, current hour + 1 for replans).

Hourly import rate = `marginal_rate(month_to_date_units, h)` including ToD. This is a daily approximation; monthly bills are always computed by the BillingEngine.

Formulation over hours `h ∈ H`:
- Variables: `imp_h, exp_h, ch_h, dis_h, soc_h, cur_h ≥ 0`; binaries `start_{j,s}` for each feasible start `s` of job `j`; `bat_mode_h` (1 = charging); `grid_mode_h` (1 = importing).
- Job placement: `Σ_s start_{j,s} = 1`; feasible starts satisfy `window_start ≤ s` and `s + duration ≤ window_end` (8.1, 8.2). `on_{j,h} = Σ_{s ≤ h < s+d} start_{j,s}`.
- Balance: `pv_h + imp_h + dis_h = base_h + Σ_j kW_j·on_{j,h} + exp_h + ch_h + cur_h` (8.4).
- Reactive power: `Q_h = base_h·tan(acos(pf_base)) + Σ_j kW_j·tan(acos(pf_j))·on_{j,h}`.
- Contract demand: `imp_h + Q_h ≤ CD` (8.3). Reported apparent power is `sqrt(imp_h² + Q_h²)`.
- Grid: `imp_h ≤ M·grid_mode_h`, `exp_h ≤ M·(1 − grid_mode_h)`, `exp_h ≤ Export_Cap_h` (9.6).
- Battery (9.1–9.3): `ch_h ≤ P_max·bat_mode_h`, `dis_h ≤ P_max·(1 − bat_mode_h)`, `soc_{h+1} = soc_h + η_c·ch_h − dis_h/η_d`, `soc_min ≤ soc_h ≤ soc_max`, `soc_end ≥ soc_start`. Without a battery all battery variables are fixed at 0.
- Objective (8.5): minimise `Σ_h (imp_h·r_imp_h − exp_h·r_exp_h + w·dis_h)` with `w = pack_cost ÷ (cycle_life × usable_kWh)` (9.4). With `w > max(r_imp, r_exp)` any discharge strictly raises cost, so the optimum discharges nothing (9.5).
- Solver: HiGHS with a 8-second time limit and 0.1% MIP gap; CBC if highspy is missing (8.9).
- Infeasible (8.8): re-solve with a slack `σ ≥ 0` on the contract-demand rows minimising `σ`; return `Infeasible(min_contract_demand_kva = CD + σ*)`.
- `PlanResult` includes hourly arrays, job starts, `plan_cost`, `baseline_cost` (8.6), apparent power per hour, shifted energy (13.3) and solver status.

**ForecastEngine** (`core/forecast/tomorrow.py`, `core/forecast/cleaning.py`)

```python
def tomorrow(site_id: str, today: date) -> ForecastResult: ...
def cleaning_advice(daily_clean_kwh: Sequence[float], daily_soiled_kwh_if_not_cleaned: Callable[[int], Sequence[float]],
                    value_per_kwh: float, cleaning_cost: float) -> CleaningAdvice: ...
```

- `tomorrow` carries the Soiling_Ratio from the stored year up to `today` (using the profile's last cleaning date) and applies it to next-day clean energy (7.1). Source is live or stored (1.5–1.7).
- `cleaning_advice`: for each candidate day `d ∈ {1..7}`, recovered energy = Σ over days `d..d+13` of (energy if cleaned on `d` − energy if not cleaned); value = recovered × `value_per_kwh`, where `value_per_kwh` = Real_Savings ÷ annual soiled PV energy. Recommend the earliest `d` with value > Cleaning_Cost (7.2, 7.3); otherwise return `no_cleaning=True` with the maximum value (7.4).

**AdvisorTools** (`core/advisor/*`)

```python
def what_if(site_id: str, changes: WhatIfChanges) -> WhatIfResult: ...    # pure: copies profile, never writes
def usage_insights(site_id: str) -> UsageInsights: ...
def search_guides(query: str, k: int = 3) -> list[GuideHit]: ...           # each hit has title, excerpt, source_url
def add_required_notes(reply: str, topics: set[Topic], has_savings: bool) -> str: ...
```

- `WhatIfChanges`: optional `pv_kwp`, `battery_kwh`, `shift_jobs` (job id → start hour), `metering_type`, `cleaning_every_days`. `WhatIfResult` reports Δ annual cost, Δ annual grid import and Δ peak apparent power (11.4). The function receives copies and has no store dependency (11.5).
- `usage_insights` returns monthly units, peak-window share, slab reached per month and shiftable jobs with ₹ potential from `what_if` (11.3).
- `add_required_notes` appends the installer/DISCOM note when the reply or its tools touch roof work, wiring, inverter or cleaning (11.8), and the estimate disclaimer when a ₹ amount appears (11.9). This runs deterministically after the model reply.

**NumberGuard** (`core/guard/numbers.py`)

```python
def extract_numbers(text: str) -> list[Decimal]: ...      # handles ₹, commas, Indian grouping, %, units, ranges
def allowed_numbers(tool_results: Sequence[JsonValue], user_message: str) -> AllowedSet: ...
def check(reply: str, allowed: AllowedSet) -> GuardResult: ...   # ok or list of offending numbers
```

- The allowed set holds every number in tool results (with rounding variants at 0, 1 and 2 decimals, thousands, and fractions × 100 for percentages), numbers in the user message, integers 0–24 (clock hours), 1–31 (days) and years 2020–2030 (12.2). A reply number passes when it matches an allowed value within 0.5% relative tolerance.

### Plans

**PlanStore** (`core/plans/store.py`)

```python
class PlanStore(Protocol):
    def create_proposed(self, plan: PlanDraft) -> Plan: ...                     # state = Proposed (10.1)
    def approve(self, plan_id: str) -> Plan: ...                                # Proposed → Approved; old Approved → Superseded (10.2)
    def reject(self, plan_id: str) -> Plan: ...                                 # Proposed → Rejected (10.3)
    def approved_for(self, site_id: str, day: date) -> Plan | None: ...
    def list_for(self, site_id: str, day: date) -> list[Plan]: ...
    def add_alert(self, alert: Alert) -> None: ...
    def list_alerts(self, site_id: str) -> list[Alert]: ...
    def put_override(self, ov: ForecastOverride) -> None: ...
    def overrides_for(self, site_id: str, day: date) -> list[ForecastOverride]: ...
    def record_feedback(self, fb: Feedback) -> None: ...
```

- `approve` is the only method that can produce an Approved plan (10.4). In DynamoDB it uses a transaction: update the new plan with condition `state = Proposed`, update the old Approved plan to Superseded, and write the pointer `SK=APPROVED#<date>` with a condition on its previous value. Approving a non-Proposed plan raises `InvalidTransition`.

**Monitor** (`core/plans/monitor.py`)

```python
def hourly_check(site_id: str, now: datetime) -> CheckOutcome: ...
def inject_cloud(site_id: str, hours: list[int], fraction: float, now: datetime) -> CheckOutcome: ...
def run_all(now: datetime) -> list[CheckOutcome]: ...       # every site with an Approved plan today (10.10)
```

- `deviation = |Σ forecast_h − Σ plan_pv_h| ÷ Σ plan_pv_h` over hours after `now`; if `Σ plan_pv_h = 0` the deviation is 0. A replan proposal is created when `deviation > 0.15` (10.5), with started jobs fixed and initial SoC taken from the plan.
- Projected apparent power uses the Approved plan's schedule against the new forecast (import recomputed hour by hour with the same dispatch). A warning is issued for each remaining hour where it exceeds `0.9 × CD` (10.6).
- `inject_cloud` validates `0 < fraction ≤ 1` and hours in 0–23, stores a ForecastOverride and calls `hourly_check` immediately (10.9).
- The "current day" in stored-data mode is the configured `DEMO_DATE`, with the clock hour taken from Asia/Kolkata time.

**Notifier** (`core/plans/notifier.py`)

```python
def notify(alert: Alert) -> None: ...                 # store alert, publish to SNS (10.7)
def notify_plan_approved(plan: Plan) -> None: ...     # job start times to SNS (10.8)
```

SNS failures are logged and the alert remains in the store, so the alerts panel still shows it.

### Agents

All agents use `agents/model.py`:

```python
def bedrock_model(temperature: float = 0.2) -> BedrockModel: ...     # model id and region from Settings
def llm_available() -> bool: ...                                     # cached 60 s probe
```

| Agent | Tools | Output | Requirements |
|---|---|---|---|
| BillAgent | none (vision input: PDF document block or image block) | `BillExtraction` via Strands structured output; `discom = "UNKNOWN"` triggers rejection | 2.1, 2.5, 2.9 |
| RulesAgent | `get_selected_rules(site_id)` | Plain-language explanation, passed through NumberGuard against the rule values | 3.4, 3.5 |
| ForecastAgent | `forecast_tomorrow(site_id)`, `cleaning_advice(site_id)` | Text plus tool results | 7.1–7.4 |
| PlannerAgent | `plan_preview(site_id, overrides)`, `baseline(site_id)` | Text plus tool results | 11.2 |
| ActionAgent | `propose_plan(site_id, job_starts)`, `list_alerts(site_id)` | Creates Proposed plans only; has no approve tool | 10.4, 11.10 |
| Coordinator | the five agents above as tools, plus `what_if`, `usage_insights`, `search_guides` | Streamed reply, cards, tool trace | 11.1–11.10, 11.14 |

- The BillAgent receives bytes in memory; nothing is written to disk or S3 (2.7). File type is checked by magic bytes and size before the model call (2.5).
- The Coordinator's system prompt defines scope (11.1), routing by question type, refusal with a suggested question for off-topic input (11.7), and instructs it to quote numbers only from tools.
- **Tool trace.** A Strands hook records every tool result during the turn. The trace feeds NumberGuard and produces cards (plan card when `propose_plan` ran, what-if card, citation chips, guide sources for 11.6).
- **Guard loop** (12.3, 12.4): after the streamed reply finishes, NumberGuard checks it. On failure the Coordinator asks the model once to rewrite using only tool numbers and sends a `replace` event. If the rewrite also fails, it sends a `replace` event with a templated summary built from the tool trace.
- **Memory** (11.14): `S3SessionManager` keyed by `session_id`.
- Specialist agents are created with `callback_handler=None` so only the Coordinator streams output.

### API

All responses are JSON unless noted. Errors use `{"error": {"code": str, "message": str, "fields": dict[str, str] | null}}`.

| Method and path | Request | Response | Requirements |
|---|---|---|---|
| GET /health | none | `{status}` | 14.3 |
| GET /status | none | `{api: true, llm_available: bool}` | 14.4 |
| GET /sites | none | `SiteSummary[]` | 1.1 |
| GET /sites/{id} | none | `SiteProfile` | 1.3 |
| POST /sites | `SiteProfileInput, data_site_id` | `{site_id}` or 422 with field reasons | 2.3, 2.4, 2.6 |
| PUT /sites/{id}/profile | `SiteProfileInput` | `SiteProfile` | 1.4 |
| POST /bill/extract | multipart file | `BillExtraction` or 415/413/422 | 2.1, 2.5, 2.7 |
| POST /bill/compute | `{site_id, month, hourly_import, hourly_export}` | `Bill` | 4.1–4.9 |
| GET /tariff/rules?site_id | none | `RuleSelection` or `NoMatch` | 3.1–3.3, 3.6 |
| POST /tariff/explain | `{site_id}` | `{text}` | 3.5 |
| GET /sim/yield?site_id | none | `YieldSummary` (monthly clean, soiled) | 5.1, 5.8 |
| GET /reality?site_id | none | `RealityResult` | 6.1–6.6 |
| GET /impact?site_id | none | `ImpactResult` | 13.1–13.4 |
| GET /forecast?site_id | none | `ForecastResult` | 7.1–7.4, 1.5–1.7 |
| POST /plan/preview | `{site_id, date, overrides}` | `PlanResult` or `Infeasible`; nothing stored | 8.x, 9.x, 9.7 |
| POST /plans | `{site_id, date}` | `Plan` (Proposed) | 10.1 |
| GET /plans?site_id&date | none | `Plan[]` | 10.2 |
| POST /plans/{id}/approve | none | `Plan` | 10.2, 10.8 |
| POST /plans/{id}/reject | none | `Plan` | 10.3 |
| GET /alerts?site_id | none | `Alert[]` | 10.7 |
| POST /demo/inject-cloud | `{site_id, hours, fraction}` | `CheckOutcome` | 10.9 |
| POST /events | `{source: "solarsense.tick", secret}` | `CheckOutcome[]` | 10.10 |
| POST /chat | `{session_id, site_id, page, message}` | `text/event-stream` with events `delta`, `card`, `replace`, `done`, `error` | 11.x, 12.2–12.4 |
| POST /chat/feedback | `{session_id, message_id, rating}` | 204 | 11.16 |
| GET /assumptions | none | `{assumptions: Assumption[], unverified_rules: RuleRef[]}` | 12.5, 12.7 |

### Web_App

Summary-only components (presentational, no new boundaries):
- **Header**: nav for the eight pages (14.1) and a status dot from `/health` and `/status` (14.3, 14.4).
- **Onboard**: site picker (1.1, 1.3), bill upload, confirmation form with client-side validation mirroring the API rules (2.2, 2.4), PV, battery and job editor (1.4).
- **Tariff**: bill line items and rule table with CitationChip and Verified or Unverified badges (3.2, 3.3); AI explanation panel that hides when the model is unavailable (14.4).
- **Reality**: Waterfall chart with factor explanations (6.6), monthly clean vs soiled bars (5.8), Attribution (1.8).
- **Tomorrow**: forecast curve, cleaning advice card, stored-data notice (1.7).
- **Plan**: PlanStack chart with the Contract_Demand line and JobTimeline (8.10), battery pack cost slider and Metering_Type toggle calling `/plan/preview` (9.7), Create plan, AlertsPanel, Inject_Cloud control.
- **Advisor**: full page and ChatDrawer on every other page with page and site context (11.12), SSE rendering of `delta` events (11.13), `replace` handling, Suggestions per page (11.15), PlanCard with Approve and Reject calling the plan endpoints (11.11), WhatIfCard, thumbs feedback (11.16).
- **Impact**: annual figures, shifted energy, emission factor with AssumptionLabel (13.4, 12.6).
- **Assumptions**: table from `/assumptions` (12.7).
- **ErrorBanner**: failure text and Retry for any failed request (14.5); a busy variant for HTTP 429 (14.7).

```typescript
interface BasePageProps { siteId: string }
type ApiResult<T> = { ok: true; data: T } | { ok: false; kind: "busy" | "error"; message: string }
type ChatEvent =
  | { type: "delta"; text: string }
  | { type: "card"; card: PlanCardData | WhatIfCardData | CitationCardData | GuideSourceData }
  | { type: "replace"; text: string }
  | { type: "done"; messageId: string }
  | { type: "error"; message: string }
```

## Data Models

### Domain types (`core/models.py`)

```python
class Citation(BaseModel):
    document: str; clause: str; page: int | None; quote: str; verified: bool; url: str | None

class Slab(BaseModel):
    from_units: float; to_units: float | None; rate_inr_per_kwh: float

class ToDWindow(BaseModel):
    label: Literal["peak", "solar", "normal"]; start_hour: int; end_hour: int   # end exclusive, may wrap midnight
    adjustment_kind: Literal["percent", "absolute"]; adjustment: float          # negative = rebate

class DemandRule(BaseModel):
    rate_inr_per_kva: float; billing_floor_pct: float; excess_tolerance_pct: float; excess_multiplier: float

class ExportRule(BaseModel):
    metering_type: Literal["net", "gross", "net_billing"]
    export_rate_inr_per_kwh: float; cap_kind: Literal["pct_of_sanctioned", "kwh_per_month", "none"]; cap_value: float

class TariffRule(BaseModel):
    rule_id: str; kind: Literal["fixed", "energy", "tod", "demand", "export", "duty", "other"]
    applies_when: Conditions; body: FixedCharge | list[Slab] | list[ToDWindow] | DemandRule | ExportRule | Duty | OtherCharge
    citation: Citation

class TariffCategory(BaseModel):
    code: str; name: str; discoms: list[Literal["JVVNL", "AVVNL"]]; applies_when: Conditions; rules: list[TariffRule]

class TariffBook(BaseModel):
    version: str; order: Citation; categories: list[TariffCategory]

class Job(BaseModel):
    job_id: str; name: str; kw: float; duration_h: int; window_start: int; window_end: int
    usual_start: int; power_factor: float = 1.0

class Battery(BaseModel):
    usable_kwh: float; max_power_kw: float; soc_min_kwh: float; soc_max_kwh: float
    eta_charge: float; eta_discharge: float; pack_cost_inr: float; cycle_life: int; initial_soc_kwh: float

class PVSystem(BaseModel):
    kwp: float; tilt_deg: float; azimuth_deg: float; system_loss_pct: float; last_cleaned: date | None

class SiteProfile(BaseModel):
    site_id: str; data_site_id: str; discom: Literal["JVVNL", "AVVNL"]; category: str
    sanctioned_kw: PositiveFloat; contract_demand_kva: PositiveFloat
    metering_type: Literal["net", "gross", "net_billing"]
    monthly_units: conlist(NonNegativeFloat, min_length=12, max_length=12)
    recorded_max_demand_kva: NonNegativeFloat; pv: PVSystem; battery: Battery | None; jobs: list[Job]
    base_power_factor: float; notification_email: EmailStr | None; confirmed: bool
```

Validation rules (2.4), applied by Pydantic on the API and mirrored in the form:
- Required: DISCOM, category, sanctioned load, 12 monthly units, Metering_Type. Contract_Demand is required for non-domestic categories; for domestic it defaults to the sanctioned load (`domestic_cd_default`, an assumption).
- Positive sanctioned load and Contract_Demand; jobs need `0 ≤ window_start < window_end ≤ 24`, `duration_h ≤ window_end − window_start`, `0 < power_factor ≤ 1`.
- Battery: `soc_min ≤ initial ≤ soc_max ≤ usable`, efficiencies in (0, 1].

```python
class BillLine(BaseModel):
    kind: Literal["fixed", "energy", "tod", "demand", "excess_demand", "export_credit", "duty", "other"]
    description: str; quantity: float; unit: str; amount_inr: float; rule_id: str; citation: Citation

class Bill(BaseModel):
    month: YearMonth; lines: list[BillLine]; total_inr: float; billed_units: float

class Plan(BaseModel):
    plan_id: str; site_id: str; day: date; version: int
    state: Literal["Proposed", "Approved", "Rejected", "Superseded"]
    origin: Literal["planner", "replan", "advisor"]; created_at: datetime; reason: str
    job_starts: dict[str, int]; hourly: PlanHourly; plan_cost_inr: float; baseline_cost_inr: float
    supersedes: str | None

class Alert(BaseModel):
    alert_id: str; site_id: str; kind: Literal["replan", "penalty_warning", "plan_approved"]
    message: str; hour: int | None; projected_kva: float | None; plan_id: str | None; created_at: datetime

class Assumption(BaseModel):
    key: str; value: float | str | dict; unit: str | None; description: str; verified: bool; check_source: str
```

### Storage

DynamoDB table `solarsense` (on-demand):

| PK | SK | Item |
|---|---|---|
| `SITE#<site_id>` | `PROFILE` | Custom SiteProfile |
| `SITE#<site_id>` | `PLAN#<date>#<version>` | Plan |
| `SITE#<site_id>` | `APPROVED#<date>` | Pointer to the Approved plan id |
| `SITE#<site_id>` | `ALERT#<iso_ts>#<id>` | Alert |
| `SITE#<site_id>` | `OVERRIDE#<date>#<iso_ts>` | ForecastOverride |
| `SESSION#<session_id>` | `FEEDBACK#<message_id>` | Feedback |
| `ACTIVE#<date>` | `SITE#<site_id>` | Index of sites with an Approved plan (for 10.10) |

S3: `sessions` bucket for Advisor memory (30-day lifecycle); `web` bucket for the static site. No bill bucket exists.

Cached site files: JSON with `time` (ISO, Asia/Kolkata) and one array per variable; air-quality data (3-hourly in the CAMS global domain) is linearly interpolated to hourly when fetched.

## Error Handling

| Situation | Behaviour | Requirements |
|---|---|---|
| Live weather fails or exceeds 10 s | Stored data, `source="stored"`, notice in UI | 1.6, 1.7 |
| Bill wrong type, too large, unknown DISCOM | 415, 413 or 422 with reason; profile unchanged | 2.5 |
| Profile validation fails | 422 with `fields` map; form highlights each field | 2.4 |
| No tariff category matches | `NoMatch` with failed fields | 3.6 |
| Load profile cannot match units | 422 `ProfileInconsistent` naming the month | 6.5 |
| Planner infeasible | `Infeasible` with minimum Contract_Demand | 8.8 |
| Solver time limit hit | Best feasible solution with `status="time_limit"`; if none, 503 with retry | 8.9 |
| Invalid plan transition | 409 `InvalidTransition` | 10.2–10.4 |
| Concurrent approvals | DynamoDB transaction condition fails → 409; client refreshes | 10.2 |
| SNS publish fails | Logged; alert still stored and shown | 10.7 |
| `/events` with wrong secret | 403 | 10.10 |
| Bedrock unavailable or throttled | `llm_available=false`; agent endpoints return 503 `llm_unavailable`; deterministic pages unaffected | 14.4 |
| NumberGuard failure | One rewrite, then templated summary | 12.3, 12.4 |
| Lambda throttled | HTTP 429 from the Function URL; Web_App busy banner with retry | 14.6, 14.7 |
| Any other request failure | ErrorBanner names the failed action with Retry | 14.5 |

Logging is structured JSON to CloudWatch with request id, site id, endpoint, solver status and tool names. Bill contents and chat text are not logged.

## Security

- No credentials in code. Bedrock, DynamoDB, S3 and SNS access comes from the Lambda execution role, scoped to the specific table, buckets, topic and model inference profile.
- The Function URL allows CORS only from the CloudFront domain. Reserved concurrency (10) caps Bedrock spend.
- `/events` requires a shared secret stored as a SAM parameter with `NoEcho`, passed in the Scheduler payload.
- All inputs are validated by Pydantic; uploads are checked by magic bytes and size before use; bills are never persisted.
- Synthetic bills contain only made-up names and numbers.

## Correctness Properties

All tests in this section use **Hypothesis** with `max_examples=100` per property (`deadline=None` for optimiser properties). Each property maps to one test in `backend/tests/property/`. Generators produce small, valid domain objects: slab tables with increasing boundaries, 24-hour series, 1–4 jobs with windows inside the day, optional batteries with consistent bounds.

### Property 1: Telescopic slab charge is correct and monotonic

*For any* valid slab table and any units `u1 ≤ u2`, `slab_charge(u)` equals the reference sum of `rate × units within each slab`, and `slab_charge(u1) ≤ slab_charge(u2)`.

**Validates: Requirements 4.3, 4.7**

### Property 2: Bill integrity

*For any* valid rule selection, profile and month of hourly import and export, every bill line has a citation that exists in the Tariff_Book, `total_inr` equals the sum of line amounts, and two calls with the same input return equal bills.

**Validates: Requirements 4.2, 4.8, 4.9**

### Property 3: ToD adjustment counts only in-window units

*For any* month of hourly import and any ToD windows, the ToD adjustment equals the sum over windows of the adjustment applied to units imported in that window, and moving import between two hours of the same window class leaves the ToD adjustment unchanged.

**Validates: Requirements 4.4**

### Property 4: Excess-demand penalty appears exactly when demand exceeds tolerance

*For any* Contract_Demand, tolerance and recorded maximum demand, the bill contains an excess-demand penalty line if and only if maximum demand > Contract_Demand × (1 + tolerance).

**Validates: Requirements 4.5**

### Property 5: Export credit follows Metering_Type and never exceeds the cap

*For any* month of hourly export and any export rule, credited export units are at most the monthly Export_Cap, and the credit equals the formula for the profile's Metering_Type.

**Validates: Requirements 4.6**

### Property 6: Tariff_Book round trip

*For any* valid TariffBook, `load(dump(book)) == book`.

**Validates: Requirements 3.4, 4.2**

### Property 7: Rule selection is sound and complete

*For any* generated profile and Tariff_Book, every selected rule's conditions hold for the profile, and every rule of the matched category whose conditions hold is selected; when no category matches, `NoMatch.failed_fields` is non-empty.

**Validates: Requirements 3.1**

### Property 8: Profile validation names exactly the invalid fields

*For any* profile input with a generated set of defects (missing required field, non-positive load or Contract_Demand, fewer than 12 months), validation fails and the reported fields equal the defective fields; inputs without defects pass.

**Validates: Requirements 2.4**

### Property 9: Soiling ratio bounds and soiled energy ordering

*For any* hourly PM2.5, PM10, rainfall and tilt series, every Soiling_Ratio lies in [0.6563, 1] and soiled energy ≤ clean energy in every hour.

**Validates: Requirements 5.6, 5.7**

### Property 10: Soiling resets on rain and cleaning

*For any* series and any set of Cleaning_Event hours, the Soiling_Ratio equals 1 at every cleaning hour and at every hour where accumulated rain reaches the Cleaning_Rain_Threshold.

**Validates: Requirements 5.4, 5.5**

### Property 11: Waterfall factors telescope to the gap

*For any* six levels produced by the Reality_Check on generated inputs, the five factor amounts sum to Naive_Estimate − Real_Savings within ₹1.

**Validates: Requirements 6.4**

### Property 12: Load profile matches billed units

*For any* 12 monthly unit values and job set where jobs fit within each month's units, each month's hourly load sums to the billed units within 1%.

**Validates: Requirements 6.5**

### Property 13: Cleaning advice matches the reference rule

*For any* generated daily energy series, value per kWh and Cleaning_Cost, the advice recommends the earliest of days 1–7 whose 14-day recovered value exceeds the cost, or reports no cleaning with the maximum value when none does.

**Validates: Requirements 7.2, 7.3, 7.4**

### Property 14: Every job runs once, fully, inside its window

*For any* feasible plan input, each job has exactly one start hour, runs for its full duration and lies inside its window.

**Validates: Requirements 8.1, 8.2**

### Property 15: Contract demand is never exceeded

*For any* feasible plan input, `sqrt(imp_h² + Q_h²) ≤ Contract_Demand` in every hour.

**Validates: Requirements 8.3**

### Property 16: Hourly energy balance

*For any* plan input with a returned plan, supply equals demand in every hour within 1e-6 kWh.

**Validates: Requirements 8.4**

### Property 17: Optimal on small instances

*For any* plan input with up to 3 jobs, windows up to 6 hours and no battery, the plan cost equals the brute-force minimum within 0.1%.

**Validates: Requirements 8.5**

### Property 18: Plan never costs more than a feasible baseline

*For any* plan input whose Baseline_Schedule respects Contract_Demand, plan cost ≤ Baseline_Cost.

**Validates: Requirements 8.7**

### Property 19: Battery stays in bounds and never charges and discharges together

*For any* plan input with a battery, `soc_min ≤ soc_h ≤ soc_max` and `min(ch_h, dis_h) = 0` in every hour.

**Validates: Requirements 9.2, 9.3**

### Property 20: Uneconomic battery is not discharged

*For any* plan input with a battery whose wear cost per kWh is greater than the highest import rate and the highest export rate, total discharge is 0.

**Validates: Requirements 9.5**

### Property 21: Export stays under the cap

*For any* plan input, `exp_h ≤ Export_Cap_h` in every hour.

**Validates: Requirements 9.6**

### Property 22: Plan lifecycle invariants

*For any* sequence of create, approve, reject, replan and Advisor-propose operations (Hypothesis stateful test), new plans start as Proposed, at most one plan per site and date is Approved, rejecting leaves the Approved plan unchanged, and the Approved plan changes only on an approve operation.

**Validates: Requirements 10.1, 10.2, 10.3, 10.4**

### Property 23: Replan and warning triggers match thresholds

*For any* Approved plan, forecast series and current hour, a replan proposal is created if and only if deviation > 15%, and a warning is issued for exactly the remaining hours whose projected apparent power exceeds 90% of Contract_Demand.

**Validates: Requirements 10.5, 10.6**

### Property 24: What_If has no side effects

*For any* site and generated `WhatIfChanges`, the stored profiles and plans are identical before and after `what_if`.

**Validates: Requirements 11.5**

### Property 25: Number_Guard soundness

*For any* generated tool results and a reply built only from their numbers (with allowed rounding and formatting), the guard passes; inserting any number outside the allowed set and tolerance makes it fail and report that number.

**Validates: Requirements 12.2, 3.4**

## Testing Strategy

**Property tests** (Hypothesis, 100 examples each): Properties 1–25 above, one test file per engine.

**Example and golden tests** (pytest):
- Billing: hand-calculated bills for a domestic slab boundary, a ToD peak and solar-hour mix, an excess-demand penalty, an export over the cap under each Metering_Type (4.1).
- Data: each cached file has 8784 hourly rows and all variables (1.2); `fetch_site_data` fallback path with a failing Open-Meteo stub.
- Yield: annual specific yield for each Demo_Site within the band in the Assumption_Register; hotter hour yields less at equal irradiance (5.1–5.3).
- Reality: naive formula (6.1), factor order (6.3), golden snapshot per Demo_Site (6.2), impact and CO₂ formula (13.1, 13.2), shifted energy (13.3).
- Planner: response has plan and baseline cost (8.6); infeasible instance returns a minimum CD that makes it feasible when re-solved (8.8); wear-cost formula (9.4); battery arrays present (9.1); forecast used by default (7.5).
- Plans: Inject_Cloud on a demo plan creates a replan and a warning (10.9); `/events` rejects a wrong secret.
- Advisor tools: `search_guides` returns sources (11.6); `usage_insights` example; notes added (11.8, 11.9).
- Guard loop with a mocked model: one rewrite (12.3), templated fallback (12.4).
- API: unconfirmed profile is rejected (2.3); DISCOM attaches to the right data site (2.6); bill bytes are not written (2.7, filesystem and boto3 stubs); assumptions endpoint lists every unverified key (12.5, 12.7); feedback stored (11.16).

**Integration tests** (pytest marker `integration`, opt-in, need AWS credentials):
- BillAgent on the four synthetic bills: every key field correct (2.1, 2.9).
- RulesAgent explanation passes NumberGuard (3.5).
- Coordinator routing per question type with the real model (11.2–11.4), session memory across two calls (11.14), Advisor proposal creates a Proposed plan (11.10).
- Notifier publishes to a test SNS topic (10.7, 10.8).
- Live weather path (1.5).
- Planner benchmark: 10 jobs plus battery solved in under 10 seconds on the Lambda memory size (8.9).

**Advisor evaluation** (11.1, 11.7–11.9, 11.17): `evals/advisor_golden.yaml` holds 30 questions across scheduling, usage, planning, general, sustainability and off-topic. Each case lists the site, expected tools, and checks (must refuse, must include safety note, must include disclaimer, numbers pass NumberGuard). `run_evals.py` uses strands-agents-evals with deterministic evaluators and reports the pass rate; the target is ≥ 90%.

**Frontend tests** (Vitest and Testing Library): Header status (14.3), ErrorBanner retry and busy variant (14.5, 14.7), confirmation form validation and empty unread fields (2.2, 2.4), profile editor defaults (1.4), CitationChip badges (3.2, 3.3), Attribution and stored-data notice (1.7, 1.8), charts render with fixtures (5.8, 6.6, 8.10), Plan slider and toggle call preview (9.7), chat SSE rendering with `delta` and `replace` (11.13), PlanCard buttons call approve and reject (11.11), drawer context and suggestions (11.12, 11.15), AssumptionLabel (12.6), Impact and Assumptions pages (12.7, 13.4).

**End-to-end** (Playwright, against local and deployed stacks): Onboard → Tariff → Reality → Tomorrow → Plan → Create plan → Approve → Inject_Cloud → replan alert → Approve replan → Advisor (scheduling question, why-is-my-bill-high, battery what-if, cleaning tip with source, approve a plan from chat). Also: site loads within 3 seconds (1.3), all eight pages reachable (14.1), and a run with `LLM_DISABLED=true` where deterministic pages still work (14.4).

**Smoke tests** (`scripts/smoke.sh` after deploy): HTTPS `/health` (14.2), Scheduler rule exists and is enabled (10.10), reserved concurrency set (14.6), both Demo_Sites listed (1.1), four sample bills present (2.8).

## Requirements Traceability

| Requirement | Components | Interfaces | Flows / Tests |
|---|---|---|---|
| 1.1–1.4 | SiteRegistry, Web_App Onboard | GET /sites, GET/PUT /sites/{id} | E2E, smoke |
| 1.5–1.7 | WeatherClient, ForecastEngine, Web_App Tomorrow | GET /forecast | integration, unit, Vitest |
| 1.8 | Web_App Attribution | none | Vitest |
| 2.1, 2.5, 2.7, 2.9 | BillAgent | POST /bill/extract | integration, unit |
| 2.2, 2.4 | Web_App Onboard, SiteProfile validation | POST /sites | Property 8, Vitest |
| 2.3, 2.6 | SiteRegistry | POST /sites | unit |
| 2.8 | SampleBills | none | smoke |
| 3.1, 3.6 | RuleSelector | GET /tariff/rules | Property 7, unit |
| 3.2, 3.3 | Web_App Tariff | none | Vitest |
| 3.4 | TariffBook, NumberGuard, RulesAgent | none | Properties 6, 25 |
| 3.5 | RulesAgent | POST /tariff/explain | integration |
| 4.1–4.9 | BillingEngine | POST /bill/compute | Properties 1–5, golden bills |
| 5.1–5.7 | YieldSimulator | GET /sim/yield | Properties 9, 10, unit |
| 5.8 | Web_App Reality | none | Vitest |
| 6.1–6.4 | RealityCheck | GET /reality | Property 11, golden |
| 6.5 | LoadProfileBuilder | none | Property 12 |
| 6.6 | Web_App Reality | none | Vitest |
| 7.1–7.4 | ForecastEngine, ForecastAgent | GET /forecast | Property 13, unit |
| 7.5 | Planner | POST /plan/preview | unit |
| 8.1–8.9 | Planner | POST /plan/preview, POST /plans | Properties 14–18, benchmark |
| 8.10 | Web_App Plan | none | Vitest |
| 9.1–9.6 | Planner | POST /plan/preview | Properties 19–21, unit |
| 9.7 | Web_App Plan | POST /plan/preview | Vitest |
| 10.1–10.4 | PlanStore | /plans endpoints | Property 22 |
| 10.5, 10.6, 10.9 | Monitor | POST /demo/inject-cloud | Property 23, unit |
| 10.7, 10.8 | Notifier | GET /alerts | integration |
| 10.10 | Monitor, Infrastructure | POST /events | smoke, unit |
| 11.1, 11.7–11.9, 11.17 | Coordinator, AdvisorTools, EvalRunner | POST /chat | eval set |
| 11.2–11.4, 11.14 | Coordinator, ForecastAgent, PlannerAgent, AdvisorTools | POST /chat | integration |
| 11.5 | AdvisorTools | none | Property 24 |
| 11.6 | AdvisorTools | none | unit |
| 11.10 | ActionAgent | POST /chat | integration |
| 11.11–11.13, 11.15 | Web_App Advisor | POST /chat | Vitest, E2E |
| 11.16 | PlanStore | POST /chat/feedback | unit |
| 12.1 | All engines, NumberGuard | none | design rule, Property 25 |
| 12.2–12.4 | NumberGuard, Coordinator | POST /chat | Property 25, unit |
| 12.5, 12.7 | AssumptionRegister, Web_App Assumptions | GET /assumptions | unit, Vitest |
| 12.6 | Web_App AssumptionLabel | none | Vitest |
| 13.1, 13.2 | RealityCheck | GET /impact | unit |
| 13.3 | Planner | POST /plan/preview | unit |
| 13.4 | Web_App Impact | none | Vitest |
| 14.1, 14.3–14.5, 14.7 | Web_App | GET /health, GET /status | Vitest, E2E |
| 14.2, 14.6 | Infrastructure | none | smoke |

## Risks and Open Questions

- **Tariff values.** RERC order values for JVVNL and AVVNL are not yet verified; every rule starts `verified: false` until the team checks it against the order PDF.
- **Demand interval.** DISCOM meters record demand over 15–30 minute intervals while the Planner uses hourly averages. Short peaks inside an hour can exceed the plan's figure. This is recorded as `demand_interval_note`.
- **Conservative kVA bound.** `P + Q ≤ CD` can reject schedules that would truly fit. Demo Contract_Demand values are chosen with headroom; the reported figure uses the exact value.
- **Streaming on Lambda.** Response streaming relies on Lambda Web Adapter in `response_stream` mode. If it misbehaves, `/chat` falls back to a single JSON response and the UI renders it at once.
- **Strands API names.** Hook and structured-output method names vary by Strands release; the team pins the version and adapts `coordinator.py` and `bill_agent.py`.
- **Air-quality resolution.** CAMS global data is about 45 km and 3-hourly, so PM values are regional, not rooftop-level.
- **Bedrock model access** must be enabled in the chosen account and region before integration tests and deployment.

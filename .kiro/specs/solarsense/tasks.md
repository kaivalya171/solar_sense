# Implementation Plan: SolarSense

## Overview

The backend is Python 3.12 (FastAPI, pvlib, PuLP with HiGHS, Strands Agents on Amazon Bedrock) and the frontend is TypeScript (React, Vite, Tailwind CSS, Recharts). Work runs foundation first, then the deterministic engines (billing, yield, reality, planner, forecast, plans), then the agents and the Advisor, then integration and end-to-end validation. Tasks marked `(P)` can run alongside their peers once their `_Depends:_` tasks are done, which lets a team of 3–4 work in parallel. Property tests use Hypothesis with 100 examples each and map one-to-one to the design's Correctness Properties.

## Tasks

- [x] 1. Foundation: project scaffolding, shared models and infrastructure
- [x] 1.1 Set up the backend project and health endpoints
  - Create the uv-managed backend project with FastAPI, Pydantic v2, pytest, Hypothesis (profile with 100 examples) and ruff
  - Add the app factory, environment-based settings (model id, region, table, buckets, live-data flag, LLM-disabled flag, demo date, events secret) and the shared error envelope
  - Add the health endpoint and a status endpoint that reports API and language-model availability (model probe stubbed until task 11.1)
  - Done when the test suite runs green with a passing health and status test and ruff reports no issues
  - _Requirements: 14.3_

- [x] 1.2 Define shared domain models and the Assumption_Register
  - Implement the domain types from the design (Citation, Slab, ToDWindow, DemandRule, ExportRule, TariffRule, Job, Battery, PVSystem, SiteProfile, BillLine, Bill, Plan, Alert, Assumption) with the profile validation rules, including the domestic Contract_Demand default
  - Create the Assumption_Register file with every unverified key listed in the design, each with value, unit, description, verified flag and source to check
  - Add the register loader and the assumptions endpoint returning all entries
  - Done when the assumptions endpoint lists every register key with `verified: false` and invalid profiles fail validation with per-field reasons
  - _Requirements: 2.4, 12.5, 12.7_

- [x] 1.3 Set up the frontend shell
  - Create the Vite, React, strict TypeScript, Tailwind CSS, Recharts and React Router project with Vitest and Testing Library
  - Build the layout with a header that links to the eight pages (Onboard, Tariff, Reality, Tomorrow, Plan, Advisor, Impact, Assumptions) and shows service reachability from the health and status endpoints
  - Add the typed API client with retry, busy (HTTP 429) handling and an SSE event reader, the shared response types, the current-site context and the error banner with Retry and a busy variant
  - Done when Vitest confirms the header status dot, all eight routes rendering, and the error banner showing Retry on failure and a busy message on 429
  - _Requirements: 14.1, 14.3, 14.5, 14.7_

- [x] 1.4 (P) Author the container build and AWS infrastructure template
  - Write the Lambda container Dockerfile with the Lambda Web Adapter extension in response-stream mode and pass-through of non-HTTP events to the events path
  - Write the SAM template: Lambda with Function URL (response streaming, CORS limited to the CloudFront domain, reserved concurrency 10), DynamoDB table, sessions bucket with 30-day expiry, web bucket behind CloudFront with origin access control, SNS topic with an email subscription parameter, hourly EventBridge Scheduler rule with the events secret as a NoEcho parameter, and least-privilege IAM for Bedrock, the table, buckets and topic
  - Add Makefile targets for dev, test, build, deploy and smoke, and the smoke-test script
  - Before any deployment, confirm the AWS account and region with the user
  - Done when template validation passes and the container image builds locally
  - Status: template passes cfn-lint; the local image build is not verified yet because Docker is not installed. Build the image before starting 13.3
  - _Boundary: Infrastructure_
  - _Requirements: 10.10, 14.2, 14.6_

- [x]* 1.5 (P) Write property test for profile validation
  - **Property 8: Profile validation names exactly the invalid fields**
  - **Validates: Requirements 2.4**
  - _Boundary: SiteProfile validation_

- [x] 2. Data layer: site data, sites, tariff book and live weather
- [x] 2.1 (P) Fetch and cache one year of data for both Demo_Sites
  - Write the fetch script for Jaipur and Ajmer: hourly GHI, DNI, DHI, temperature, wind and precipitation for 2024 from the Open-Meteo archive, PM2.5, PM10 and dust from the Open-Meteo air-quality API interpolated to hourly, Asia/Kolkata time, with NASA POWER as the irradiance fallback
  - Commit the cached files and each site's default profile (location, DISCOM, category, sanctioned load, Contract_Demand, Metering_Type, monthly units, PV system, battery for the Ajmer site, Deferrable_Jobs)
  - Done when each site has 8784 hourly rows for every variable and a test confirms no gaps
  - _Boundary: SiteRegistry data files_
  - _Requirements: 1.1, 1.2_

- [x] 2.2 Build the SiteRegistry and site endpoints
  - Implement listing, profile lookup, stored-year loading and custom-site creation that attaches JVVNL profiles to the Jaipur data and AVVNL profiles to the Ajmer data
  - Add endpoints to list sites, get a profile, update a profile and confirm a new profile; calculation endpoints accept only confirmed site ids
  - Done when tests show both Demo_Sites listed, DISCOM-to-data mapping correct, unconfirmed profiles rejected and validation errors returned per field
  - _Depends: 2.1_
  - _Requirements: 1.1, 1.3, 1.4, 2.3, 2.4, 2.6_

- [x] 2.3 (P) Create the Tariff_Book with citations
  - Implement the Tariff_Book schema, loader (unique rule ids, valid citation references) and canonical dumper
  - Write the Rajasthan tariff file with domestic and non-domestic categories for JVVNL and AVVNL: fixed charge, telescopic slabs, ToD windows, demand charge and excess-demand penalty, export rules for net, gross and net billing, and duty; every value gets a Citation, placeholders are marked `verified: false`
  - Extend the assumptions endpoint to list every unverified Tariff_Rule
  - Done when the tariff file loads, and the assumptions endpoint includes each unverified rule with its source to check
  - _Boundary: TariffBook_
  - _Requirements: 3.4, 4.2, 12.7_

- [x]* 2.4 Write property test for the Tariff_Book round trip
  - **Property 6: Tariff_Book round trip**
  - **Validates: Requirements 3.4, 4.2**
  - _Depends: 2.3_

- [x] 2.5 (P) Implement the live weather client with fallback
  - Request the next-day Open-Meteo forecast and air quality with a 10-second timeout; on any error or timeout return the stored-year slice for the same day marked as stored data
  - Done when tests with a stubbed failing and a stubbed slow server both return stored data with the stored-data flag set
  - _Boundary: WeatherClient_
  - _Requirements: 1.5, 1.6_

- [x] 3. Billing engine and rule selection
- [x] 3.1 Implement deterministic rule selection
  - Select the single matching category and every applicable rule for a profile's DISCOM, category, sanctioned load, Contract_Demand and Metering_Type; report the failing profile fields when nothing matches
  - Add the tariff rules endpoint returning the selection with citations
  - Done when tests cover six profiles (both DISCOMs, both categories, ToD above and below the load threshold) and an unmatched profile returns the failed fields
  - _Depends: 2.2, 2.3_
  - _Requirements: 3.1, 3.6_

- [x] 3.2 Implement monthly bill computation
  - Compute fixed charge, telescopic energy charge, ToD adjustment, demand charge, excess-demand penalty, export credit by Metering_Type with the Export_Cap, and duty, each line with its rule id and Citation, in the order stated in the design
  - Support the tariff variants used by the Reality waterfall (ToD off, ideal net export)
  - Done when golden hand-calculated bills pass for a slab boundary, a ToD peak and solar-hour mix, an excess-demand penalty, and an export above the cap under each Metering_Type
  - _Requirements: 4.1, 4.2, 4.3, 4.4, 4.5, 4.6, 4.7, 4.8, 4.9_

- [x] 3.3 Add marginal and export rate functions and the bill endpoint
  - Provide the marginal import rate for given month-to-date units and hour (including ToD) and the hourly export rate
  - Add the bill computation endpoint
  - Done when the endpoint returns itemised bills matching the golden cases and rate functions match hand-checked values at slab and window boundaries
  - _Requirements: 4.1_

- [x] 3.4 (P) Write property test for telescopic slabs
  - **Property 1: Telescopic slab charge is correct and monotonic**
  - **Validates: Requirements 4.3, 4.7**
  - _Boundary: BillingEngine tests_
  - _Depends: 3.2_

- [x]* 3.5 (P) Write property test for bill integrity
  - **Property 2: Bill integrity**
  - **Validates: Requirements 4.2, 4.8, 4.9**
  - _Boundary: BillingEngine tests_
  - _Depends: 3.2_

- [x]* 3.6 (P) Write property test for ToD adjustment
  - **Property 3: ToD adjustment counts only in-window units**
  - **Validates: Requirements 4.4**
  - _Boundary: BillingEngine tests_
  - _Depends: 3.2_

- [x]* 3.7 (P) Write property test for excess-demand penalty
  - **Property 4: Excess-demand penalty appears exactly when demand exceeds tolerance**
  - **Validates: Requirements 4.5**
  - _Boundary: BillingEngine tests_
  - _Depends: 3.2_

- [x]* 3.8 (P) Write property test for export credit
  - **Property 5: Export credit follows Metering_Type and never exceeds the cap**
  - **Validates: Requirements 4.6**
  - _Boundary: BillingEngine tests_
  - _Depends: 3.2_

- [x]* 3.9 (P) Write property test for rule selection
  - **Property 7: Rule selection is sound and complete**
  - **Validates: Requirements 3.1**
  - _Boundary: RuleSelector tests_
  - _Depends: 3.1_

- [x] 4. Solar yield with dust soiling
- [x] 4.1 (P) Compute clean hourly AC energy
  - Use solar position, plane-of-array transposition, cell temperature, PVWatts DC and system losses, and the PVWatts inverter model on the stored year
  - Done when each Demo_Site's annual specific yield falls inside the band recorded in the Assumption_Register and a hotter hour yields less than a cooler hour at equal irradiance
  - _Boundary: YieldSimulator_
  - _Depends: 2.1_
  - _Requirements: 5.1, 5.2_

- [x] 4.2 Add soiling with rain and cleaning resets and the yield endpoint
  - Convert PM from μg/m³ to g/m³, run the HSU model in segments split at each Cleaning_Event, apply the rain threshold from the Assumption_Register, clip ratios to [0.6563, 1] and produce soiled energy
  - Add the yield endpoint returning monthly clean and soiled energy
  - Done when unit tests confirm the unit conversion, a reset after heavy rain, a reset at a cleaning hour, and the endpoint returns 12 months of clean and soiled values per site
  - _Requirements: 5.3, 5.4, 5.5, 5.6, 5.7_

- [x]* 4.3 (P) Write property test for soiling bounds
  - **Property 9: Soiling ratio bounds and soiled energy ordering**
  - **Validates: Requirements 5.6, 5.7**
  - _Boundary: YieldSimulator tests_
  - _Depends: 4.2_

- [x]* 4.4 (P) Write property test for soiling resets
  - **Property 10: Soiling resets on rain and cleaning**
  - **Validates: Requirements 5.4, 5.5**
  - _Boundary: YieldSimulator tests_
  - _Depends: 4.2_

- [x] 5. Reality check and impact
- [x] 5.1 (P) Build hourly load profiles from billed units
  - Combine domestic and institutional appliance templates with Deferrable_Jobs at their usual start hours and scale each month's base load to the billed units; raise an error naming the month when jobs alone exceed the units
  - Done when both Demo_Site profiles reproduce every month's billed units within 1% and the inconsistent case names the month
  - _Boundary: LoadProfileBuilder_
  - _Depends: 2.2_
  - _Requirements: 6.5_

- [x]* 5.2 (P) Write property test for load profile matching
  - **Property 12: Load profile matches billed units**
  - **Validates: Requirements 6.5**
  - _Boundary: LoadProfileBuilder tests_
  - _Depends: 5.1_

- [x] 5.3 Compute the Naive_Estimate, Real_Savings and the five-factor waterfall
  - Compute the six levels (naive, clean simulated, soiled simulated, slab-only, slab with ToD, actual tariff) and the five factors in the fixed order, using the billing variants from task 3.2
  - Add the reality endpoint returning the levels, factors, explanations and monthly data
  - Done when a golden snapshot per Demo_Site matches and the factors sum to the gap within ₹1
  - _Depends: 3.2, 4.2, 5.1_
  - _Requirements: 6.1, 6.2, 6.3, 6.4_

- [x] 5.4 Compute annual impact figures
  - Compute annual on-site solar energy, exported energy and CO₂ avoided from the reduction in grid import and the emission factor in the Assumption_Register
  - Add the impact endpoint (the plan's shifted energy is added in task 8.1)
  - Done when unit tests confirm the CO₂ formula and the endpoint returns all three figures with the emission factor used
  - _Requirements: 13.1, 13.2_

- [x] 5.5 Write property test for the waterfall
  - **Property 11: Waterfall factors telescope to the gap**
  - **Validates: Requirements 6.4**
  - _Depends: 5.3_

- [x] 6. Day-ahead planner
- [x] 6.1 Build the MILP for deferrable jobs under contract demand
  - Model job start binaries inside windows, hourly energy balance with curtailment, reactive power from power factors, the linear apparent-power bound against Contract_Demand, grid import and export modes, and the import-cost-minus-export-value objective using the marginal and export rate functions
  - Compute the Baseline_Schedule and its cost, the shifted energy into solar-hour windows, and the brute-force reference for small instances
  - On infeasibility, re-solve with a contract-demand slack and return the smallest Contract_Demand that allows a plan
  - Done when unit tests show the Ajmer site's pump and laundry move into solar hours under the Contract_Demand line, the plan and baseline costs are reported, and an infeasible case returns a minimum Contract_Demand that solves when re-run
  - _Depends: 3.3_
  - _Requirements: 8.1, 8.2, 8.3, 8.4, 8.5, 8.6, 8.7, 8.8, 13.3_

- [x] 6.2 Add the battery, export cap and wear cost
  - Add charge, discharge and state-of-charge variables with efficiency, bounds, charge-or-discharge exclusivity and an end state of charge no lower than the start
  - Charge the Battery_Wear_Cost per kWh discharged from pack cost, cycle life and usable capacity, and limit hourly export to the Export_Cap
  - Done when unit tests show the battery cycles when peak prices exceed wear cost, stays idle when wear cost is higher, and returns hourly battery arrays
  - _Requirements: 9.1, 9.2, 9.3, 9.4, 9.5, 9.6_

- [x] 6.3 (P) Write property test for job placement
  - **Property 14: Every job runs once, fully, inside its window**
  - **Validates: Requirements 8.1, 8.2**
  - _Boundary: Planner tests_
  - _Depends: 6.1_

- [x] 6.4 (P) Write property test for the contract-demand limit
  - **Property 15: Contract demand is never exceeded**
  - **Validates: Requirements 8.3**
  - _Boundary: Planner tests_
  - _Depends: 6.1_

- [x] 6.5 (P) Write property test for energy balance
  - **Property 16: Hourly energy balance**
  - **Validates: Requirements 8.4**
  - _Boundary: Planner tests_
  - _Depends: 6.1_

- [x]* 6.6 (P) Write property test for optimality on small instances
  - **Property 17: Optimal on small instances**
  - **Validates: Requirements 8.5**
  - _Boundary: Planner tests_
  - _Depends: 6.1_

- [x]* 6.7 (P) Write property test for cost against baseline
  - **Property 18: Plan never costs more than a feasible baseline**
  - **Validates: Requirements 8.7**
  - _Boundary: Planner tests_
  - _Depends: 6.1_

- [x]* 6.8 (P) Write property test for battery bounds and exclusivity
  - **Property 19: Battery stays in bounds and never charges and discharges together**
  - **Validates: Requirements 9.2, 9.3**
  - _Boundary: Planner tests_
  - _Depends: 6.2_

- [x]* 6.9 (P) Write property test for uneconomic battery use
  - **Property 20: Uneconomic battery is not discharged**
  - **Validates: Requirements 9.5**
  - _Boundary: Planner tests_
  - _Depends: 6.2_

- [x]* 6.10 (P) Write property test for the export cap
  - **Property 21: Export stays under the cap**
  - **Validates: Requirements 9.6**
  - _Boundary: Planner tests_
  - _Depends: 6.2_

- [x] 7. Next-day forecast and cleaning advice
- [x] 7.1 Implement the forecast and cleaning advice
  - Carry the Soiling_Ratio from the stored year up to the demo date using the profile's last cleaning date and apply it to next-day clean energy, using live or stored weather from the weather client
  - Evaluate days 1–7 as cleaning candidates over a 14-day horizon with value per kWh equal to Real_Savings divided by annual soiled energy, and the Cleaning_Cost from the Assumption_Register
  - Add the forecast endpoint returning hourly energy, data source and cleaning advice
  - Done when unit tests show a recommended day with recovered energy, value and cost on a dusty dry-season date, a "cleaning does not pay" result with the largest value after rain, and the stored-data flag in live mode with a failing source
  - _Depends: 2.5, 4.2, 5.3_
  - _Requirements: 1.5, 1.6, 7.1, 7.2, 7.3, 7.4_

- [x]* 7.2 Write property test for cleaning advice
  - **Property 13: Cleaning advice matches the reference rule**
  - **Validates: Requirements 7.2, 7.3, 7.4**
  - _Depends: 7.1_

- [x] 8. Plans: preview, store, monitoring and notifications
- [x] 8.1 Add the plan preview endpoint
  - Build the plan input from the site profile, the Forecast_Agent's next-day energy (default), the load profile and the month-to-date units; accept battery pack cost and Metering_Type overrides; store nothing
  - Return the plan, Baseline_Cost and shifted energy, and add the shifted energy to the impact endpoint
  - Done when the endpoint returns a plan for both Demo_Sites using forecast energy by default, and a benchmark with 10 jobs plus a battery finishes in under 10 seconds
  - _Depends: 6.2, 7.1_
  - _Requirements: 7.5, 8.6, 8.9, 13.3_

- [x] 8.2 (P) Implement the plan store and lifecycle endpoints
  - Implement the store interface with SQLite and DynamoDB adapters: create Proposed plans, approve (supersede the previous Approved plan in one transaction), reject, list plans, alerts, forecast overrides, the active-site index and feedback records
  - Add endpoints to create, list, approve and reject plans; invalid transitions return 409
  - Done when adapter tests pass against SQLite and a local DynamoDB stub, and approving twice for the same site and date leaves exactly one Approved plan
  - _Boundary: PlanStore_
  - _Depends: 1.2, 2.2_
  - _Requirements: 10.1, 10.2, 10.3, 10.4, 11.16_

- [x] 8.3 Write property test for the plan lifecycle
  - **Property 22: Plan lifecycle invariants**
  - **Validates: Requirements 10.1, 10.2, 10.3, 10.4**
  - _Depends: 8.2_

- [x] 8.4 (P) Implement notifications and the alerts endpoint
  - Store each alert and publish it to the SNS topic; on plan approval publish the job start times; log SNS failures while keeping the stored alert
  - Add the alerts endpoint and call the approval notification from the approve endpoint
  - Done when tests with a stubbed SNS client show replan, warning and approval messages published, and a failing publish still leaves the alert listed
  - _Boundary: Notifier_
  - _Depends: 8.2_
  - _Requirements: 10.7, 10.8_

- [x] 8.5 Implement the Hourly_Check, Inject_Cloud and the scheduler handler
  - Compute deviation over the remaining hours and create a replan Proposed plan above 15% with started jobs fixed and the planned state of charge as the start; project apparent power for the Approved schedule and warn for each hour above 90% of Contract_Demand
  - Add the Inject_Cloud endpoint (validated hours and fraction, stored override, immediate check) and the events endpoint that checks the shared secret and runs the check for every site in the active index
  - Done when a demo test approves a plan, injects a cloud, and sees a replan proposal and a warning while the Approved plan stays unchanged, and a wrong secret returns 403
  - _Depends: 6.2, 7.1, 8.2, 8.4_
  - _Requirements: 10.5, 10.6, 10.9, 10.10_

- [x]* 8.6 Write property test for replan and warning triggers
  - **Property 23: Replan and warning triggers match thresholds**
  - **Validates: Requirements 10.5, 10.6**
  - _Depends: 8.5_

- [x] 9. Checkpoint - Ensure all deterministic core tests pass
  - Run the full backend unit, golden and property suites for tasks 1–8, ensure all tests pass, and ask the user if questions arise.

- [x] 10. Web_App pages for the deterministic core
- [x] 10.1 (P) Build the Onboard page
  - Add the site picker, the profile editor for PV, battery and Deferrable_Jobs prefilled with Demo_Site defaults, and the confirmation form with client-side validation matching the API rules (bill upload is wired in task 13.1)
  - Done when Vitest shows defaults prefilled, empty fields left empty, invalid fields named with reasons and confirmation blocked
  - _Boundary: Web_App Onboard_
  - _Depends: 1.3, 2.2_
  - _Requirements: 1.3, 1.4, 2.2, 2.4_

- [x] 10.2 (P) Build the Tariff and Reality pages
  - Tariff: itemised bill lines and the rule table with citation chips and Verified or Unverified badges
  - Reality: waterfall chart with one-line factor explanations, monthly clean versus soiled chart, data attribution and assumption labels on values that depend on unverified inputs
  - Done when Vitest with fixtures renders the badges, citations, waterfall, monthly chart, attribution and assumption labels
  - _Boundary: Web_App Tariff, Web_App Reality_
  - _Depends: 3.1, 3.3, 4.2, 5.3_
  - _Requirements: 1.8, 3.2, 3.3, 5.8, 6.6, 12.6_

- [x] 10.3 (P) Build the Impact and Assumptions pages
  - Impact: annual on-site, exported and CO₂ figures, the plan's shifted energy and the emission factor with its assumption label
  - Assumptions: table of every register entry and unverified Tariff_Rule with value, status and source to check
  - Done when Vitest with fixtures renders all figures and every unverified entry
  - _Boundary: Web_App Impact, Web_App Assumptions_
  - _Depends: 5.4, 2.3_
  - _Requirements: 12.6, 12.7, 13.4_

- [x] 10.4 Build the Tomorrow and Plan pages
  - Tomorrow: forecast curve, cleaning advice card and the stored-data notice
  - Plan: stacked chart of solar, base load, jobs and grid import with the Contract_Demand line, job timeline, battery pack cost slider and Metering_Type toggle that call the preview endpoint, Create plan, Approve and Reject, alerts panel and Inject_Cloud control
  - Done when Vitest shows the Contract_Demand line and timeline from fixtures, slider and toggle triggering a preview with updated cost difference, and alerts listed after a mocked Inject_Cloud
  - _Depends: 7.1, 8.1, 8.2, 8.4, 8.5_
  - _Requirements: 1.7, 8.10, 9.7, 10.7_

- [x] 11. Agents
- [x] 11.1 (P) Implement the Bedrock model factory and the Number_Guard
  - Create the model factory from settings and a cached availability probe (honouring the LLM-disabled flag) used by the status endpoint
  - Implement number extraction (₹, commas, Indian grouping, percentages, units, ranges), the allowed set from tool results, user message and clock and calendar values, and the check with 0.5% tolerance
  - Done when unit tests show replies built from tool numbers pass, an invented number fails with that number reported, and the status endpoint reports the model unavailable when disabled
  - _Boundary: NumberGuard, agents model factory_
  - _Depends: 1.1_
  - _Requirements: 12.1, 12.2, 14.4_

- [x] 11.2 Write property test for Number_Guard soundness
  - **Property 25: Number_Guard soundness**
  - **Validates: Requirements 12.2, 3.4**
  - _Depends: 11.1_

- [x] 11.3 (P) Generate the synthetic sample bills
  - Write the bill generator producing four PDFs that follow the JVVNL and AVVNL layouts (one domestic and one non-domestic per DISCOM) with made-up names and numbers, plus a JSON file of the expected field values
  - Done when the four PDFs and the expected-values file exist and a test confirms each PDF contains the expected values
  - _Boundary: SampleBills_
  - _Depends: 1.1_
  - _Requirements: 2.8_

- [x] 11.4 Implement the Bill_Agent and the bill extraction endpoint
  - Check type by magic bytes and size before any model call, send the bill as a document or image block with structured output, reject unknown DISCOMs, and keep the file in memory only
  - Add the extraction endpoint returning extracted fields with unread fields empty, or 415, 413 or 422 with the reason
  - Done when unit tests with a mocked model cover each rejection, a filesystem and storage stub shows no writes, and the marked integration test extracts every field correctly from all four sample bills
  - _Depends: 2.2, 11.1, 11.3_
  - _Requirements: 2.1, 2.5, 2.7, 2.9_

- [x] 11.5 (P) Implement the Rules_Agent explanation
  - Give the agent a tool returning the selected rules and pass its explanation through the Number_Guard against the rule values
  - Add the tariff explanation endpoint, returning 503 when the model is unavailable
  - Done when a mocked-model test shows an invented rate rejected and the marked integration test returns an explanation that passes the guard
  - _Boundary: RulesAgent_
  - _Depends: 3.1, 11.1_
  - _Requirements: 3.4, 3.5_

- [x] 11.6 Implement the Forecast, Planner and Action agent tools
  - Wrap the forecast and cleaning advice, plan preview and baseline, and plan proposal and alert listing as Strands tools and specialist agents with no console output
  - The Action agent can create Proposed plans but has no approve tool
  - Done when tests show each tool returns the engine result unchanged and an Action agent proposal appears as a Proposed plan while the Approved plan is unchanged
  - _Depends: 7.1, 8.1, 8.2, 11.1_
  - _Requirements: 7.1, 10.4, 11.10_

- [x] 12. Solar Advisor
- [x] 12.1 (P) Implement What_If and Usage_Insights
  - What_If copies the profile, applies PV size, battery size, shifted jobs, Metering_Type or cleaning frequency changes, and reports the change in annual cost, annual grid import and peak apparent power without touching the store
  - Usage_Insights reports monthly units, peak-window share, slab reached and shiftable jobs with their potential savings
  - Done when unit tests show a 5 kWh battery what-if for the Ajmer site with all three differences and a Jaipur usage breakdown for May
  - _Boundary: AdvisorTools what-if and usage_
  - _Depends: 5.3, 8.1_
  - _Requirements: 11.3, 11.4, 11.5_

- [x] 12.2 (P) Build the Guide_Library, guide search and required notes
  - Write 8–10 short guides (cleaning practice, net versus gross metering, battery care, inverter basics, appliance timing, safety, ToD basics, dust season) with title and source link
  - Implement BM25 guide search returning title, excerpt and source link, and the deterministic insertion of the installer or DISCOM note and the estimate disclaimer
  - Done when tests show a cleaning query returns the cleaning guide with its link, a reply about roof cleaning gets the safety note, and a reply with a ₹ amount gets the disclaimer
  - _Boundary: AdvisorTools guides and notes_
  - _Depends: 1.1_
  - _Requirements: 11.6, 11.8, 11.9_

- [x]* 12.3 Write property test for What_If side effects
  - **Property 24: What_If has no side effects**
  - **Validates: Requirements 11.5**
  - _Depends: 12.1_

- [x] 12.4 Implement the Advisor coordinator and chat endpoints
  - Build the coordinator with the specialist agents, What_If, Usage_Insights and guide search as tools, a scoped system prompt with off-topic refusal and suggested questions, and S3-backed session memory
  - Record tool results with a hook, run the Number_Guard after the reply (one rewrite, then a templated summary), apply the required notes, and emit cards for proposals, what-if results, citations and guide sources
  - Add the streaming chat endpoint with delta, card, replace, done and error events, and the feedback endpoint; return 503 when the model is unavailable
  - Done when mocked-model tests cover routing for each question type, one rewrite then templated fallback, session history across two calls, and a stored rating
  - _Depends: 11.1, 11.6, 12.1, 12.2_
  - _Requirements: 11.1, 11.2, 11.3, 11.4, 11.7, 11.10, 11.14, 11.16, 12.3, 12.4_

- [x] 12.5 Build the Advisor page and chat drawer
  - Add the full Advisor page and a drawer on every other page that sends the current page and site, renders delta events progressively and applies replace events, shows page-specific suggested questions, plan cards with Approve and Reject wired to the plan endpoints, what-if cards, guide source links and thumbs feedback
  - Done when Vitest with a mocked event stream shows progressive text, a replaced reply, a working plan card and a recorded rating
  - _Depends: 10.4, 12.4_
  - _Requirements: 11.11, 11.12, 11.13, 11.15, 11.16_

- [x] 12.6 Create the Advisor_Eval_Set and runner
  - Write 30 questions across scheduling, usage, planning, general, sustainability and off-topic, each with site, expected tools and checks for refusal, safety note, disclaimer and Number_Guard pass
  - Implement the runner with deterministic evaluators that reports the pass rate
  - Done when the runner scores at least 90% against the real model
  - _Depends: 12.4_
  - _Requirements: 11.1, 11.7, 11.8, 11.9, 11.17_

- [ ] 13. Integration and end-to-end validation
- [x] 13.1 Wire agent features into the pages and add model-unavailable fallbacks
  - Connect bill upload on the Onboard page to extraction, the confirmation form and site creation, so the confirmed site reloads Tariff and Reality
  - Show the Rules_Agent explanation on the Tariff page, and hide AI panels and the Advisor with an "AI unavailable" notice when the status endpoint reports the model down
  - Done when a component test uploads a sample AVVNL bill (mocked API), confirms it and sees the Ajmer data site selected, and pages still render deterministic content with the model disabled
  - _Depends: 10.1, 10.2, 11.4, 11.5, 12.5_
  - _Requirements: 2.1, 2.2, 2.6, 3.5, 14.4_

- [x] 13.2 Write the end-to-end test suite
  - Cover the full flow with Playwright: Onboard, Tariff, Reality, Tomorrow, Plan, Create plan, Approve, Inject_Cloud, replan alert, approve the replan, then Advisor questions (scheduling, why is my bill high, battery what-if, cleaning tip with source, approve a plan from chat)
  - Add a run with the model disabled checking deterministic pages, a check that a site loads within 3 seconds and that all eight pages are reachable
  - Done when the suite passes against the local stack
  - _Requirements: 1.3, 11.11, 11.13, 14.1, 14.4_

- [ ] 13.3 Validate the deployed stack
  - After the user confirms the AWS account and region, build and upload the Web_App, then run the smoke script (HTTPS health, scheduler rule enabled, reserved concurrency set, both Demo_Sites listed, sample bills present) and the Playwright suite against the public URL
  - Done when the smoke script and the Playwright suite both pass against the deployed URL
  - _Blocked: Docker, the SAM CLI, the AWS CLI and AWS credentials are not installed on the build machine; the user must also confirm the AWS account and region_
  - _Depends: 1.4, 13.2_
  - _Requirements: 1.1, 2.8, 10.10, 14.2, 14.6_

- [ ] 14. Final checkpoint - Ensure all tests pass
  - Run the backend, frontend, eval and end-to-end suites, ensure all tests pass, and ask the user if questions arise.

## Notes

- Tasks marked `*` are optional property tests that can be deferred after the MVP; the core properties for billing, the waterfall, the planner, the plan lifecycle and the Number_Guard stay required.
- Each property test maps to one design property and runs 100 Hypothesis examples.
- Integration tests that call Bedrock or live APIs are marked and opt-in; they need AWS credentials and Bedrock model access.
- No deployment happens without the user confirming the AWS account and region.

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1.1"] },
    { "id": 1, "tasks": ["1.2", "1.3"] },
    { "id": 2, "tasks": ["1.4", "1.5", "2.1", "2.3", "2.5", "11.1", "11.3", "12.2"] },
    { "id": 3, "tasks": ["2.2", "2.4", "4.1", "11.2"] },
    { "id": 4, "tasks": ["3.1", "4.2", "5.1", "8.2", "10.1", "11.4"] },
    { "id": 5, "tasks": ["3.2", "3.9", "4.3", "4.4", "5.2", "8.3", "8.4", "11.5"] },
    { "id": 6, "tasks": ["3.3", "3.4", "3.5", "3.6", "3.7", "3.8", "5.3"] },
    { "id": 7, "tasks": ["5.4", "5.5", "6.1", "7.1", "10.2"] },
    { "id": 8, "tasks": ["6.2", "6.3", "6.4", "6.5", "6.6", "6.7", "7.2", "10.3"] },
    { "id": 9, "tasks": ["6.8", "6.9", "6.10", "8.1", "8.5"] },
    { "id": 10, "tasks": ["8.6", "10.4", "11.6", "12.1"] },
    { "id": 11, "tasks": ["9", "12.3", "12.4"] },
    { "id": 12, "tasks": ["12.5", "12.6"] },
    { "id": 13, "tasks": ["13.1"] },
    { "id": 14, "tasks": ["13.2"] },
    { "id": 15, "tasks": ["13.3"] },
    { "id": 16, "tasks": ["14"] }
  ]
}
```

## Implementation Notes

- Local toolchain: uv is installed under `~/Library/Python/3.9/bin` (add it to PATH); uv manages Python 3.12. Docker, the SAM CLI and the AWS CLI are not installed yet, so the container image build (1.4) and deploy (13.3) are unverified until they are.
- PuLP 4.3 on this machine lists only HiGHS as available (no bundled CBC); the design's CBC fallback is not available locally.
- The SAM template passes `cfn-lint` (run with `uvx cfn-lint infra/template.yaml`).
- Plan preview (8.1) builds its input in `optimizer/inputs.py`; under gross metering all PV is sold, so the planner sees zero on-site solar. A shared `Services` object in `app/services.py` wires registry, weather, forecast and planner for the routes.
- PuLP 4 API: create variables with `prob.add_variable(name, lowBound=..., cat=...)`; `prob.solve()` returns stats with `.status` (`pulp.LpSolveStatus`) and `.has_solution`.
- HiGHS presolve returned a wrong "optimal" objective (18 instead of 17) on a small big-M instance found by Property 17; the Planner solves with `presolve="off"` and adds grid-mode binaries only when some export rate exceeds the import rate.
- Newer Chromium returns a Promise from `element.scrollIntoView()`; an effect written as `useEffect(() => el.scrollIntoView())` hands React a Promise as its cleanup and crashes on unmount. Use a block body.
- E2E runs `vite preview` of a build on port 5174 against a backend on 8001 with a fresh SQLite file, so it does not clash with a dev server on 5173. Point it at a deployment with `E2E_BASE_URL=https://... npx playwright test`.
- LLM_PROVIDER=gemini (key in git-ignored backend/.env) runs every agent on Gemini; Bedrock stays the default. Eval 12.6 scored 30/30 on gemini-3.5-flash-lite across two runs (the first 10 ran before a scheduling-routing prompt fix). Larger Gemini flash models were returning 503 high-demand errors, so flash-lite is the primary with gemini-3.1-flash-lite as fallback.
- Hosting changed by user choice to Render (API container + Postgres, `render.yaml`) and Vercel (web app, `frontend/vercel.json`); the hourly tick comes from GitHub Actions (`.github/workflows/hourly-check.yml`). `DATABASE_URL` selects the Postgres stores, which share code with SQLite and are tested against an embedded Postgres (pgserver). See DEPLOY.md. Measured API memory: about 200 MB, under Render free's 512 MB.

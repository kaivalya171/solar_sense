# Requirements Document

## Introduction

SolarSense is a rooftop solar and Time-of-Day (ToD) power planner for electricity consumers in Rajasthan, India, built as a prototype for the AWS Build with Kiro hackathon (problem statement 05, SDG 7 and SDG 13). It serves two user groups: domestic consumers (homes) and institutional consumers (schools, hostels, hospitals) served by JVVNL (Jaipur) and AVVNL (Ajmer).

Naive solar calculators multiply system size by a fixed yield and an average tariff rate. In Rajasthan this overstates savings, because it ignores telescopic consumption slabs, ToD peak and solar-hour pricing, desert dust soiling, export caps and reduced export rates, contract-demand penalties and battery wear. SolarSense reads the consumer's bill, applies the cited tariff rules, simulates real savings hour by hour, forecasts tomorrow's dusty solar output, schedules deferrable loads and the battery without crossing contract demand, and asks the user before any plan changes. A chat advisor answers scheduling, usage, planning and general questions about sustainable, cost-saving use of rooftop solar.

**In scope:**
- Two preloaded demo sites (a Jaipur home and an Ajmer institution) with one stored year of hourly weather and air-quality data.
- Synthetic bills that copy JVVNL and AVVNL layouts.
- Domestic and non-domestic tariff categories from the Rajasthan tariff order.
- Day-ahead planning of deferrable loads and a battery, plan approval, replanning and penalty warnings.
- The Solar Advisor chat.

**Out of scope:**
- Switching physical appliances on or off. SolarSense sends plans and alerts; people carry them out.
- Real consumer bills, user accounts and login.
- Agricultural tariffs and DISCOMs outside JVVNL and AVVNL.
- PV and battery sizing sweeps, subsidy calculation and Hindi replies (stretch goals, not part of this spec).
- Any guarantee that tariff values match the official order. Unverified values are labelled as assumptions.

## Glossary

- **SolarSense**: The complete system described in this document.
- **Web_App**: The browser user interface of SolarSense.
- **Bill_Agent**: The SolarSense component that reads an uploaded bill and extracts profile fields.
- **Rules_Agent**: The SolarSense component that selects the Tariff_Rules for a Site_Profile and explains them.
- **Billing_Engine**: The SolarSense component that computes an itemised monthly electricity bill.
- **Yield_Simulator**: The SolarSense component that computes hourly solar energy with and without soiling.
- **Load_Profile_Builder**: The SolarSense component that builds an hourly load profile from billed monthly units and appliance templates.
- **Reality_Check**: The SolarSense component that compares the Naive_Estimate with Real_Savings and computes impact figures.
- **Forecast_Agent**: The SolarSense component that forecasts next-day solar energy and gives cleaning advice.
- **Planner**: The SolarSense component that computes a day-ahead schedule for Deferrable_Jobs and the battery.
- **Action_Agent**: The SolarSense component that stores plans, handles approval, replans, issues warnings and sends notifications.
- **Advisor**: The SolarSense chat assistant that answers user questions using the other components.
- **Number_Guard**: The SolarSense check that every number in an agent reply comes from computed results.
- **DISCOM**: An electricity distribution company. In this spec: JVVNL (Jaipur Vidyut Vitran Nigam Ltd) or AVVNL (Ajmer Vidyut Vitran Nigam Ltd).
- **Demo_Site**: A preloaded site with a location, a stored data year and a default Site_Profile. The two Demo_Sites are a Jaipur home (JVVNL, domestic) and an Ajmer institution (AVVNL, non-domestic).
- **Site_Profile**: The confirmed description of a consumer: DISCOM, consumer category, sanctioned load (kW), Contract_Demand (kVA), Metering_Type, 12 months of billed units, recorded maximum demand, PV system, optional battery and Deferrable_Jobs.
- **Tariff_Book**: The stored, versioned set of Tariff_Rules for Rajasthan DISCOMs.
- **Tariff_Rule**: One tariff element (fixed charge, energy slab, ToD_Window, demand charge, excess-demand penalty, export rule or duty) with its value and Citation.
- **Citation**: The source of a Tariff_Rule: document title, clause, page and quoted text, plus a verified flag.
- **Telescopic_Slab**: A consumption block billed at its own rate, so that each unit is charged at the rate of the block it falls in.
- **ToD_Window**: A daily time window in which imported energy is charged at an adjusted rate (peak surcharge or solar-hour rebate).
- **Contract_Demand**: The maximum apparent power (kVA) a consumer has contracted to draw from the grid.
- **Metering_Type**: How exported energy is settled: net metering, gross metering or net billing.
- **Export_Cap**: The maximum energy or power a consumer is allowed to export to the grid, as defined by the Tariff_Rules.
- **Soiling_Ratio**: The fraction of light reaching the PV cells after dust losses, where 1 means no loss.
- **Cleaning_Rain_Threshold**: The rainfall within an accumulation period that washes the panels clean, taken from the Assumption_Register.
- **Cleaning_Event**: A user-scheduled or recommended panel cleaning at a given hour.
- **Cleaning_Cost**: The rupee cost of one panel cleaning, taken from the Assumption_Register.
- **Deferrable_Job**: A load whose start time can move: power (kW), run duration (hours), allowed time window, usual start hour and power factor. Examples: borewell pump, geyser, laundry.
- **Battery_Wear_Cost**: The rupee cost charged per kWh discharged from the battery to represent cycle degradation.
- **Baseline_Schedule**: The day's schedule in which every Deferrable_Job runs at its usual start hour and the battery is not used.
- **Baseline_Cost**: The day's electricity cost under the Baseline_Schedule.
- **Hourly_Check**: The Action_Agent's check, run every hour, that compares the latest forecast with the Approved Plan.
- **Inject_Cloud**: A demo control that lowers the forecast solar energy for chosen hours to simulate arriving clouds.
- **Naive_Estimate**: The annual savings a simple calculator would promise: PV size × naive specific yield × average tariff rate.
- **Real_Savings**: The annual bill without solar minus the annual bill with solar, both computed by the Billing_Engine from hourly data.
- **Plan**: A day-ahead schedule for one site and date, with a state of Proposed, Approved, Rejected or Superseded.
- **Assumption_Register**: The stored list of input values that are not yet verified against an official source, each with its value, unit and the source to check.
- **Guide_Library**: A curated set of short guides on solar practice, each with a source link.
- **What_If**: A simulation that re-runs savings and planning with changed inputs without changing any stored data.
- **Usage_Insights**: A breakdown of a site's consumption: monthly units, share of units in ToD peak hours, slab reached and loads that could shift with their potential savings.
- **Advisor_Eval_Set**: A fixed set of 30 test questions with expected behaviour, used to score the Advisor.

## Requirements

### Requirement 1: Demo sites and site data

**User Story:** As a demo presenter, I want two preloaded Rajasthan sites with a full year of weather and air-quality data, so that every feature works without depending on live services.

#### Acceptance Criteria

1. THE SolarSense SHALL provide two Demo_Sites: a Jaipur domestic home served by JVVNL and an Ajmer institution served by AVVNL.
2. THE SolarSense SHALL store, for each Demo_Site, one calendar year of hourly irradiance, air temperature, precipitation, wind speed, PM2.5 and PM10 values.
3. WHEN a user selects a Demo_Site, THE Web_App SHALL show that site's Site_Profile within 3 seconds.
4. THE Web_App SHALL let the user edit the PV size, tilt, azimuth, battery details and Deferrable_Jobs of a Site_Profile, prefilled with the Demo_Site defaults.
5. WHERE live data mode is enabled, THE Forecast_Agent SHALL use the external next-day weather and air-quality forecast instead of the stored year.
6. IF live data mode is enabled and the external data source fails or does not respond within 10 seconds, THEN THE Forecast_Agent SHALL use the stored data and mark its result as based on stored data.
7. WHEN a forecast result is marked as based on stored data while live data mode is enabled, THE Web_App SHALL show a notice that stored data is in use.
8. THE Web_App SHALL show attribution for each external weather and air-quality data source on every page that displays data from that source.

### Requirement 2: Bill reading

**User Story:** As a consumer, I want to upload my electricity bill and have its key fields filled in, so that I don't have to type them by hand.

#### Acceptance Criteria

1. WHEN a user uploads a bill file in PDF, PNG or JPEG format of at most 5 MB, THE Bill_Agent SHALL extract the DISCOM, consumer category, sanctioned load, Contract_Demand, Metering_Type, the last 12 months of billed units and the recorded maximum demand.
2. WHEN extraction completes, THE Web_App SHALL show the extracted fields in an editable confirmation form, leaving empty every field the Bill_Agent could not read.
3. THE SolarSense SHALL use a Site_Profile in calculations only after the user confirms it.
4. IF the user tries to confirm a form with a missing required field, a sanctioned load or Contract_Demand that is not positive, or fewer than 12 monthly unit values, THEN THE Web_App SHALL block confirmation and name each invalid field with the reason.
5. IF an uploaded file is not PDF, PNG or JPEG, is larger than 5 MB, or is not recognised as a JVVNL or AVVNL bill, THEN THE Bill_Agent SHALL reject the file, state the reason and leave the current Site_Profile unchanged.
6. WHEN the user confirms a Site_Profile extracted from a bill, THE SolarSense SHALL attach it to the stored data of the Demo_Site served by the same DISCOM.
7. THE SolarSense SHALL NOT retain an uploaded bill file after extraction finishes.
8. THE SolarSense SHALL include four synthetic sample bills that follow the JVVNL and AVVNL bill layouts and contain no real consumer data.
9. THE Bill_Agent SHALL extract every field listed in criterion 2.1 correctly from each of the four synthetic sample bills.

### Requirement 3: Tariff rule selection with citations

**User Story:** As a consumer, I want to see which tariff rules apply to me and where each came from, so that I can trust the bill calculation.

#### Acceptance Criteria

1. WHEN a Site_Profile is confirmed, THE Rules_Agent SHALL select the Tariff_Rules that apply to that profile's DISCOM, consumer category, sanctioned load, Contract_Demand and Metering_Type.
2. THE Web_App SHALL show each selected Tariff_Rule with its Citation.
3. THE Web_App SHALL show a Verified badge on each Tariff_Rule whose Citation is marked verified and an Unverified badge on every other Tariff_Rule.
4. THE Rules_Agent SHALL report only rates, slab boundaries, time windows and penalty values that exist in the Tariff_Book.
5. WHEN Tariff_Rules are selected, THE Rules_Agent SHALL produce a plain-language explanation of how those rules affect the consumer's bill.
6. IF no consumer category in the Tariff_Book matches the Site_Profile, THEN THE Rules_Agent SHALL report that no matching category exists and name the profile fields that prevented a match.

### Requirement 4: Bill computation

**User Story:** As a consumer, I want my monthly bill computed line by line from my hourly usage, so that savings estimates use the real tariff.

#### Acceptance Criteria

1. WHEN given one month of hourly grid import and export, a Site_Profile and its Tariff_Rules, THE Billing_Engine SHALL produce a bill with line items for fixed charge, energy charge, ToD adjustment, demand charge, excess-demand penalty, export credit and electricity duty.
2. THE Billing_Engine SHALL attach the Citation of the governing Tariff_Rule to every bill line item.
3. THE Billing_Engine SHALL compute the energy charge using Telescopic_Slabs, charging each unit at the rate of the slab it falls in.
4. WHILE a ToD_Window applies to the consumer category, THE Billing_Engine SHALL apply that window's rate adjustment to units imported during the window.
5. IF the billed maximum demand exceeds the Contract_Demand by more than the tolerance in the Tariff_Rules, THEN THE Billing_Engine SHALL add an excess-demand penalty line item.
6. THE Billing_Engine SHALL credit exported energy according to the Site_Profile's Metering_Type, using the export rate and the Export_Cap from the Tariff_Rules.
7. THE Billing_Engine SHALL produce an energy charge that never decreases when monthly imported units increase.
8. THE Billing_Engine SHALL produce identical bills for identical inputs.
9. THE Billing_Engine SHALL produce a bill total equal to the sum of its line items.

### Requirement 5: Solar yield with dust soiling

**User Story:** As a solar adopter in a dusty region, I want yield estimates that include dust losses, so that I don't overestimate generation.

#### Acceptance Criteria

1. WHEN given a Demo_Site and a PV system size, tilt and azimuth, THE Yield_Simulator SHALL compute hourly AC energy for the stored year both with and without soiling.
2. THE Yield_Simulator SHALL include cell temperature losses and system losses in the hourly AC energy.
3. THE Yield_Simulator SHALL compute an hourly Soiling_Ratio from PM2.5 and PM10 concentration, rainfall and panel tilt.
4. WHEN rainfall within an accumulation period reaches the Cleaning_Rain_Threshold, THE Yield_Simulator SHALL reset the Soiling_Ratio to 1.
5. WHEN a Cleaning_Event occurs, THE Yield_Simulator SHALL reset the Soiling_Ratio to 1 at that hour.
6. THE Yield_Simulator SHALL keep every Soiling_Ratio between 0.6563 and 1 inclusive.
7. THE Yield_Simulator SHALL produce soiled hourly energy that is never greater than the clean hourly energy for the same hour.
8. THE Web_App SHALL show monthly solar energy with and without soiling for the selected site.

### Requirement 6: Naive versus real savings

**User Story:** As a solar adopter, I want to see how far a simple calculator's promise is from my real savings and why, so that I make the decision with correct numbers.

#### Acceptance Criteria

1. THE Reality_Check SHALL compute the Naive_Estimate using the naive specific yield and the average tariff rate method from the Assumption_Register.
2. THE Reality_Check SHALL compute Real_Savings from the Billing_Engine's annual bills with and without solar.
3. THE Reality_Check SHALL split the difference between the Naive_Estimate and Real_Savings into five factors, applied in this order: system and temperature losses, soiling, slab position, ToD pricing, and export rules.
4. THE Reality_Check SHALL produce five factor amounts that sum to the Naive_Estimate minus Real_Savings to within ₹1.
5. WHEN building an hourly load profile from a Site_Profile, THE Load_Profile_Builder SHALL match each month's billed units to within 1%.
6. THE Web_App SHALL show the Naive_Estimate, each factor and Real_Savings as a waterfall chart with a one-line explanation of each factor.

### Requirement 7: Next-day forecast and cleaning advice

**User Story:** As a solar owner, I want tomorrow's solar output and advice on when to clean my panels, so that I plan my loads and spend on cleaning only when it pays.

#### Acceptance Criteria

1. WHEN a user opens the Tomorrow page for a site, THE Forecast_Agent SHALL produce hourly solar energy for the next day using the Soiling_Ratio carried forward from the current day.
2. THE Forecast_Agent SHALL evaluate each of the next 7 days as a candidate cleaning day by comparing the rupee value of energy recovered over the following 14 days with the Cleaning_Cost.
3. WHEN the rupee value of recovered energy for at least one candidate day exceeds the Cleaning_Cost, THE Forecast_Agent SHALL recommend the earliest such day and show the recovered energy, its rupee value and the Cleaning_Cost.
4. IF no candidate day's recovered-energy value exceeds the Cleaning_Cost, THEN THE Forecast_Agent SHALL report that cleaning does not pay this week and show the largest recovered-energy value found.
5. THE Planner SHALL use the Forecast_Agent's next-day solar energy as its default generation input.

### Requirement 8: Day-ahead load scheduling under contract demand

**User Story:** As an institution's energy manager, I want pumps, geysers and laundry scheduled to cut my bill without crossing my contract demand, so that I save money and avoid penalties.

#### Acceptance Criteria

1. WHEN a user requests a day-ahead plan, THE Planner SHALL assign a start hour to every Deferrable_Job in the Site_Profile.
2. THE Planner SHALL schedule each Deferrable_Job to run exactly once, for its full duration, inside its allowed window.
3. THE Planner SHALL keep the apparent power drawn from the grid at or below the Contract_Demand in every hour of the plan, accounting for each load's power factor.
4. THE Planner SHALL balance, in every hour, solar generation, grid import and battery discharge against load, grid export, battery charge and curtailment.
5. THE Planner SHALL choose the schedule that minimises the day's import cost minus export value plus Battery_Wear_Cost, using ToD rates and the marginal slab rate for the month-to-date units.
6. THE Planner SHALL report the plan cost and the Baseline_Cost.
7. WHEN the Baseline_Schedule keeps apparent power at or below the Contract_Demand in every hour, THE Planner SHALL produce a plan cost at or below the Baseline_Cost.
8. IF no schedule can keep apparent power at or below the Contract_Demand while meeting every job window, THEN THE Planner SHALL report that no feasible plan exists and show the smallest Contract_Demand that would allow a plan.
9. THE Planner SHALL return a plan within 10 seconds for a day with up to 10 Deferrable_Jobs.
10. THE Web_App SHALL show the plan as an hourly stacked chart of solar generation, base load, Deferrable_Jobs and grid import with the Contract_Demand drawn as a line, plus a timeline of each job's start and end time.

### Requirement 9: Battery and export trade-off

**User Story:** As a consumer with a battery, I want the plan to weigh battery wear against export value and peak prices, so that I don't wear out the battery for less than it saves.

#### Acceptance Criteria

1. WHERE the Site_Profile includes a battery, THE Planner SHALL schedule hourly battery charge and discharge.
2. WHERE the Site_Profile includes a battery, THE Planner SHALL keep the battery state of charge within its minimum and maximum limits in every hour.
3. WHERE the Site_Profile includes a battery, THE Planner SHALL NOT charge and discharge the battery in the same hour.
4. THE Planner SHALL charge a Battery_Wear_Cost for every kWh discharged, equal to the battery pack cost divided by the product of rated cycle life and usable capacity.
5. IF the Battery_Wear_Cost per kWh is greater than both the highest import rate and the highest export rate of the day, THEN THE Planner SHALL NOT discharge the battery.
6. THE Planner SHALL keep grid export at or below the Export_Cap in every hour.
7. WHEN the user changes the battery pack cost or the Metering_Type on the Plan page, THE Web_App SHALL show the recomputed battery schedule and the resulting change in plan cost.

### Requirement 10: Plan approval, replanning and penalty warnings

**User Story:** As a consumer, I want to approve every plan change and be warned before a penalty, so that SolarSense helps me without acting behind my back.

#### Acceptance Criteria

1. THE Action_Agent SHALL store every new Plan in the Proposed state.
2. WHEN a user approves a Proposed Plan, THE Action_Agent SHALL make it the Approved Plan for its site and date and mark any earlier Approved Plan for that site and date as Superseded.
3. WHEN a user rejects a Proposed Plan, THE Action_Agent SHALL mark it Rejected and keep the current Approved Plan unchanged.
4. THE Action_Agent SHALL change the Approved Plan only in response to a user approval.
5. WHEN the Hourly_Check finds that forecast solar energy for the remaining hours of the day differs from the Approved Plan's solar energy for those hours by more than 15%, THE Action_Agent SHALL create a new Proposed Plan for the remaining hours.
6. WHEN the Hourly_Check projects that the Approved Plan will draw more than 90% of the Contract_Demand in any remaining hour, THE Action_Agent SHALL issue a penalty warning naming the hour and the projected apparent power.
7. WHEN the Action_Agent creates a replan proposal or a penalty warning, THE Action_Agent SHALL show it in the Web_App alerts panel and send it to the site's notification email address.
8. WHEN a user approves a Plan, THE Action_Agent SHALL send the Plan's job start times to the site's notification email address.
9. WHEN the presenter uses Inject_Cloud with a chosen set of hours and reduction fraction, THE Action_Agent SHALL reduce the forecast solar energy for those hours by that fraction and run the Hourly_Check immediately.
10. THE Action_Agent SHALL run the Hourly_Check once every hour for every site that has an Approved Plan for the current date.

### Requirement 11: Solar Advisor chat

**User Story:** As a consumer, I want to ask questions about scheduling, usage, planning and sustainable use of my solar panels, so that I get specific advice for my site in plain language.

#### Acceptance Criteria

1. THE Advisor SHALL answer questions about load scheduling, electricity usage and bills, solar and battery planning, and sustainable, cost-saving use of rooftop solar.
2. WHEN a user asks a scheduling question, THE Advisor SHALL answer from the Planner's and Forecast_Agent's results for the current site.
3. WHEN a user asks why a bill or a month's usage is high, THE Advisor SHALL answer from the site's Usage_Insights.
4. WHEN a user asks a what-if question about PV size, battery size, shifted loads, Metering_Type or cleaning frequency, THE Advisor SHALL run a What_If simulation and report the change in annual cost, annual grid import and peak apparent power.
5. THE Advisor SHALL leave every stored Plan and Site_Profile unchanged when it runs a What_If simulation.
6. WHEN a user asks a general solar-practice question, THE Advisor SHALL answer from the Guide_Library and show the source link of each guide used.
7. IF a question is unrelated to solar energy, electricity use or electricity bills, THEN THE Advisor SHALL decline to answer and suggest a related question it can answer.
8. WHEN an answer covers rooftop work, electrical work, inverter servicing or panel cleaning, THE Advisor SHALL include a note to consult a qualified installer or the DISCOM.
9. WHEN an answer contains a savings figure, THE Advisor SHALL state that the figure is an estimate and not financial advice.
10. WHEN the Advisor proposes a schedule change, THE Advisor SHALL submit it to the Action_Agent as a Proposed Plan.
11. WHEN an Advisor reply contains a Proposed Plan, THE Web_App SHALL show a plan card with Approve and Reject buttons that use the Action_Agent approval flow.
12. THE Web_App SHALL offer the Advisor as a full page and as a drawer on every other page, passing the current page and site to the Advisor.
13. WHILE the Advisor is generating a reply, THE Web_App SHALL display the reply text progressively as it is produced.
14. THE Advisor SHALL use earlier messages of the same conversation session when answering.
15. THE Web_App SHALL show suggested questions that relate to the current page.
16. WHEN a user rates an Advisor reply up or down, THE SolarSense SHALL record the rating with the conversation session and message identifiers.
17. THE Advisor SHALL score at least 90% on the Advisor_Eval_Set.

### Requirement 12: Number integrity and assumptions

**User Story:** As a judge or consumer, I want every number to come from a calculation and every unverified input to be labelled, so that I can trust what SolarSense tells me.

#### Acceptance Criteria

1. THE SolarSense SHALL compute every tariff rate, energy amount, power value and rupee amount shown to the user with deterministic calculations and not with a language model.
2. WHEN an agent reply contains a number, THE Number_Guard SHALL check that the number appears in the tool results of that turn, in the user's message, or in the allowed set of clock hours and calendar dates.
3. IF an agent reply contains a number that fails the Number_Guard check, THEN THE Number_Guard SHALL request one regenerated reply.
4. IF a regenerated reply also contains a number that fails the Number_Guard check, THEN THE Number_Guard SHALL replace the reply with a templated summary of that turn's tool results.
5. THE SolarSense SHALL record every unverified input value in the Assumption_Register with its value, unit and the source to check.
6. WHEN a displayed value depends on an unverified Assumption_Register entry or an unverified Tariff_Rule, THE Web_App SHALL label that value as an assumption.
7. THE Web_App SHALL provide an Assumptions page listing every Assumption_Register entry and every unverified Tariff_Rule with its value, verification status and source to check.

### Requirement 13: Impact view

**User Story:** As a consumer and as a hackathon judge, I want to see the energy and climate impact of the plan, so that the SDG 7 and SDG 13 benefits are visible.

#### Acceptance Criteria

1. THE Reality_Check SHALL compute, for the selected site, the annual solar energy consumed on site, the annual solar energy exported and the annual CO₂ avoided.
2. THE Reality_Check SHALL compute CO₂ avoided as the annual reduction in grid import in MWh multiplied by the grid emission factor from the Assumption_Register.
3. THE Planner SHALL report the energy of Deferrable_Jobs moved into ToD solar-hour windows by the current plan compared with the Baseline_Schedule.
4. THE Web_App SHALL show the Impact page with the annual figures, the plan's shifted energy and the emission factor used.

### Requirement 14: Web application and demo reliability

**User Story:** As a demo presenter, I want a public app that keeps working when one part fails, so that the live demo does not break in front of judges.

#### Acceptance Criteria

1. THE Web_App SHALL provide Onboard, Tariff, Reality, Tomorrow, Plan, Advisor, Impact and Assumptions pages.
2. THE SolarSense SHALL be reachable at a public HTTPS address.
3. THE Web_App SHALL show in its header whether the SolarSense service is reachable.
4. IF the language model service is unavailable, THEN THE Web_App SHALL keep the Tariff rule table, Reality, Tomorrow, Plan and Impact pages working from deterministic calculations and show that AI explanations and the Advisor are unavailable.
5. IF a request from the Web_App fails, THEN THE Web_App SHALL show a message stating what failed and offer a retry.
6. IF the number of simultaneous requests exceeds the configured limit, THEN THE SolarSense SHALL reject the extra requests with a busy response.
7. WHEN the Web_App receives a busy response, THE Web_App SHALL show a busy message and offer a retry.

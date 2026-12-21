# SolarSense Team Playbook

How the team builds, tests, deploys and demos SolarSense for the AWS Build with Kiro hackathon (PS 05, Rooftop Solar & Time-of-Day Power Planning, SDG 7 and SDG 13).

The spec lives in Kiro under the `solarsense` spec (requirements, design, tasks). Task numbers below (for example `3.2`) refer to that task list.

---

## 1. The pitch in one line

> Solar calculators in Rajasthan promise savings that dust, slabs, ToD pricing, export caps and contract demand quietly take away. SolarSense reads your bill, shows the real number with every rule cited, and plans tomorrow's pumps, geysers, laundry and battery to save money without a penalty, and it asks before changing anything.

**Hero points (say these out loud in the demo):**
1. **Naive vs Reality waterfall.** One chart splits the gap into losses, soiling, slab position, ToD and export rules.
2. **Every rule cited.** Each tariff line shows its clause and page, plus a Verified or Unverified badge.
3. **Dust-aware cleaning advice.** "Clean on day N: recovers X kWh worth ₹Y, more than the ₹Z cleaning cost."
4. **Contract-demand-safe planner.** An optimiser shifts loads into solar hours and never crosses the contract-demand line. It prices battery wear, so it won't cycle the battery for less than it saves.
5. **Human in the loop.** Clouds trigger a replan and a penalty warning, and nothing changes until the user approves.
6. **Advisor you can trust.** The chat quotes only numbers the engines computed. A guard rejects invented figures.

**MVPs (in build order):**
| MVP | Tasks | Done when |
|---|---|---|
| 1. Bill → Rules → Naive vs Reality | 2.x, 3.x, 4.x, 5.x, 10.2 | Waterfall renders for both demo sites |
| 2. Tomorrow + cleaning advice | 7.1, 10.4 (Tomorrow part) | Cleaning card shows day, kWh, ₹ and cost |
| 3. Planner + battery | 6.x, 8.1, 10.4 (Plan part) | Jobs shift under the CD line; battery slider updates cost |
| 4. Approve, replan, warn | 8.2–8.5, 10.4 | Inject Cloud → alert → approve flow works |
| 5. Bill agent + Advisor | 11.x, 12.x, 13.1 | Upload bill → confirm; Advisor answers with cards |

---

## 2. Before Day 1 (owner: whole team, half a day)

- [ ] **AWS account and region.** Pick one account and one region where Amazon Bedrock offers Claude. Tell Kiro the account and region before task 1.4 deploys anything.
- [ ] **Bedrock model access.** Enable Claude model access in that account and region, and test one call from the console.
- [ ] **Notification email.** Choose the demo inbox for SNS alerts. You'll need to click the SNS confirmation email after the first deploy.
- [ ] **Tariff sources.** Download the current RERC tariff order and the RERC net-metering regulations (PDF). One person (the "tariff checker") owns verifying values in task 2.3.
- [ ] **Assumption values.** Gather a local panel-cleaning cost quote, the latest CEA grid emission factor and a Rajasthan rooftop battery price quote. Each one moves an entry in the Assumption_Register from unverified to verified.
- [ ] **Tools.** Everyone installs Kiro, Python 3.12, uv, Node 20+, Docker, the AWS SAM CLI and the AWS CLI with credentials.
- [ ] **Repo.** Create the Git repo, protect `main`, and add all four members.

---

## 3. Roles and task ownership

Four people. Each owns a boundary, so parallel work rarely touches the same files.

| Person | Boundary | Tasks |
|---|---|---|
| **A: Billing and Reality** | Tariff_Book, BillingEngine, RuleSelector, Reality_Check, Rules_Agent, What_If | 2.3, 2.4, 3.1–3.9, 5.1–5.5, 11.5, 12.1, 12.4 |
| **B: Data, Yield, Forecast, Knowledge** | Site data, WeatherClient, YieldSimulator, ForecastEngine, sample bills, Bill_Agent, guides, evals | 2.1, 2.5, 4.1–4.4, 7.1, 7.2, 11.3, 11.4, 12.2, 12.6 |
| **C: Platform and Planner** | Backend scaffold, models, infra, SiteRegistry, Planner, Monitor, agent tools, deploy | 1.1, 1.2, 1.4, 1.5, 2.2, 6.1–6.10, 8.1, 8.5, 8.6, 11.6, 13.3 |
| **D: Frontend and Plans** | Web_App, NumberGuard, PlanStore, Notifier, Advisor UI, E2E | 1.3, 11.1, 11.2, 8.2–8.4, 10.1–10.4, 12.5, 13.1, 13.2 |

Person A also acts as **tariff checker**, and Person C as **release owner** (deploys, owns `main` health).

---

## 4. Ten-day schedule

Each day lists the tasks to finish and the end-of-day check. The dependency graph at the end of tasks.md is the source of truth if this table and the graph disagree.

| Day | A | B | C | D | End-of-day check |
|---|---|---|---|---|---|
| 1 | 2.3 tariff book | 2.1 site data, 2.5 weather | 1.1, 1.2, 1.4 | 1.3 shell, 11.1 guard | `make test` green; frontend shows "API connected" |
| 2 | 2.4, 3.1 rules | 4.1 clean yield, 11.3 bills | 2.2 sites, 1.5; **first skeleton deploy** | 11.2, 8.2 plan store | Public URL returns `/health` |
| 3 | 3.2 bill engine | 4.2 soiling, 4.3, 4.4 | 6.1 planner start | 8.3, 8.4 notifier, 10.1 Onboard | Golden bills pass |
| 4 | 3.3–3.9 | 11.4 bill agent | 6.1 finish | 10.1 finish | `/bill/compute` matches golden cases |
| 5 | 5.1–5.5 reality | 7.1 forecast | 6.2 battery, 6.3–6.5 | 10.2 Tariff + Reality pages | **MVP 1 demo locally** |
| 6 | 11.5 rules agent | 7.2, 12.2 guides | 6.6–6.10, 8.1 preview | 10.3 Impact + Assumptions | **MVP 2 and 3 demo locally** |
| 7 | 12.1 what-if | 12.2 finish | 8.5 monitor, 8.6 | 10.4 Tomorrow + Plan | **Checkpoint 9: all core tests green**; MVP 4 works |
| 8 | 12.4 coordinator | 12.6 eval set | 11.6 agent tools; redeploy | 12.5 Advisor UI | Chat answers a scheduling question with a plan card |
| 9 | 12.4 finish, bug fixes | Eval to ≥ 90% | 13.3 deploy + smoke | 13.1 wiring, 13.2 E2E | E2E passes on the deployed URL |
| 10 | Rehearse, tariff check | Rehearse, video | Freeze `main` at noon | Rehearse, screenshots | Two clean full rehearsals |

**If you only have one week**, run Days 1–7 as planned, compress Days 8–9 into one day, and rehearse on the last day. If you fall behind, defer in this order. Write down each cut in the README so judges see it was deliberate.
1. Optional property tests (`*` tasks).
2. Live data mode (1.5–1.7). Stored data still covers the demo.
3. SNS email (10.7, 10.8). The alerts panel still shows everything.
4. Eval set reduced from 30 to 15 questions (11.17 then needs re-scoring later).

Never cut: approval before change (10.4), the contract-demand limit (8.3), citations (3.2) or the Number_Guard (12.2). These are the trust story.

---

## 5. Working with Kiro

**Running tasks**
- Open the `solarsense` spec in Kiro and run tasks from its task list, one task per branch.
- Before starting a task, check its `_Depends:_` line. Don't start until those tasks are merged.
- When Kiro finishes a task, read the diff and run `make test` yourself before opening a PR.

**Steering files to add on Day 1** (in `.kiro/steering/`). These keep every Kiro session on the same rules:
- `product.md`: problem, users (JVVNL and AVVNL homes and institutions), hero points, out-of-scope list.
- `tech.md`: stack and versions, "engines never import agents", "LLMs never produce tariff or kWh numbers", Hypothesis with 100 examples.
- `structure.md`: the File Structure Plan from design.md.

**Hooks worth creating** (Kiro panel → Agent Hooks, or command palette → "Open Kiro Hook UI"):

```json
{
  "version": "v1",
  "hooks": [
    {
      "name": "Lint and test backend on save",
      "trigger": "PostFileSave",
      "matcher": "backend/.*\\.py$",
      "action": { "type": "command", "command": "cd backend && uv run ruff check . && uv run pytest -q -x tests/unit" }
    },
    {
      "name": "Full test run after each spec task",
      "trigger": "PostTaskExec",
      "action": { "type": "command", "command": "make test" }
    },
    {
      "name": "Guard tariff edits",
      "trigger": "PreToolUse",
      "matcher": "fs_write|str_replace",
      "action": { "type": "agent", "prompt": "If this edit touches data/tariffs/rerc.json, every changed value must keep a Citation, and verified may only be true if the user confirmed it against the RERC order." }
    }
  ]
}
```

**MCP:** add the AWS Documentation MCP server (`awslabs.aws-documentation-mcp-server`, run with `uvx`) so Kiro can look up SAM, Lambda and Bedrock details while working on tasks 1.4, 11.x and 13.3.

Showing judges how you used specs, steering and hooks is part of the story, so take screenshots as you go.

---

## 6. Team conventions

- **Branches:** `task/<id>-<short-name>`, for example `task/3.2-bill-engine`.
- **PRs:** one task per PR. The description lists the task id, the requirement ids it covers and the test output. One reviewer from another boundary approves.
- **Definition of done:** the task's "Done when" bullet is true, `make test` passes, ruff is clean, no `any` in TypeScript, and the task is ticked in tasks.md.
- **Merging:** squash-merge into `main`. The release owner redeploys from `main` at the end of Days 2, 6, 8 and 9.
- **Secrets:** none in the repo. Model ID, table and bucket names come from SAM outputs and environment variables. The events secret is a NoEcho SAM parameter.
- **Daily stand-up (10 min):** done yesterday, doing today, blocked by which task id.

---

## 7. Tariff verification checklist (Person A)

For each value in `rerc.json`, find the clause in the RERC order, fill in the Citation (document, clause, page, quote) and set `verified: true` only after a second person checks it.

- [ ] Domestic and non-domestic category definitions and load thresholds
- [ ] Fixed charges (per kW, kVA or connection)
- [ ] Energy slabs and rates, and whether billing is telescopic
- [ ] ToD windows, peak surcharge, solar-hour rebate and which categories they apply to
- [ ] Demand charge, billing floor (% of contract demand), excess-demand tolerance and penalty multiplier
- [ ] Net metering, gross metering and net billing rules, export rate and export cap
- [ ] Electricity duty and other charges
- [ ] Whether one tariff order covers JVVNL and AVVNL (`rerc_single_order` assumption)

Anything left unverified on demo day shows an Unverified badge. That is fine, and it's honest.

---

## 8. Five-minute demo script

Run it on the deployed URL with the Ajmer school as the main site. Keep the Jaipur home ready for the "homes too" moment.

| Time | Screen | What you do | What you say |
|---|---|---|---|
| 0:00 | Title | none | The problem: a calculator promised this school a number that won't happen. |
| 0:30 | Onboard | Upload the synthetic AVVNL bill; fields fill in; fix one; confirm | "It reads the bill, and the user confirms every field." |
| 1:00 | Tariff | Scroll the rule table; open one citation | "Every rule has a clause and page. Unverified values are labelled." |
| 1:30 | Reality | Point at each waterfall bar | "Here's where the promised savings go: losses, dust, slabs, ToD, export caps." |
| 2:15 | Tomorrow | Show the forecast and cleaning card | "Dust season. Cleaning on this day pays for itself; next week it won't." |
| 2:45 | Plan | Create plan; show the pump and laundry moving into solar hours under the CD line; drag the battery cost slider | "The optimiser never crosses contract demand, and it won't wear out the battery for less than it saves." |
| 3:30 | Plan | Approve; press Inject Cloud; show the alert; approve the replan | "Clouds arrive. It warns before a penalty and waits for approval." |
| 4:00 | Advisor | Ask "Should I run the borewell pump at 1 pm or 7 pm?" then "What if I add a 5 kWh battery?" | "Every number in this answer comes from the engines. A guard blocks invented ones." |
| 4:30 | Impact | Show kWh, ₹ and CO₂ | "SDG 7 and 13: cheaper power and less grid carbon." |
| 4:45 | Architecture slide | none | Kiro specs, Lambda, Bedrock agents, optimiser. Close with the one-line pitch. |

Fill in the real numbers from the deployed app after Day 9. Don't put numbers on slides that the app doesn't show.

**Backup plan:** record a full run on Day 9. If Wi-Fi or Bedrock fails live, play the recording and keep going. The deterministic pages work even with the model off, so you can still click through them live.

---

## 9. Judge Q&A prep

| Likely question | Short answer |
|---|---|
| Why not let the LLM do the maths? | LLMs make up numbers. A tested optimiser and billing engine do the maths; agents explain it, and the Number_Guard checks every figure. |
| Are the tariff values real? | Structure comes from the RERC order. Each value is cited, and anything not yet checked is labelled Unverified on screen. |
| How good is the dust model? | It uses the published HSU soiling model in pvlib, fed with CAMS particulate data. The data is regional (about 45 km), which we state as a limitation. |
| Meters record demand every 15–30 minutes, but you plan hourly. | Correct. It's a recorded assumption, and the planner uses a conservative kVA bound for headroom. Sub-hourly planning is the next step. |
| Can it scale to other states? | Add a tariff file and site data. The engines and agents don't change. |
| Does it control appliances? | No, by design. It sends plans and alerts and waits for approval. |
| What about privacy? | Bills are processed in memory and never stored. The demo uses synthetic bills. |
| What does it cost to run? | Serverless with no idle servers; Bedrock calls are capped by Lambda concurrency. |

---

## 10. Risks and fallbacks

| Risk | Early sign | Fallback |
|---|---|---|
| Bedrock access not approved | Day 1 console test fails | Request access on Day 0; build engines first (they don't need it) |
| Lambda image too large or slow cold start | `sam build` > 10 GB or first call > 10 s | Trim dependencies; warm the function before the demo |
| Chat streaming fails on Lambda | No progressive text on the deployed URL | Switch `/chat` to a single JSON reply (already planned in the design) |
| Planner too slow | Benchmark in 8.1 > 10 s | Narrow job windows; raise MIP gap; reduce to 6 jobs for the demo |
| Contract-demand bound too tight | Ajmer plan infeasible | Raise demo CD slightly; the app reports the minimum feasible CD |
| Open-Meteo data gaps | 2.1 test fails | Use the NASA POWER fallback; PM from the register's monthly values |
| Tariff values unverified on demo day | Checklist incomplete | Show Unverified badges openly; mention it in the pitch |
| Eval score below 90% | 12.6 run | Tighten the coordinator prompt and routing examples; rerun |

---

## 11. Demo-day checklist

- [ ] `main` frozen; final deploy done; smoke script and E2E pass on the public URL
- [ ] Lambda warmed (open every page once 10 minutes before)
- [ ] Demo inbox open to show the SNS alert arriving
- [ ] Synthetic AVVNL bill on the desktop for upload
- [ ] Inject Cloud hours and fraction decided in advance
- [ ] Backup recording on a USB stick and in the cloud
- [ ] Slides: problem, hero points, architecture, Kiro usage screenshots, impact
- [ ] README: run instructions, architecture, assumptions, deliberate scope cuts
- [ ] Submission deadline and format checked: ________

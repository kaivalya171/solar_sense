# SolarSense: Pitch Deck and Speaker Script

AWS Build with Kiro Hackathon · Problem Statement 05: Rooftop Solar & Time-of-Day Power Planning · SDG 7 and SDG 13

Total talk time: about 5 minutes. Each slide has **On the slide** (what to put on it) and **Say** (what to speak).
Numbers come from the running app with 2024 weather data. Check them on the live app before the demo.

---

## Slide 1: Title (0:00 to 0:20)

**On the slide**
- SolarSense
- Rooftop solar that tells you the real number, and plans your day around it
- Rajasthan homes and institutions (JVVNL, AVVNL)
- SDG 7 Affordable Clean Energy · SDG 13 Climate Action
- Team name, member names

**Say**
> "Hi, we're [team]. We built SolarSense. It tells a school or a home in Rajasthan what rooftop solar will really save them, and it plans their day so they actually get those savings."

---

## Slide 2: The problem (0:20 to 0:50)

**On the slide**
- Solar calculators promise: kW × sunshine × average rate
- Reality in Rajasthan:
  - Telescopic slabs: each unit is priced by the slab it falls in
  - Time-of-Day: cheap solar hours, expensive evenings
  - Desert dust cuts output between rains
  - Export caps and low export rates
  - Contract demand penalties for institutions
  - Battery wear on every cycle
- Result: people are promised savings they will never see

**Say**
> "Every solar calculator does the same thing: system size, times sunshine, times your average rate. In Rajasthan that number is wrong. Bills use slabs, evenings cost more than afternoons, dust covers the panels between rains, exports earn less, and schools pay a penalty if they cross their contract demand. So people are promised savings they never get, and they run pumps and heaters at the wrong time."

---

## Slide 3: What SolarSense does (0:50 to 1:20)

**On the slide**
Five steps:
1. Reads your bill
2. Applies your real tariff rules, each with its source
3. Simulates a full year, hour by hour, with dust
4. Shows the gap: promise vs reality
5. Plans tomorrow's pumps, heaters, laundry and battery, and asks before changing anything

**Say**
> "SolarSense does five things. It reads your electricity bill. It applies the tariff rules that really apply to you, and shows where each rule comes from. It simulates a whole year hour by hour, including desert dust. It shows the gap between what the calculator promised and what you'll really save. And it plans tomorrow's schedule for your pumps, heaters, laundry and battery, without ever changing anything until you approve."

---

## Slide 4: Demo part 1, bill and tariff (1:20 to 1:50)

**On the slide**
- Screenshot: bill upload, then the filled-in form
- Screenshot: tariff rule table with "Unverified" badges and source links

**Do**
1. Open Onboard. Upload the sample AVVNL bill (`data/bills/avvnl_non_domestic.pdf`).
2. Show the fields filling in. Fix one field. Confirm.
3. Open Tariff. Expand one source link.

**Say**
> "Here's a school in Ajmer. I upload its bill, and the AI fills in the form: DISCOM, load, contract demand, twelve months of units. I check it and confirm. Nothing is used until I confirm. On the Tariff page, every rule shows the document and clause it comes from. Anything we haven't checked against the official RERC order is clearly marked Unverified."

---

## Slide 5: Demo part 2, Naive vs Reality (1:50 to 2:30)

**On the slide**
Waterfall chart. Example for the Jaipur home (₹ per year):

| Step | ₹ per year |
|---|---|
| Calculator promise | 41,739 |
| Heat and wiring losses | −2,987 |
| Dust | −1,074 |
| Slab position | −4,437 |
| Time-of-Day | −1,270 |
| Export rules | −620 |
| **Real savings** | **31,350** |

Ajmer school: promise ₹5,46,024, real ₹4,40,324.

**Say**
> "This is the heart of it. The calculator promised this Jaipur home about forty-two thousand rupees a year. The real figure is about thirty-one thousand, a quarter less. And we show exactly why: heat losses, dust, slabs, evening prices, and low export rates. Each bar is computed from hour-by-hour bills, not guessed."

---

## Slide 6: Demo part 3, Tomorrow and cleaning (2:30 to 2:50)

**On the slide**
- Tomorrow's solar curve: with dust vs clean
- Cleaning card: "Clean on day X: recovers Y kWh worth ₹Z, more than the ₹C cost" (or "Cleaning does not pay this week")

**Say**
> "Tomorrow's forecast carries today's dust forward. And it answers a very practical question: is cleaning the panels this week worth the money? It only says yes when the extra power over the next two weeks is worth more than the cleaning cost."

---

## Slide 7: Demo part 4, the plan (2:50 to 3:30)

**On the slide**
- Plan chart: solar, loads, grid, with the red contract demand line
- Job timeline: pump and laundry moved into solar hours
- Cost: usual schedule about ₹976, plan about ₹845 for tomorrow
- Battery slider

**Do**
1. Open Plan. Point at the contract demand line.
2. Drag the battery cost slider and show the plan change.

**Say**
> "Now the planner. These are the machines whose timing can move: the borewell pump, laundry, water heater, RO plant. An optimiser checks every possible timing and picks the cheapest one, with two hard rules. It never crosses the contract demand line, so no penalty. And it only uses the battery when the saving beats the battery's wear cost. Here it moves the pump and laundry from the evening into the solar hours and saves about a hundred and thirty rupees tomorrow. If I make the battery cheaper, it starts cycling the battery, because now it pays."

---

## Slide 8: Demo part 5, clouds and approval (3:30 to 4:00)

**On the slide**
- Alerts: "Replan proposed" and "Penalty warning at 10:00"
- Plan states: Proposed → Approved → Superseded

**Do**
1. Create plan. Approve it.
2. Press Inject Cloud.
3. Show the replan and the penalty warning. Approve the replan.

**Say**
> "I approve the plan. Now clouds arrive: I press Inject Cloud. SolarSense sees solar dropping, warns that 10 am would cross ninety percent of the contract demand, and proposes a new plan. It does not switch anything by itself. The new plan only becomes active when I approve it."

---

## Slide 9: Demo part 6, Solar Advisor (4:00 to 4:25)

**On the slide**
- Chat: "Should I run the borewell pump at 1 pm or 7 pm?"
- Chat: "What if I add a 5 kWh battery?" with the what-if card
- Line: "The AI explains. It never does the maths."

**Say**
> "You can also just ask. 'Should I run the pump at 1 pm or 7 pm?' 'What if I add a battery?' The AI picks the right calculator, runs it, and explains the answer. It never calculates numbers itself. A checker compares every number in the reply with the calculator output, and if the AI makes one up, the reply is rewritten or replaced."

---

## Slide 10: How it's built (4:25 to 4:45)

**On the slide**
```
React web app  ──►  Python API (FastAPI)
                      ├─ Calculators: billing, solar + dust (pvlib), savings, optimiser (HiGHS)
                      ├─ AI agents (Strands): bill reader, rules, forecast, planner, action, advisor
                      │    model: Gemini or Claude on Amazon Bedrock
                      └─ Storage: Postgres / DynamoDB / SQLite
```
- Built spec-first with Kiro: requirements → design → 61 tasks
- 25 property-based correctness rules, 195 backend tests, 36 frontend tests, 8 browser tests
- Advisor scored 30/30 on our 30-question test set

**Say**
> "Under the hood: a React app, a Python API, plain tested calculators for all the maths, and AI agents that read bills and explain results. We built it spec-first in Kiro: requirements, design, then sixty-one tasks. Every key rule is tested, like 'the plan never crosses contract demand' and 'only the user can approve a plan'. The Advisor passed all thirty of our test questions."

---

## Slide 11: Impact and close (4:45 to 5:00)

**On the slide**
- Honest savings before people invest
- More solar used on site, less evening grid power
- Fewer demand penalties for institutions
- CO₂ avoided shown per site (e.g. about 3.2 t per year for the Jaipur home)
- Next: verify tariff values with RERC, sub-hourly demand, more DISCOMs, Hindi
- Tagline: "The real number, and a plan to get it."

**Say**
> "SolarSense gives people the honest number before they invest, and then helps them get it: more solar used at home, less costly evening power, no surprise penalties, and less carbon. Next we'll verify every tariff value with RERC and add more DISCOMs. SolarSense: the real number, and a plan to get it. Thank you."

---

## Likely judge questions

| Question | Short answer |
|---|---|
| Why not let the AI do the maths? | AI can invent numbers. Tested calculators do the maths; the AI only explains, and a checker blocks any number that isn't from the calculators. |
| Are the tariff values real? | The structure follows the RERC tariff order. Each value shows its source, and anything not yet checked is labelled Unverified on screen. |
| How accurate is the dust model? | It uses the published HSU soiling model (in pvlib) with real particulate data. That data is regional (about 45 km grid), which we state as a limit. |
| Meters record demand every 15 to 30 minutes, but you plan hourly. | True. It's a recorded assumption, and the planner uses a cautious demand limit to leave headroom. Sub-hourly planning is a next step. |
| Does it switch appliances on and off? | No, by design. It sends plans and alerts and waits for approval. |
| Can it work in other states? | Yes. Add that state's tariff file and site data; the calculators and agents don't change. |
| What about privacy? | Bills are read once in memory and never stored. The demo uses synthetic bills with made-up data. |
| How did Kiro help? | We wrote requirements, design and tasks as a Kiro spec, then built task by task with tests, so every feature traces back to a requirement. |

---

## Demo checklist

- [ ] Open the live app one minute early (the free server sleeps when idle)
- [ ] Sample bill ready: `data/bills/avvnl_non_domestic.pdf`
- [ ] Select the Ajmer school site
- [ ] Inject Cloud settings: hours 10 to 15, cut 1.0, current hour 8
- [ ] Two Advisor questions ready to paste
- [ ] Backup screen recording in case Wi-Fi fails
- [ ] Re-check every number on the slides against the live app

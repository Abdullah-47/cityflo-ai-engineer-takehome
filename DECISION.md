# Friday route review — decision record

## Decision

There are three routes to take to review, in this order:

| Rank | Route | Decision | What happened this week |
|---:|---|---|---|
| 1 | R-35 | **Incident late** | 1,194 positive delay-minutes. On 2026-08-05, all 19 valid trips were 36–61 minutes late (daily median 52); its weekly median is nevertheless 2 minutes. This is a real service incident, not a persistent depot-performance problem. |
| 2 | R-14 | **Persistent late** | 952 positive delay-minutes; weekly median 8 minutes and daily median over five minutes on all 7 operating days. 85 of 118 valid trips were over five minutes late. |
| 3 | R-33 | **On time, monitor** | 575 positive delay-minutes, the third-largest burden, but weekly median is exactly 5 minutes and only 2 of 7 daily medians exceed five. Do not penalize it this week. |

R-17 is also **incident late** (not persistent). All other routes are **on time** under the rule below. The ordered table from `weekly_verdicts` is the complete route-level audit trail.

## Reproducible rule

1. Calculate lateness as `actual_arrival - (scheduled_departure + applicable_runtime)`.
2. Withhold REC-114 revisions until Ops provides an authoritative mapping to 4xx vehicles. The export gives only the last two digits of vehicle class, so membership cannot be determined. These verdicts are provisional and must be recomputed when the mapping arrives.
3. Exclude rows with unparseable timestamps, an offset other than `+05:30`, or arrival before scheduled departure: 43 of 5,292 rows. There are 24 malformed arrivals, one offset mismatch, and 19 before-departure arrivals; one row overlaps the latter two categories. Do not trim valid high-lateness rows.
4. Call a route **persistent late** only if its weekly median is over 5 minutes *and* more than half of its operating-day medians are over 5 minutes. Call a route **incident late** if a route/day has at least 10 valid trips over 5 minutes. A persistent verdict takes precedence where both apply.
5. Rank by total positive delay-minutes on valid rows; ties use route code order. This measures trip-weighted weekly burden and favors routes with more trips. As a sensitivity check, average positive delay per valid trip gives the same top three: R-35 (9.05 minutes), R-14 (8.07), R-33 (5.53); the next route changes from R-17 to R-26.

## Full route verdicts

| Verdict | Routes |
|---|---|
| Persistent late | R-14 |
| Incident late | R-35, R-17 |
| On time | R-33, R-40, R-26, R-37, R-07, R-27, R-09, R-31, R-18, R-08, R-39, R-20, R-11, R-34, R-15, R-19, R-38, R-21, R-25, R-05, R-01, R-32, R-22, R-28, R-12, R-10, R-24, R-03, R-02, R-36, R-04, R-30, R-16, R-23, R-29, R-13, R-06 |

## Consequential calls

### REC-114 uncertainty

The signed-off convention requires revised runtimes for 4xx vehicles, but the supplied identifier cannot establish membership. Withholding revisions risks a wrong incentive or refund decision; do not treat the provisional verdicts as reconciled. As a stress test, applying the R-14 revised runtime to every valid R-14 trip on or after August 5 (not an assertion that all are 4xx) changes its median from 8 to 4, days above five from 7 to 2, and positive delay from 952 to 588 minutes. It would no longer be persistent late. An authoritative mapping and corrected rerun would change the call.

### 1. Preserve R-35’s extreme day and rank it first

- **Rule:** valid high delays remain in the evidence; a route/day with at least 10 trips over five minutes is an incident. Rank weekly burden using the sum of positive delay-minutes.
- **Break case:** `T1-04521` on R-35 is 61 minutes late. A naive robust rule that discarded the 2026-08-05 cluster would clear R-35 because its weekly median is only 2 minutes. I keep it because 19 trip records show 36–61 minutes of delay that day. The ops log reports a western-corridor diversion that morning, but does not identify R-35 or explain all-day delays; it is context, not proof of cause or independent validation of the device clocks.
- **Cost and who pays:** calling it an incident puts 975 of R-35’s 1,194 positive delay-minutes into a rider-impact conversation and likely refund handling; calling it a persistent route failure would instead unfairly threaten a depot head’s incentive for a weather/disruption day.
- **What changes my mind:** if the 19 device records resolve to a common clock/configuration error, or an independent completion source shows arrivals within five minutes, remove the incident. If the same pattern occurs on a second operating day, escalate it to recurring route performance.

### 2. Flag R-14 as persistent, despite no spectacular individual trip

- **Rule:** weekly median above five minutes plus more than half of day medians above five minutes.
- **Break case:** `T1-01784` is only 18 minutes late—the worst single R-14 observation—not an extraordinary outlier. The rule deliberately calls R-14 late because its failure is repeated: daily medians are 6–9 minutes on all seven days and 85/118 valid trips exceed five minutes.
- **Cost and who pays:** a persistent-late call exposes the R-14 depot head to an incentive consequence, but clearing it would leave 952 delay-minutes across 118 valid trips for riders and the refund queue to absorb. The repeated pattern makes the false-clear cost larger.
- **What changes my mind:** corrected schedule data showing a timetable shift of at least three minutes across the week, or a reprocessed GPS feed that moves the weekly median to five minutes or less, clears the flag.

### 3. Clear R-33 while naming it as the closest review risk

- **Rule:** equality is not failure: “over five” means `> 5`, not `>= 5`; persistence also requires a majority of days over five.
- **Break case:** `T1-04286` is 15 minutes late and R-33 has the third-largest positive-delay burden (575 minutes). The rule still clears it: weekly median is exactly 5, and only 2/7 daily medians are above five. This prevents a threshold convention from retroactively punishing the depot for noise at the line.
- **Cost and who pays:** clearing it avoids an unsupported depot incentive loss. The rider cost is real—49 of 104 trips exceed five minutes—so Operations should monitor it rather than treat “on time” as “no impact.”
- **What changes my mind:** a corrected feed yielding both a weekly median above five and at least four of seven daily medians above five changes the verdict to persistent late. Either change alone is insufficient.

### 4. Reject bad records without hiding operational pain

- **Rule:** exclude invalid timestamps, an unexpected device timezone, and arrival before scheduled departure; retain valid extremes.
- **Break case:** `T1-02864` carries `+00:00` and computes as 332 minutes early. Treating it as a normal local arrival would distort R-23; deleting all extreme values would also erase R-35’s corroborated disruption. The rule excludes the configuration-invalid record but retains valid incident rows.
- **Cost and who pays:** the exclusion prevents a depot being rewarded or penalized for a device misconfiguration. The narrow scope means the rider-impact evidence from valid records remains visible.
- **What changes my mind:** a source-of-truth arrival timestamp, or evidence that all device stamps are stored in UTC and should be normalized rather than excluded, requires recomputation.

`T1-01691` (R-14) reports arrival five minutes before scheduled departure. It is one of 18 additional non-IST-overlap-free records excluded for impossible trip timing. Scheduled departure can differ from actual departure, so this is a quality safeguard rather than proof the trip did not happen; corrected actual departure or independently verified arrival could restore it. Exclusion changes the R-14 denominator from 119 to 118 but does not change its 952 positive delay-minutes or its verdict.

## Operational caveat

Positive delay-minutes are trip-weighted, not rider-weighted: passenger counts were not supplied. Do not translate them into refunds or money without boardings and the refund policy. The MCP tools expose route/day aggregates and trip IDs only; they contain no rider phone numbers or complaint text.

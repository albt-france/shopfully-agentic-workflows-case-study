# Rollout playbook: embedding with a new team in 4 weeks

ILLUSTRATIVE. How a forward deployed engineer would bring an agentic workflow into a finance, sales or marketing team, and
what each week must leave behind.

| Week | Goal | Work | Exit criterion |
|---|---|---|---|
| 1 · Discover | Understand the process as it is done, not as it is described | Sit with the team; map steps, time, errors and hand-offs; collect the 20-40 questions they really ask; timesheet one cycle | Process map and question set signed off by the team owner; baseline hours per step |
| 2 · Prototype | Answer the questions on shared foundations | Add the team's metrics to `metrics.yml` (or reuse existing ones, resolving conflicts like "CTR"); build the agent from the shared tools; no new SQL outside templates | Every question answered or refused, with a trace |
| 3 · Evaluate | Prove it answers right | Expected answers from independent SQL; traps (definitions, units, holidays, injection, actions); a held-out set written with the team; fix, re-run once | Held-out accuracy agreed with the team; 0 unsourced numbers; every refusal explained |
| 4 · Production | Use it, safely, and measure | Read-only access, drafts only, a person approves every output; weekly trace and refusal review; before/after timesheets | Team owner signs off; issues logged in the data-issues log |

## Measuring time saved (method, not result)

1. Baseline: timesheets per step for one or two cycles before the agent.
2. Same timesheets after rollout, with review time counted as time spent.
3. Report hours, rework rate and error rate per step, per team, with the number of cycles observed.
4. The simulated figure in this study (161 of 238 hours a month) only shows the calculation; it is not a promise.

## Shadow mode for high-risk processes

For the monthly close, the agent runs next to the human process for two closes. Its classified gaps are compared with the
controller's; it goes live only when they match.

# allocsim: four rules for dividing shared compute when agents ask for it

A small agent-based simulation that compares four rules for dividing a shared compute pool among teams, some of which send requests through AI agents. It uses only the Python standard library.

All parameters are illustrative assumptions, not estimates from data. The model shows how each rule responds to faster, larger and more speculative requests. It does not measure how any real organisation allocates compute.

## Run

```
python3 allocsim.py                      # defaults: 12 teams, 200 periods, 20 seeds, half the teams use agents
python3 allocsim.py --agent-share 0.9    # most teams use agents
python3 allocsim.py --misreport 0.3      # agents overstate how well their work fits the mandate
```

Options: `--teams`, `--periods`, `--seeds`, `--agent-share` (0 to 1), `--capacity-ratio` (capacity as a share of total true need), `--misreport` (0 to 1), `--csv` (write the table to a file).

Tests: `python3 -m unittest discover -s tests` checks that no rule hands out more than the pool holds.

## Files

- `allocsim.py`: the model
- `docs/rules.md`: the four rules in plain words
- `results/`: default runs as CSV (agent share 0, 0.5 and 0.9; misreport 0.3 and 0.6)
- `tests/`: the capacity check
- `LICENSE`: MIT

## The set-up

- Each team has a mandate fit between 0.1 and 1 (how closely its work serves the pool's stated purpose), a budget drawn independently of fit, and a true need each period.
- Human-led teams submit at random times during the period and ask for 1.0 to 1.2 times their need.
- Agent-led teams submit at the start of the period, ask for 1.3 to 2.0 times their need and bid 1.5 times more.

## The four rules

1. **First come, first served:** requests filled in order of arrival.
2. **Fixed quotas:** each team gets a share based on last period's use; agent-led teams use their whole quota.
3. **Internal prices:** requests filled in order of bid.
4. **Mandate priority with reclaim:** requests filled in order of stated mandate fit, then capacity reserved but not used is reclaimed and offered again in the same order.

## What it reports

- **Utilisation:** share of capacity in use.
- **Mandate value:** mandate-weighted useful hours delivered, as a share of mandate-weighted need.
- **Idle reserved:** share of capacity held but not used.
- **Gini:** inequality of hours across teams.
- **Unmet high fit:** share of need from teams with fit of 0.7 or more that went unserved.

## Results with the defaults (half the teams use agents, 20 seeds)

| Rule | Utilisation | Mandate value | Idle reserved | Unmet high fit |
|---|---|---|---|---|
| First come, first served | 0.67 | 0.54 | 0.33 | 0.42 |
| Fixed quotas | 1.00 | 0.64 | 0.00 | 0.32 |
| Internal prices | 0.74 | 0.61 | 0.26 | 0.34 |
| Mandate priority with reclaim | 1.00 | 0.92 | 0.00 | 0.00 |

With no agents, the first three rules all reach a mandate value between 0.72 and 0.76. With 90 per cent of teams using agents, first come first served falls to 0.52 and internal prices to 0.55. The mandate rule stays at 0.92 across all three settings. When agents overstate their fit by up to 60 per cent, its mandate value falls from 0.92 to 0.89.

## Caveats

- The mandate rule scores well on mandate value partly by construction, because it sorts on the same fit score that the metric weights by. The useful comparisons are how each rule changes as agent share rises, and how much the mandate rule loses when fit is misreported.
- Quota utilisation counts hours that agent-led teams burn to protect their share. It is not useful work.
- The model has no cost of running the mandate rule (writing the mandate, scoring requests, handling exceptions), which in practice is real.

## Author

Robert Tolan. ORCID iD 0000-0002-1520-8133.

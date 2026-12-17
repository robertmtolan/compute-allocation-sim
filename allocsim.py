"""
allocsim: a small agent-based simulation of four rules for dividing a shared
compute pool when some requesters are AI agents.

Rules compared
  fcfs     first come, first served
  quota    fixed team quotas set from last period's use, use-it-or-lose-it
  price    internal price: capacity goes to the highest bids per GPU-hour
  mandate  priority by fit with a written mandate, with reclaim of idle holds

Everything here is illustrative. Parameters are assumptions chosen to show
mechanisms, not estimates of any real organisation.

Run:  python3 allocsim.py            (default 200 periods, 20 seeds)
      python3 allocsim.py --periods 500 --seeds 50 --agent-share 0.7
Standard library only.
"""

import argparse
import csv
import random
import statistics
from dataclasses import dataclass, field


@dataclass
class Team:
    name: str
    mandate_fit: float      # 0..1, how closely the team's work matches the pool's mandate
    budget: float           # internal currency per period, used under the price rule
    is_agent: bool          # requests are filed by an AI agent rather than a person
    base_demand: float      # mean GPU-hours of genuinely useful work per period
    last_use: float = 0.0
    history: list = field(default_factory=list)


def make_teams(rng, n_teams, agent_share):
    teams = []
    for i in range(n_teams):
        teams.append(Team(
            name=f"team{i:02d}",
            mandate_fit=rng.uniform(0.1, 1.0),
            # budgets are deliberately uncorrelated with mandate fit
            budget=rng.lognormvariate(0.0, 0.8),
            is_agent=rng.random() < agent_share,
            base_demand=rng.uniform(5, 25),
        ))
    return teams


@dataclass
class Request:
    team: Team
    hours: float           # GPU-hours requested (reserved)
    useful: float          # GPU-hours the team would actually use
    submit_time: float     # earlier is better under fcfs
    bid: float             # willingness to pay per GPU-hour under price
    claimed_fit: float = 0.0  # mandate fit as stated in the request


MISREPORT = 0.0  # how far agents inflate their stated mandate fit (set by --misreport)


def make_requests(rng, teams, rule):
    reqs = []
    for t in teams:
        useful = max(0.0, rng.gauss(t.base_demand, t.base_demand * 0.3))
        if t.is_agent:
            # Agents file quickly and reserve speculatively: they over-ask,
            # and under a quota they learn to spend the quota to protect it.
            submit = rng.uniform(0.0, 0.1)
            over = rng.uniform(1.3, 2.0)
        else:
            submit = rng.uniform(0.0, 1.0)
            over = rng.uniform(1.0, 1.2)
        hours = useful * over
        bid = t.budget / max(hours, 1e-9) * (1.5 if t.is_agent else 1.0)
        claimed = min(1.0, t.mandate_fit + (MISREPORT if t.is_agent else 0.0))
        reqs.append(Request(t, hours, useful, submit, bid, claimed))
    return reqs


def allocate(rule, reqs, capacity, teams, reclaim=True):
    """Return dict team.name -> (reserved, used)."""
    out = {}
    remaining = capacity

    if rule == "quota":
        total_last = sum(t.last_use for t in teams) or 1.0
        for r in reqs:
            share = (r.team.last_use / total_last) if total_last > 1.0 else 1.0 / len(teams)
            quota = capacity * share
            reserved = quota  # quota is held whether or not it is needed
            # agents spend the whole quota to protect next period's share
            used = quota if r.team.is_agent else min(r.useful, quota)
            out[r.team.name] = (reserved, used)
        return out

    if rule == "fcfs":
        order = sorted(reqs, key=lambda r: r.submit_time)
    elif rule == "price":
        order = sorted(reqs, key=lambda r: r.bid, reverse=True)
    elif rule == "mandate":
        # the allocator only sees the stated fit, which agents may inflate
        order = sorted(reqs, key=lambda r: r.claimed_fit, reverse=True)
    else:
        raise ValueError(rule)

    for r in order:
        grant = min(r.hours, remaining)
        remaining -= grant
        out[r.team.name] = [grant, min(r.useful, grant)]

    if rule == "mandate" and reclaim:
        # Reclaim: holds not used within the window go back to the pool and are
        # offered, in mandate order, to teams whose useful work was not covered.
        freed = sum(g - u for g, u in out.values()) + remaining
        for r in order:
            g, u = out[r.team.name]
            out[r.team.name][0] = u  # release the idle part of the hold
            shortfall = r.useful - u
            if shortfall > 0 and freed > 0:
                extra = min(shortfall, freed)
                freed -= extra
                out[r.team.name] = [u + extra, u + extra]
    return {k: tuple(v) for k, v in out.items()}


def gini(xs):
    xs = sorted(xs)
    n = len(xs)
    s = sum(xs)
    if n == 0 or s == 0:
        return 0.0
    cum = sum((i + 1) * x for i, x in enumerate(xs))
    return (2 * cum) / (n * s) - (n + 1) / n


def run(rule, seed, periods, n_teams, agent_share, capacity_ratio):
    rng = random.Random(seed)
    teams = make_teams(rng, n_teams, agent_share)
    capacity = capacity_ratio * sum(t.base_demand for t in teams)
    for t in teams:
        t.last_use = t.base_demand
    m = {"utilisation": [], "mandate_value": [], "idle_reserved": [],
         "gini": [], "unmet_high_fit": []}
    for _ in range(periods):
        reqs = make_requests(rng, teams, rule)
        alloc = allocate(rule, reqs, capacity, teams)
        useful_by = {r.team.name: r.useful for r in reqs}
        reserved = sum(a[0] for a in alloc.values())
        # only work the team genuinely needed counts as value
        valuable = {k: min(a[1], useful_by[k]) for k, a in alloc.items()}
        used = sum(a[1] for a in alloc.values())
        m["utilisation"].append(min(used, capacity) / capacity)
        m["mandate_value"].append(
            sum(valuable[t.name] * t.mandate_fit for t in teams)
            / sum(useful_by[t.name] * t.mandate_fit for t in teams))
        m["idle_reserved"].append(max(reserved - used, 0) / capacity)
        m["gini"].append(gini([alloc[t.name][1] for t in teams]))
        hi = [t for t in teams if t.mandate_fit >= 0.7]
        need = sum(useful_by[t.name] for t in hi) or 1.0
        m["unmet_high_fit"].append(
            sum(max(useful_by[t.name] - valuable[t.name], 0) for t in hi) / need)
        for t in teams:
            t.last_use = alloc[t.name][1]
    return {k: statistics.mean(v) for k, v in m.items()}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--periods", type=int, default=200)
    p.add_argument("--seeds", type=int, default=20)
    p.add_argument("--teams", type=int, default=12)
    p.add_argument("--agent-share", type=float, default=0.5)
    p.add_argument("--misreport", type=float, default=0.0,
                   help="amount agents add to their stated mandate fit (0 to 1)")
    p.add_argument("--capacity-ratio", type=float, default=0.8,
                   help="pool size as a share of total mean useful demand")
    p.add_argument("--csv", help="also write the results table to this CSV file")
    a = p.parse_args()
    global MISREPORT
    MISREPORT = a.misreport
    rules = ["fcfs", "quota", "price", "mandate"]
    cols = ["utilisation", "mandate_value", "idle_reserved", "gini", "unmet_high_fit"]
    print(f"teams={a.teams} agent_share={a.agent_share} misreport={a.misreport} capacity_ratio={a.capacity_ratio} "
          f"periods={a.periods} seeds={a.seeds}")
    print(f"{'rule':<9}" + "".join(f"{c:>16}" for c in cols))
    rows = []
    for rule in rules:
        res = [run(rule, s, a.periods, a.teams, a.agent_share, a.capacity_ratio)
               for s in range(a.seeds)]
        row = {c: statistics.mean(r[c] for r in res) for c in cols}
        rows.append((rule, row))
        print(f"{rule:<9}" + "".join(f"{row[c]:>16.3f}" for c in cols))
    if a.csv:
        with open(a.csv, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["rule", "agent_share", "misreport", "capacity_ratio"] + cols)
            for rule, row in rows:
                w.writerow([rule, a.agent_share, a.misreport, a.capacity_ratio]
                           + [f"{row[c]:.4f}" for c in cols])


if __name__ == "__main__":
    main()

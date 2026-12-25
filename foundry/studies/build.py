"""Build both offline studies and their flat, auditable result tables."""

from __future__ import annotations

import argparse
from dataclasses import replace
import json
from math import erf, log, sqrt

from allocation import (BASE, CASES, COVER, DUE, EXTRA_BANK, FIT, HOURS, NO_OT,
                        OPENING, PRODUCTS, ROUTES, SILO, STANDARD, WEEKS,
                        flow, score, solve)
from benchmark import csv_text, write_or_verify
from risk import (ENVIRONMENTS, JOINT, LATER, PATHS, SEED, Samples, distributions,
                  evaluate, service_ceiling)
from verify import best_cost, minimum_bank, minimum_blocks


def compare_cycles():
    """Compare empirical CDFs and a moment-matched lognormal on two cutoffs."""
    train, test = (distributions(split).sum(1) for split in ("fit", "check"))
    result = []
    for i, p in enumerate(PRODUCTS):
        m, sd = (float(FIT[p.name][field]) for field in ("mean_days", "sd_days"))
        varlog = log(1 + (sd / m)**2)
        for w in (p.arrival, p.gate):
            t = w - 12
            empirical = train[i, :t].sum() / train[i].sum()
            check = test[i, :t].sum() / test[i].sum()
            normal = (log(7 * t) - log(m) + varlog / 2) / sqrt(varlog)
            lognormal = .5 * (1 + erf(normal / sqrt(2)))
            result.append(dict(part=p.name, week=w, days=7*t,
                               fit_pct=round(100*empirical, 3),
                               lognormal_pct=round(100*lognormal, 3),
                               later_pct=round(100*check, 3)))
    return result


def build_allocations():
    size = minimum_bank()
    blocks = minimum_blocks()
    if size != EXTRA_BANK.limits.bank:
        raise ValueError("The no-overtime reserve threshold has changed")
    plans, summary, actions, ledger = {}, [], [], []
    for c in CASES:
        plan = plans[c] = solve(c)
        expected = best_cost(c)
        if plan is None:
            if expected is not None or c != NO_OT:
                raise ValueError(f"Unexpected infeasibility for {c.key}")
            continue
        if expected is None or abs(score(plan, c) - expected) > .001:
            raise ValueError("Mismatch with discrete enumeration")
        receipts, shipped, stock, late = flow(plan)
        cash = plan.premium(c.limits)
        priced = score(plan, replace(c, price_delay=True))
        status = "overbooked" if c == SILO else "conditional" if c == EXTRA_BANK else "feasible"
        summary.append(dict(plan=c.key, label=c.title, status=status,
                            premium_usd=cash, delay_usd=round(priced-cash, 2),
                            score_usd=round(priced, 2), objective_usd=round(score(plan, c), 2),
                            late_die_weeks=int(late.sum()), terminal_stock=int(stock[:, -1].sum()),
                            starts=sum(plan.lots), pulled=sum(plan.shift), bank_k=sum(plan.bank),
                            litho_hours=round(float(plan.load[0]), 4),
                            etch_hours=round(float(plan.load[1]), 4),
                            litho_blocks=plan.blocks[0], etch_blocks=plan.blocks[1],
                            bank_cap_k=c.limits.bank, cover_pct=c.cushion_pct))
        for i, p in enumerate(PRODUCTS):
            actions.append(dict(plan=c.key, part=p.name, lots=plan.lots[i],
                                bank_k=plan.bank[i], pull=plan.shift[i], gate=p.gate,
                                stock_at_gate=int(stock[i, WEEKS.index(p.gate)]),
                                late_die_weeks=int(late[i].sum())))
            for j, week in enumerate(WEEKS):
                ledger.append(dict(plan=c.key, part=p.name, week=week,
                                   opening_net=int(stock[i, j-1] - late[i, j-1] if j else -OPENING[i]),
                                   due=int(DUE[i, j]), receipts=int(receipts[i, j]),
                                   shipped=int(shipped[i, j]), backlog=int(late[i, j]), stock=int(stock[i, j])))
    summary.append(dict.fromkeys(list(summary[0]), ""))
    summary[-1].update(plan=NO_OT.key, label=NO_OT.title, status="infeasible", bank_cap_k=NO_OT.limits.bank)
    data = dict(plans=summary, actions=actions, ledger=ledger, min_bank=size, min_blocks=blocks,
                base_hours=BASE.limits.hours, block_hours=BASE.limits.block_hours,
                slots=BASE.limits.shift, load=HOURS.round(5).tolist(),
                arrivals=[p.arrival for p in PRODUCTS], routes=list(ROUTES.values()))
    return plans, data


def build_risk(plans):
    summaries, parts, profile, ceilings, grid = [], [], [], [], []
    samples = Samples()
    # Held-out releases and a separate stream of yield and shock draws.
    later = Samples(seed=SEED + 1)
    for env in ENVIRONMENTS:
        draws = (later if env == LATER else samples).outcomes(env)
        ceiling = round(100 * service_ceiling(env), 5)
        ceilings.append(dict(environment=env.key, label=env.title, ceiling_pct=ceiling))
        reference = evaluate(BASE, plans[BASE], env, draws)
        for c in STANDARD:
            r = evaluate(c, plans[c], env, draws)
            summaries.append(r.summary(reference))
            parts.extend(r.part_summary())
            profile.extend(r.profile())
        if env == JOINT:
            for pct in range(21):
                c = replace(BASE, cushion_pct=pct)
                plan = solve(c)
                if plan is None:
                    raise ValueError("Infeasible coverage in the published sweep")
                if pct in (item.cushion_pct for item in COVER):
                    expected = next(plans[x] for x in COVER if x.cushion_pct == pct)
                    if expected != plan:
                        raise ValueError("Sensitivity grid did not reproduce featured policy")
                r = evaluate(c, plan, env, draws).summary(reference)
                grid.append(dict(cover_pct=pct, premium_usd=r["premium_usd"],
                                 p1_lots=plan.lots[0], p4_lots=plan.lots[1], p9_lots=plan.lots[2],
                                 p1_bank_k=plan.bank[0], p4_bank_k=plan.bank[1], p9_bank_k=plan.bank[2],
                                 all_clear_pct=r["all_clear_pct"],
                                 mean_score_usd=r["mean_score_usd"],
                                 cvar95_short_die=r["cvar95_short_die"]))
    return dict(risk=summaries, parts=parts, profile=profile, ceilings=ceilings,
                grid=grid, timing=compare_cycles(), paths=PATHS)


def outputs():
    plans, a = build_allocations()
    b = build_risk(plans)
    results = {}
    for folder, entries, fields in [
        ("allocation", a, ("plans", "actions", "ledger")),
        ("risk", b, ("risk", "parts", "profile", "ceilings", "grid", "timing")),
    ]:
        for key in fields:
            results[f"{folder}/{key}.csv"] = csv_text(entries[key])
        if folder == "risk":
            entries["plans"] = [p for p in a["plans"] if p["status"] == "feasible"]
        js = json.dumps(entries, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
        results[f"{folder}/data.js"] = f"window.STUDY = {js}\n"
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    write_or_verify(outputs(), parser.parse_args().check)

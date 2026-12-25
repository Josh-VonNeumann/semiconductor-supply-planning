"""Independent small-instance checks using integer lot enumeration, without HiGHS."""

from itertools import product
from math import ceil

from allocation import (DUE, FIXED, GATES, HOURS, OPENING, PRODUCTS, WEEKS,
                        BASE, NO_OT, Plan, cushion, score)


def release_options(case):
    """Enumerate starts and the least coverage needed for each start vector.

    Pull-ins have zero net effect by every gate. Extra bank cannot improve
    the objective for this particular order calendar. A block could reduce
    backlog in W14 and at most one later pre-arrival week under the gates.
    Even two weeks of the highest delay rate cost less than the block price.
    """
    limits = case.limits
    for lots in product(*(range(p.max_lots + 1) for p in PRODUCTS)):
        bank = []
        for i, p in enumerate(PRODUCTS):
            assert 2 * p.late_mills < p.bank_usd
            net = -int(OPENING[i])
            need = 0
            for j, w in enumerate(WEEKS):
                net += int(FIXED[i, j] - DUE[i, j])
                if w == p.arrival:
                    net += p.good * lots[i]
                if GATES[i, j]:
                    need = max(need, (cushion(p, case) if w == p.gate else 0) - net)
            bank.append(ceil(need / 1000))
        if any(q > p.bank_limit for q, p in zip(bank, PRODUCTS)):
            continue
        blocks = tuple(max(0, ceil((use - cap) / limits.block_hours - 1e-10))
                       for use, cap in zip(HOURS @ lots, limits.hours))
        if any(x > cap for x, cap in zip(blocks, limits.overtime)):
            continue
        yield lots, tuple(bank), blocks


def minimum_bank(case=NO_OT):
    return min(sum(bank) for _, bank, _ in release_options(case))


def minimum_blocks(case=BASE):
    return min(sum(blocks) for _, bank, blocks in release_options(case)
               if sum(bank) <= case.limits.bank)


def best_cost(case):
    shifts = [s for s in product(*(range(p.shift_limit + 1) for p in PRODUCTS))
              if sum(s) <= case.limits.shift]
    return min((score(Plan(lots, bank, shift, blocks), case)
                for lots, bank, blocks in release_options(case)
                if sum(bank) <= case.limits.bank for shift in shifts), default=None)

"""Retrospective matching only. These scales use evaluation-period outcomes."""

import numpy as np

from calibrate import write
from demand import cohort, prepare
from replay import shocks, simulate


def match_stock(panel, scales):
    base = scales["Local"] / 100
    output = []
    for gen, weeks in [(4, 52), (4, 13), (5, 13)]:
        keys = cohort(panel, gen, 52 if gen == 4 else 13)
        starts, orders, est, _ = prepare(panel, keys, align=True, weeks=weeks)
        paths = shocks(39 + gen)

        def score(i, multiplier):
            target = np.rint(est[i, 1] * multiplier).astype(np.int64)
            return simulate(orders, starts, target, paths)

        local = score(0, base)
        lo, hi = .05, 2.
        for _ in range(15):
            scale = (lo + hi) / 2
            match = score(2, scale)
            if match["stock"] < local["stock"]:
                lo = scale
            else:
                hi = scale
        assert abs(match["stock"] - local["stock"]) < .001
        output.append(dict(gen=gen, weeks=weeks, local_stock=local["stock"],
                           local_fill=local["fill"], local_hits=local["hits"],
                           age_scale_posthoc=scale, age_stock=match["stock"],
                           age_fill=match["fill"], age_hits=match["hits"]))
    write("equal_stock.csv", output)

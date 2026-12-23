"""Launch inventory replay with shared supply delays aligned by calendar week."""

import numpy as np

from demand import HISTORY, MODELS, P_LATE, WEEKS
import plan

N = 200
SCALES = range(90, 181)


def shocks(seed):
    return np.random.default_rng(seed).random((N, WEEKS)) < P_LATE


def simulate(orders, starts, target, paths, trace=None):
    """State arrays have axes for supply paths, SKUs and distribution centers."""
    horizon, n, d = target.shape
    assert horizon >= 13 and orders.shape == (HISTORY + horizon, n, d)
    assert np.all(target >= 0) and paths.dtype == bool
    r = len(paths)
    index = starts[None, :] + np.arange(horizon)[:, None]
    lag = paths[:, index].transpose(1, 0, 2)[..., None]
    sums = np.concatenate([np.zeros_like(orders[:1]), orders.cumsum(0)])
    avg = (sums[HISTORY:HISTORY + horizon] - sums[:horizon]) / HISTORY
    reserve = np.rint(avg).astype(np.int64)
    hand = np.broadcast_to(np.rint(2 * avg[0]).astype(np.int64), (r, n, d)).copy()
    delivery = np.zeros((4, r, n, d), dtype=np.int64)
    delivery[1] = reserve[0]
    balance = (hand + delivery[1]).sum(-1)
    lost = np.zeros((r, n), dtype=np.int64)
    moved = np.zeros(r, dtype=np.int64)
    stock = np.zeros_like(moved)
    for w, y in enumerate(orders[HISTORY:]):
        opening = hand + delivery[0]
        pending = delivery[1] + delivery[2]
        buy = np.maximum(0, target[w] - opening - pending)
        # An earlier delayed order and today's on-time order can arrive together.
        delivery[2] += np.where(lag[w], 0, buy)
        delivery[3] = np.where(lag[w], buy, 0)
        local = np.minimum(opening, y)
        sent, received = plan.cross_ship(opening, y, reserve[w])
        hand = opening - local - sent
        unmet = y - local - received
        assert np.all(hand >= 0) and np.all(unmet >= 0)
        assert np.all(sent.sum(-1) == received.sum(-1)) and np.all(sent <= opening // 10)
        balance += (buy - local - received).sum(-1)
        lost += unmet.sum(-1)
        moved += sent.sum((1, 2))
        stock += hand.sum((1, 2))
        if w == 12:
            early_loss, early_stock = lost.copy(), stock.copy()
        if trace is not None:
            trace.append(dict(w=w, opening=opening[0].copy(), pipeline=pending[0].copy(),
                              target=target[w], ordered=buy[0], late=lag[w, 0, :, 0].copy(),
                              orders=y, sent=sent[0], received=received[0], lost=unmet[0],
                              ending=hand[0]))
        delivery = np.roll(delivery, -1, axis=0)
        delivery[3] = 0

    final = hand + delivery.sum(0)
    np.testing.assert_array_equal(balance, final.sum(-1))
    y = orders[HISTORY:]
    total, q1 = y.sum(), y[:13].sum()
    if not q1 or np.any(y.sum((0, 2)) == 0):
        raise ValueError("Fill rates require a positive first-quarter and per-SKU volume.")
    fill = 1 - lost.sum(1) / total
    return dict(fill=fill.mean(), hits=int((fill >= .95).sum()), paths=r,
                stock=stock.mean() / total, fill13=1 - early_loss.sum(1).mean() / q1,
                stock13=early_stock.mean() / q1, cross=moved.mean() / total,
                end_position=final.sum((1, 2)).mean() * horizon / total,
                missed=lost.sum(1).mean(), mean_sku_fill=np.mean(1 - lost.mean(0) / y.sum((0, 2))))


def grid(prepared, seed, scales=SCALES):
    starts, orders, est, _ = prepared
    paths = shocks(seed)
    rows = []
    for i, model in enumerate(MODELS):
        for scale in scales:
            target = np.rint(est[i, 1] * (scale / 100)).astype(np.int64)
            rows.append(dict(model=model, scale=scale, **simulate(orders, starts, target, paths)))
    return rows


def best(rows, name=None):
    eligible = [r for r in rows if (name is None or r["model"] == name)
                and r["hits"] >= .9 * r["paths"]]
    return min(eligible, key=lambda r: (r["stock"], -r["hits"], -r["fill"]), default=None)

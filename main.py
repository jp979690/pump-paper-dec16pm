#!/usr/bin/env python3
"""Pump.fun 6H paper sprint: stricter proven-momentum entries.

Revision: README badges and bounty link added.

A coin must prove demand first: at least 14 trades seen
and at least 6 SOL of real quote reserves. Only then buy
once, 6% of 1 SOL (or the size cap when smaller), and
hold; the replay closes completed curves and flattens the rest
at the end. Richest proven curves first, caps and fees respected.
Passing on unproven coins is the whole edge.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bot  # noqa: E402

# Stake: 0.06 SOL per proven coin, once only.
STAKE_LAMPORTS = makefun_bot.LAMPORTS_PER_SOL * 6 // 100
MIN_BUY_LAMPORTS = makefun_bot.LAMPORTS_PER_SOL // 100
MIN_TRADES = 14
MIN_REAL_RESERVES = makefun_bot.LAMPORTS_PER_SOL * 6
MAX_SLIPPAGE_BPS = 10_000
decided = set()


def proven_score(curve):
    """Rank proven curves by reserves with a trade-count bonus.

    Reserves alone can be one whale; trades show breadth. The
    score multiplies reserves by a small factor per trade past
    the minimum, capped so breadth never outweighs depth by
    more than half. Richest-and-busiest curves buy first when
    slots or cash run short.
    """
    extra_trades = max(0, curve.trades - MIN_TRADES)
    bonus = 1.0 + min(extra_trades, 50) / 100.0
    return curve.real_quote_reserves * bonus


def worth_buying(curve):
    """A curve is proven only with both depth and breadth.

    Depth is real quote reserves on the curve; breadth is the
    trade count. Either alone is easy to fake or to luck into,
    together they mark a coin other people already want.
    """
    if curve is None or curve.complete:
        return False
    if curve.trades < MIN_TRADES:
        return False
    return curve.real_quote_reserves >= MIN_REAL_RESERVES


def on_batch(state, batch):
    caps = state.hello["caps"]
    tx = state.tx_fee_lamports()
    free = state.free_cash_lamports()
    slots = caps["max_open_positions"] - state.committed_position_count()
    orders = []
    proven = []
    for e in batch["events"]:
        mint = e["mint"]
        if mint in decided or mint in state.positions:
            continue
        curve = state.curves.get(mint)
        if worth_buying(curve):
            proven.append((proven_score(curve), mint))
    proven.sort(reverse=True)
    seen = set()
    for _reserves, mint in proven:
        if mint in seen:
            continue
        seen.add(mint)
        cap = state.max_buy_lamports(mint)
        if cap < MIN_BUY_LAMPORTS:
            continue
        decided.add(mint)
        amount = min(cap, STAKE_LAMPORTS)
        if len(orders) >= caps["max_orders_per_batch"] or slots <= 0:
            continue
        if free < amount + tx:
            continue
        orders.append({"side": "buy", "mint": mint,
                        "quote_lamports": amount,
                        "max_slippage_bps": MAX_SLIPPAGE_BPS})
        free -= amount + tx
        slots -= 1
    return orders


if __name__ == "__main__":
    makefun_bot.run(on_batch)

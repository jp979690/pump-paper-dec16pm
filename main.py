#!/usr/bin/env python3
"""
Revision: README badges and bounty link added.
Pump.fun 6H paper sprint: stricter proven-momentum entries.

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
        if curve is None or curve.complete:
            continue
        if curve.trades >= MIN_TRADES and curve.real_quote_reserves >= MIN_REAL_RESERVES:
            proven.append((curve.real_quote_reserves, mint))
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

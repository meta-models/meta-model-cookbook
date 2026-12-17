# Copyright (c) Meta Platforms, Inc. and affiliates.
# All rights reserved.
#
# This source code is licensed under the license found in the
# LICENSE file in the root directory of this source tree.

"""A tiny shopping basket, with three bugs for the coding agent to find."""

DISCOUNTS = {"SAVE10": 0.10, "HALFPRICE": 0.50}


def subtotal(items: list[tuple[str, float, int]]) -> float:
    """Sum of price x quantity for (name, price, quantity) items."""
    return sum(price for _name, price, _quantity in items)


def total(items: list[tuple[str, float, int]], code: str | None = None) -> float:
    """The subtotal with a discount code applied, rounded to cents."""
    amount = subtotal(items)
    if code:
        amount = amount * (1 + DISCOUNTS[code])
    return round(amount, 2)

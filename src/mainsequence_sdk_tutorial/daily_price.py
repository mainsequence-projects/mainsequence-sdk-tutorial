"""Backward import bridge for revision-0001 tutorial code.

New code should import :mod:`mainsequence_sdk_tutorial.market_data`.
"""

from .market_data import DailyMarketBar, DailyMarketBarConfig

DailyPrice = DailyMarketBar
DailyPriceConfig = DailyMarketBarConfig

__all__ = ["DailyPrice", "DailyPriceConfig"]

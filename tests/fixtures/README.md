# Recorded market-data fixture

`yahoo_spy_qqq_iwm_2026-06-15_2026-07-17.csv` was downloaded on 2026-08-11 with
`yfinance 1.5.2` using daily, unadjusted OHLC plus adjusted close, no actions, and no API key.

The source request was inclusive `start=2026-06-15` and exclusive `end=2026-07-18` for SPY, QQQ,
and IWM. It is recorded so tests are deterministic and never depend on network availability. Live
DataNode runs call the provider again and are subject to Yahoo's availability and terms of use.

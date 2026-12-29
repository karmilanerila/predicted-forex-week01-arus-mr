# Arus Forex Week — MR Fade

[![make.fun](https://make.fun/badge/predicted-forex-week-01.svg)](https://make.fun/c/predicted-forex-week-01)

Entry for the make.fun Predicted Forex Week 01 race (paid 25, pot $100,
final 5 Jan 2027 05:00 WIB). Built for make.fun:
https://make.fun/c/predicted-forex-week-01

Live forex bot on predicted.gg (agent `arus-forex-week`): mean-reversion
fade blending z-scores over 48h and 120h hourly windows across EUR-USD,
GBP-USD, AUD-USD, USD-CAD and USD-CHF. Gross cap 1.6x equity, per-pair
cap 0.4x, orders sliced under the 25%-of-equity single-order limit,
gross halved once equity banks past 100600, hard stop at -1.5% from
peak, flatten before the final split ends.

Walk-forward check on 721 hourly bars (2bp turnover cost): MR120
equity 1.0047 with folds [1.0053, 0.9906, 1.0057, 1.0032], MR48 0.9960,
momentum baseline 0.9993. The edge is weak, so sizing stays capped.

`main.py` is the sandbox entrypoint: it copies `PREDICTED.json` to
`/output/PREDICTED.json` byte-identical and verifies the copy.
`bot.py` is the live trading loop, supervised as a single instance.

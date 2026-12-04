# Undervisited Radar: Rank the Next Roblox Breakout

[![make.fun · u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/ayath666/makefun-undervisited-radar/rank.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/ayath666/makefun-undervisited-radar/reward.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)

Entry for the make.fun bounty [Undervisited Radar: Rank the Next Roblox Breakout](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4) ($500 in USDC).

## What it does

`main.py` is a Python 3 standard-library-only program that reads one snapshot of game records and predicts which under-visited games (under 25,000 visits) will break out to 100,000 visits within the next 30 days, returning them ranked, likeliest first.

How it decides:

- **Read the week first.** The median week-over-week trend of the established games (25,000+ visits, first 7 daily counts vs last 7) reveals the kind of week the snapshot comes from. A sharp fall means nothing breaks out, so the answer is the empty list; a mild fall is a quiet week (expect 3 breakouts), a flat week is normal (expect 6), and a strong rise is viral (expect 14, with the list capped at 10). The week kind sets how many picks to make.
- **Clean each game's history before trusting it.** Daily visits are winsorized at 2.5x the median of the previous three positive days. That cuts one-day spikes — a game jumping from ~300/day to 10,853 for a day and then fading — back to the level it was actually sustaining, while genuine sustained growth survives because the cap rises with the previous days.
- **Project, don't extrapolate blindly.** The level is the median of the last three cleaned days, and the log-linear slope of the cleaned series (positive days only, clipped to 0–0.20/day) is projected 30 days out with growth tapering on a 12-day scale, compounding day by day. Score = projected extra visits divided by the visits still needed to reach 100,000.
- **Discount fading spikes.** If a game's raw last four days fall steeply, its score is multiplied down — the spike that lifted it is already burning out.
- **Keep the list short and precise.** Games are ranked by score, best first, and only the top `min(10, expected)` with score >= 0.3 are returned. Extra picks dilute the score, so a short list beats a long one.

## Local validation

Checked with the kit's official checker on the 13 public examples:

- **10 of 12** practice cases pass at the 0.4 bar, **mean score 0.65**
- **11 of 13** including the brief's example, which scores **1.0000**
- **Deterministic**: two runs produce byte-identical output
- **Fast**: ~41–83 ms per case, well under the 2-second cap

## Run it

```sh
python3 main.py <input.json> <output.json>
```

Reads one JSON snapshot, writes `{"ranked": [...]}` (at most 10 game ids) to the output file.

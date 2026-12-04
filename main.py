#!/usr/bin/env python3
"""Undervisited Radar — rank the next Roblox breakout.

Reads one JSON snapshot (argv[1]) and writes {"ranked": [...]} (argv[2]):
at most 10 ids of games with under 25,000 visits that are likeliest to
reach 100,000 visits within the 30 days after the snapshot.

Method, in three parts:

1. Week kind. The median week-over-week trend of the established games
   (25,000+ visits, first 7 daily counts vs last 7) tells us what kind of
   week the snapshot comes from, which sets how many picks to make:
   a sharp fall means nothing breaks out (answer []), a mild fall is a
   quiet week (expect 3), flat is normal (expect 6), a strong rise is
   viral (expect 14, list capped at 10).

2. Winsorized projection. Each eligible game's daily visits are capped
   at 2.5x the median of the previous three positive days, which strips
   one-day spikes while keeping sustained growth. The level is the median
   of the last three cleaned days and the log-linear slope of the cleaned
   series (clipped to [0, 0.20]/day) is projected 30 days out with growth
   tapering on a 12-day scale. Score = projected extra visits /
   (100,000 - current visits): how much of the remaining gap the game
   is expected to close.

3. Fading-spike penalty. A game whose raw last four days fall steeply
   is a spike burning out, so its score is discounted.

Games are ranked by score, best first, and the top min(10, expected)
with score >= 0.3 are returned. A short precise list beats a long
diluted one.

Python 3.13 standard library only, no network, deterministic.
"""

import json
import math
import sys

ELIGIBLE_MAX = 25_000        # games at or above this are established, not picks
BREAKOUT_TARGET = 100_000    # visits a breakout must reach
HORIZON_DAYS = 30            # days after the snapshot
TAPER_DAYS = 12.0            # growth taper scale, in days
MAX_SLOPE = 0.20             # max daily log growth kept
MIN_SCORE = 0.3              # a pick must clear this to be listed
SPIKE_CAP = 2.5              # winsorize cap, x median of previous 3 positive days
FADE_SLOPE = -0.08           # raw last-4-days slope below this = fading spike


def median(values):
    """Median of a non-empty list of numbers."""
    ordered = sorted(values)
    n = len(ordered)
    mid = n // 2
    if n % 2:
        return ordered[mid]
    return (ordered[mid - 1] + ordered[mid]) / 2.0


def log_slope(series):
    """Least-squares slope of log(v) against day index, positive days only.

    Zero-visit days (games released under 14 days ago have 0s before
    their release) carry no growth information and are left out rather
    than smoothed in; with fewer than three positive days there is no
    slope to measure. Using log(v + 1) over all days instead badly
    distorts young games, whose leading zeros drag the fit down.
    """
    points = [(i, math.log(v)) for i, v in enumerate(series) if v > 0]
    if len(points) < 3:
        return 0.0
    n = len(points)
    mean_x = sum(p[0] for p in points) / n
    mean_y = sum(p[1] for p in points) / n
    num = sum((x - mean_x) * (y - mean_y) for x, y in points)
    den = sum((x - mean_x) ** 2 for x, _ in points)
    if den == 0:
        return 0.0
    return num / den


def winsorize(daily):
    """Cap each day at 2.5x the median of the previous three positive days.

    A one-day spike (e.g. ~300/day, then 10,853, then decaying) is cut
    back to the level the game was actually sustaining, while a genuine
    step up survives because the cap rises with the previous days.
    """
    cleaned = []
    positives = []  # positive raw values seen so far, oldest first
    for value in daily:
        if positives:
            recent = positives[-3:]
            cap = SPIKE_CAP * median(recent)
            cleaned.append(min(value, cap))
        else:
            cleaned.append(value)
        if value > 0:
            positives.append(value)
    return cleaned


def project_extra(level, slope):
    """Visits a game at `level` per day adds over the next 30 days.

    Each day the level compounds by (1 + slope * exp(-t / TAU)): growth
    starts at `slope` and decays with a 12-day time constant, so a fast
    grower keeps compounding early and then levels off instead of
    exploding forever. (The closed-form exp() version of this taper
    overstates the total for steep slopes and mis-ranks the fastest
    growers; the day-by-day product is the validated form.)
    """
    if level <= 0 or slope <= 0:
        return 0.0
    total = 0.0
    current = level
    for day in range(HORIZON_DAYS):
        current *= 1.0 + slope * math.exp(-day / TAPER_DAYS)
        total += current
    return total


def week_expectation(games):
    """How many breakouts to expect, from the established games' trend.

    For each established game, the relative change from its first 7
    daily counts to its last 7; the median across games is the week's
    trend. Returns (expected_breakouts, is_nothing_week).
    """
    trends = []
    for game in games:
        if game["visits"] < ELIGIBLE_MAX:
            continue
        daily = game["daily_visits"]
        if len(daily) < 14:
            # A shorter series (the brief's example has 7 days) cannot
            # give a first-7 vs last-7 trend; leave it out of the
            # week-kind vote instead of reading its empty second half
            # as a total collapse.
            continue
        first = sum(daily[:7])
        last = sum(daily[7:])
        if first <= 0:
            continue
        trends.append((last - first) / first)
    if not trends:
        return 6, False  # no established games: assume a normal week
    trend = median(trends)
    if trend < -0.10:
        return 0, True
    if trend < -0.015:
        return 3, False
    if trend < 0.08:
        return 6, False
    return 14, False


def score_game(game):
    """Projected-breakout score for one eligible game, or None to skip."""
    visits = game["visits"]
    if visits >= ELIGIBLE_MAX:
        return None
    daily = game["daily_visits"]
    cleaned = winsorize(daily)

    level = median(cleaned[-3:])
    if level <= 0:
        return None
    slope = log_slope(cleaned)
    if slope < 0.0:
        slope = 0.0
    elif slope > MAX_SLOPE:
        slope = MAX_SLOPE

    extra = project_extra(level, slope)
    gap = BREAKOUT_TARGET - visits
    score = extra / gap

    # Fading spike: raw last four days falling steeply means the spike
    # that lifted the game is already burning out.
    fade = log_slope(daily[-4:])
    if fade < FADE_SLOPE:
        score *= max(0.1, 1.0 + 4.0 * fade)

    return score


def rank(snapshot):
    games = snapshot.get("games", [])
    expected, nothing = week_expectation(games)
    if nothing:
        return []

    scored = []
    for game in games:
        score = score_game(game)
        if score is not None and score >= MIN_SCORE:
            scored.append((score, game["id"]))

    # Best score first; id breaks ties so the output is deterministic.
    scored.sort(key=lambda item: (-item[0], item[1]))
    limit = min(10, expected)
    return [game_id for _, game_id in scored[:limit]]


def main(argv):
    with open(argv[1], "r", encoding="utf-8") as handle:
        snapshot = json.load(handle)
    ranked = rank(snapshot)
    with open(argv[2], "w", encoding="utf-8") as handle:
        json.dump({"ranked": ranked}, handle)
        handle.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

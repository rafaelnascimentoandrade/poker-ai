#!/usr/bin/env python3
"""
summarize.py — reads JSONL logs produced by src/analytics.py and prints core KPIs.

Usage:
  python scripts/summarize.py --log-dir logs --out-json summary.json --out-csv decision_summary.csv

- Stdlib only.
- Gracefully handles missing fields (works with events-only logs).
- Ready for future fields (street, hole/board, HandSummary with result_bb, etc.).
"""
import argparse
import glob
import json
import math
import os
import re
import statistics
from collections import Counter, defaultdict
from typing import Dict, Iterable, Iterator, List, Optional, Tuple

Number = float


def read_jsonl(paths: List[str]) -> Iterator[dict]:
    for p in paths:
        try:
            with open(p, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        yield json.loads(line)
                    except Exception:
                        # skip corrupt lines
                        continue
        except FileNotFoundError:
            continue


_num = r"[-+]?\d+(?:\.\d+)?"


def parse_note_numbers(note: Optional[str]) -> Dict[str, float]:
    out: Dict[str, float] = {}
    if not note:
        return out
    for key in ("to_call", "natural_bet"):
        m = re.search(fr"{key}=({_num})", note)
        if m:
            try:
                out[key] = float(m.group(1))
            except Exception:
                pass
    return out


def safe_mean(xs: List[Number]) -> Optional[Number]:
    return round(statistics.mean(xs), 3) if xs else None


def safe_median(xs: List[Number]) -> Optional[Number]:
    return round(statistics.median(xs), 3) if xs else None


def percent(n: int, d: int) -> float:
    return round(100.0 * n / d, 2) if d else 0.0


def summarize_events(events_iter: Iterable[dict]) -> dict:
    actions = Counter()
    action_sizes: Dict[str, List[Number]] = defaultdict(list)
    notes_to_call: List[Number] = []
    notes_natbet: List[Number] = []
    modes = Counter()
    sessions = set()

    total_invested = 0.0

    total = 0
    for e in events_iter:
        total += 1
        a = (e.get("recommend") or "").lower() or "unknown"
        actions[a] += 1

        sz = e.get("size_bb")
        if isinstance(sz, (int, float)):
            action_sizes[a].append(float(sz))
            total_invested += float(sz)

        ml = f"{e.get('mode_prudence')}/{e.get('mode_predictability')}"
        modes[ml] += 1

        sid = e.get("session_id")
        if isinstance(sid, str):
            sessions.add(sid)

        # parse optional notes for to_call/natural_bet
        nums = parse_note_numbers(e.get("notes"))
        if "to_call" in nums:
            notes_to_call.append(nums["to_call"])
        if "natural_bet" in nums:
            notes_natbet.append(nums["natural_bet"])

    action_rates = {k: {"count": v, "pct": percent(v, total),
                        "avg_size_bb": safe_mean(action_sizes.get(k, [])),
                        "med_size_bb": safe_median(action_sizes.get(k, []))}
                    for k, v in actions.items()}

    sizes_all = [x for vs in action_sizes.values() for x in vs]

    out = {
        "sessions": sorted(sessions),
        "sessions_n": len(sessions),
        "decisions_n": total,
        "actions": action_rates,
        "avg_size_bb_all": safe_mean(sizes_all),
        "med_size_bb_all": safe_median(sizes_all),
        "total_invested_bb": round(total_invested, 3),
        "modes_mix": dict(modes),
        "notes_avg_to_call": safe_mean(notes_to_call),
        "notes_avg_natural_bet": safe_mean(notes_natbet),
    }
    return out


def summarize_hands(hands_iter: Iterable[dict]) -> dict:
    hands = 0
    bb_total = 0.0
    allin = 0
    showdowns = 0
    showdowns_won = 0
    durations_s: List[Number] = []

    for h in hands_iter:
        hands += 1
        bb_total += float(h.get("result_bb", 0.0))

        if h.get("allin_street"):
            allin += 1
        if h.get("went_to_showdown"):
            showdowns += 1
            # crude heuristic: positive result at showdown -> won showdown
            try:
                if float(h.get("result_bb", 0.0)) > 0:
                    showdowns_won += 1
            except Exception:
                pass

        try:
            st = float(h.get("started_ts", 0.0))
            ft = float(h.get("finished_ts", 0.0))
            if ft > st > 0:
                durations_s.append(ft - st)
        except Exception:
            pass

    bb_per_100 = round((bb_total / hands) * 100.0, 3) if hands else 0.0
    wtsd = percent(showdowns, hands)
    wsd = percent(showdowns_won, showdowns) if showdowns else 0.0
    dur_mean_s = safe_mean(durations_s)
    dur_median_s = safe_median(durations_s)
    hours = (sum(durations_s) / 3600.0) if durations_s else 0.0
    bb_per_hour = round(bb_total / hours, 3) if hours > 0 else None

    out = {
        "hands_n": hands,
        "bb_total": round(bb_total, 3),
        "bb_per_100": bb_per_100,
        "allin_spots": allin,
        "wtsd_pct": wtsd,             # went to showdown %
        "w$sd_pct": wsd,              # won $ at showdown % (approx.)
        "avg_hand_duration_s": dur_mean_s,
        "med_hand_duration_s": dur_median_s,
        "hours_played": round(hours, 3) if hours else 0.0,
        "bb_per_hour": bb_per_hour,
    }
    return out


def write_csv_action_summary(path: str, actions: Dict[str, dict]) -> None:
    import csv
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["action", "count", "pct", "avg_size_bb", "med_size_bb"])
        for action, stats in sorted(actions.items()):
            w.writerow([action, stats.get("count", 0), stats.get("pct", 0.0),
                        stats.get("avg_size_bb"), stats.get("med_size_bb")])


def main():
    ap = argparse.ArgumentParser(description="Summarize Poker-AI analytics JSONL logs (stdlib-only).")
    ap.add_argument("--log-dir", default="logs", help="Directory that contains events-*.jsonl and hands-*.jsonl")
    ap.add_argument("--out-json", default=None, help="If set, write a machine-readable JSON summary")
    ap.add_argument("--out-csv", default=None, help="If set, write a CSV for decision actions")
    args = ap.parse_args()

    events_paths = glob.glob(os.path.join(args.log_dir, "events-*.jsonl"))
    hands_paths = glob.glob(os.path.join(args.log_dir, "hands-*.jsonl"))

    events_summary = summarize_events(read_jsonl(events_paths))
    hands_summary = summarize_hands(read_jsonl(hands_paths))

    summary = {"events": events_summary, "hands": hands_summary}

    # Pretty print to stdout
    print(json.dumps(summary, indent=2, sort_keys=False))

    # Optional JSON dump
    if args.out_json:
        os.makedirs(os.path.dirname(args.out_json) or ".", exist_ok=True)
        with open(args.out_json, "w", encoding="utf-8") as f:
            json.dump(summary, f, indent=2)

    # Optional CSV dump
    if args.out_csv:
        write_csv_action_summary(args.out_csv, events_summary.get("actions", {}))


if __name__ == "__main__":
    main()

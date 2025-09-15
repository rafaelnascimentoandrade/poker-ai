# stdlib-only
from dataclasses import dataclass, asdict
from typing import List, Optional, Dict, Any
import json, os, time, uuid

@dataclass
class DecisionEvent:
    session_id: str
    hand_id: str
    ts: float
    street: str                 # 'preflop','flop','turn','river'
    pos: Optional[str]          # if you track it
    in_position: Optional[bool]
    hole: List[str]             # ['As','Kd']
    board: List[str]            # [] | 3 | 4 | 5 cards
    pot_bb: float
    stack_eff_bb: float
    spr: float
    players: int
    win_prob: float             # model’s win prob
    mode_prudence: str          # conservative/optimal/risky
    mode_predictability: str    # low/optimal/high
    invested_bb: float          # so far this hand
    recommend: str              # 'fold'|'call'|'bet'|'raise'|'allin'
    size_bb: float              # 0 if fold
    notes: Optional[str] = None # free text

@dataclass
class HandSummary:
    session_id: str
    hand_id: str
    started_ts: float
    finished_ts: float
    result_bb: float            # +/-
    went_to_showdown: bool
    allin_street: Optional[str] # if any
    cbet_f: Optional[bool]
    cbet_t: Optional[bool]
    cbet_r: Optional[bool]

class AnalyticsRecorder:
    def __init__(self, out_dir: str, session_tag: str, jsonl_rotate_mb: int = 64):
        os.makedirs(out_dir, exist_ok=True)
        self.session_id = f"{int(time.time())}-{session_tag}-{uuid.uuid4().hex[:8]}"
        self._events_path = os.path.join(out_dir, f"events-{self.session_id}.jsonl")
        self._hands_path  = os.path.join(out_dir, f"hands-{self.session_id}.jsonl")
        self._evt_bytes = 0
        self._rot_mb = max(4, jsonl_rotate_mb)

        meta = { "session_id": self.session_id, "created_ts": time.time(), "schema": 1 }
        with open(os.path.join(out_dir, f"session-{self.session_id}.json"), "w") as f:
            json.dump(meta, f)

    def log_decision(self, e: DecisionEvent):
        line = json.dumps(asdict(e), separators=(",", ":")) + "\n"
        with open(self._events_path, "a") as f:
            f.write(line)
            self._evt_bytes += len(line)
        if self._evt_bytes > self._rot_mb * 1024 * 1024:
            self._events_path = self._events_path.replace(".jsonl", f"-{int(time.time())}.jsonl")
            self._evt_bytes = 0

    def log_hand(self, h: HandSummary):
        with open(self._hands_path, "a") as f:
            f.write(json.dumps(asdict(h), separators=(",", ":")) + "\n")

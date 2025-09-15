# stdlib-only context for analytics logging across modules
from __future__ import annotations
import time, uuid
from typing import Any, Dict, List, Optional

try:
    from analytics import DecisionEvent, HandSummary
except Exception:  # if analytics.py not present, we no-op gracefully
    DecisionEvent = None
    HandSummary = None

# Global recorder set from main.py
_RECORDER = None  # type: ignore

# Per-hand context
_CTX: Dict[str, Any] = {
    "hand_id": None,
    "started_ts": None,
    "finished_ts": None,
    "street": None,
    "pos": None,
    "in_position": None,
    "hole": [],
    "board": [],
    "pot_bb": 0.0,
    "stack_eff_bb": 0.0,
    "spr": 0.0,
    "players": 2,
    "win_prob": None,   # percentage 0..100
    "invested_bb": 0.0,
    "mode_prudence": None,
    "mode_predictability": None,
}

def set_recorder(recorder) -> None:
    global _RECORDER
    _RECORDER = recorder

def begin_hand(mode_prudence: Optional[str]=None, mode_predictability: Optional[str]=None) -> str:
    """Start a new hand and return hand_id."""
    _CTX.update({
        "hand_id": uuid.uuid4().hex,
        "started_ts": time.time(),
        "finished_ts": None,
        "street": "preflop",
        "hole": [],
        "board": [],
        "pot_bb": 0.0,
        "stack_eff_bb": 0.0,
        "spr": 0.0,
        "players": _CTX.get("players", 2) or 2,
        "win_prob": None,
        "invested_bb": 0.0,
        "mode_prudence": mode_prudence or _CTX.get("mode_prudence"),
        "mode_predictability": mode_predictability or _CTX.get("mode_predictability"),
    })
    return _CTX["hand_id"]

def set_modes(prudence: Optional[str], predictability: Optional[str]) -> None:
    if prudence: _CTX["mode_prudence"] = prudence
    if predictability: _CTX["mode_predictability"] = predictability

def set_street(street: str) -> None:
    _CTX["street"] = street

def set_position(pos: Optional[str], in_position: Optional[bool]) -> None:
    _CTX["pos"] = pos
    _CTX["in_position"] = in_position

def set_players(n: int) -> None:
    try:
        _CTX["players"] = int(n)
    except Exception:
        pass

def set_stack_eff_bb(bb: float) -> None:
    try:
        _CTX["stack_eff_bb"] = float(bb)
    except Exception:
        pass

def set_pot_bb(bb: float) -> None:
    try:
        _CTX["pot_bb"] = float(bb)
    except Exception:
        pass

def add_invested_bb(delta_bb: float) -> None:
    try:
        _CTX["invested_bb"] = float(_CTX.get("invested_bb", 0.0)) + float(delta_bb)
    except Exception:
        pass

def set_win_prob(pct_0_100: float) -> None:
    try:
        _CTX["win_prob"] = float(pct_0_100)
    except Exception:
        pass

def _stringify_card(c: Any) -> str:
    # Best-effort conversion for different card representations
    try:
        # e.g., c.rank.name, c.suit.name
        r = getattr(getattr(c, "rank", None), "name", None) or getattr(getattr(c, "rank", None), "value", None) or getattr(c, "rank", None)
        s = getattr(getattr(c, "suit", None), "name", None) or getattr(getattr(c, "suit", None), "value", None) or getattr(c, "suit", None)
        if r is not None and s is not None:
            return f"{r}{str(s)[0].lower()}"
    except Exception:
        pass
    try:
        return str(c)
    except Exception:
        return "?"

def set_hole(cards: List[Any]) -> None:
    try:
        _CTX["hole"] = [_stringify_card(c) for c in cards][:2]
    except Exception:
        pass

def set_board(cards: List[Any]) -> None:
    try:
        _CTX["board"] = [_stringify_card(c) for c in cards][:5]
    except Exception:
        pass

def update_from_cards_obj(cards_obj: Any) -> None:
    """Convenience: read .hand and .table/.board if present."""
    try:
        if hasattr(cards_obj, "hand"):
            set_hole(list(getattr(cards_obj, "hand")))
        if hasattr(cards_obj, "table"):
            set_board(list(getattr(cards_obj, "table")))
        elif hasattr(cards_obj, "board"):
            set_board(list(getattr(cards_obj, "board")))
    except Exception:
        pass

def get_snapshot() -> Dict[str, Any]:
    """Return shallow copy of current context (for logging)."""
    return dict(_CTX)

def log_decision(action: str, size_bb: float, notes: Optional[str]=None) -> None:
    """Build a DecisionEvent and send to recorder, if available."""
    if not (_RECORDER and DecisionEvent):
        return
    snap = get_snapshot()
    try:
        evt = DecisionEvent(
            session_id=_RECORDER.session_id,
            hand_id=snap["hand_id"] or uuid.uuid4().hex,
            ts=time.time(),
            street=snap.get("street"),
            pos=snap.get("pos"),
            in_position=snap.get("in_position"),
            hole=snap.get("hole") or [],
            board=snap.get("board") or [],
            pot_bb=float(snap.get("pot_bb") or 0.0),
            stack_eff_bb=float(snap.get("stack_eff_bb") or 0.0),
            spr=float(snap.get("spr") or 0.0),
            players=int(snap.get("players") or 2),
            win_prob=snap.get("win_prob"),
            mode_prudence=str(snap.get("mode_prudence")) if snap.get("mode_prudence") is not None else None,
            mode_predictability=str(snap.get("mode_predictability")) if snap.get("mode_predictability") is not None else None,
            invested_bb=float(snap.get("invested_bb") or 0.0),
            recommend=action,
            size_bb=float(size_bb or 0.0),
            notes=notes
        )
        _RECORDER.log_decision(evt)
    except Exception:
        pass

def end_hand(result_bb: float, went_to_showdown: bool, allin_street: Optional[str]=None,
             cbet_f: Optional[bool]=None, cbet_t: Optional[bool]=None, cbet_r: Optional[bool]=None) -> None:
    """Log a HandSummary and close current hand."""
    if _RECORDER and HandSummary and _CTX.get("hand_id"):
        try:
            hs = HandSummary(
                session_id=_RECORDER.session_id,
                hand_id=_CTX["hand_id"],
                started_ts=float(_CTX.get("started_ts") or time.time()),
                finished_ts=time.time(),
                result_bb=float(result_bb or 0.0),
                went_to_showdown=bool(went_to_showdown),
                allin_street=allin_street,
                cbet_f=cbet_f, cbet_t=cbet_t, cbet_r=cbet_r,
            )
            _RECORDER.log_hand(hs)
        except Exception:
            pass
    # reset
    _CTX["finished_ts"] = time.time()
    _CTX["hand_id"] = None
    _CTX["invested_bb"] = 0.0

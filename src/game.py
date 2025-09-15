"""this module operates the game (patched with analytics hooks)"""
from cards import c_card_sets
from bets import make_bet, make_matg, make_first_matg
from exceptions import fold, all_in

# NEW: structured logging across the hand lifecycle
try:
    import session_ctx
except Exception:
    session_ctx = None  # type: ignore


def _log_outcome_and_end_hand():
    """Prompt user for outcome info and emit a HandSummary via session_ctx."""
    if not session_ctx:
        return
    # Result of this hand in big blinds (can be 0 if unknown)
    try:
        delta_str = input("Result of this hand in BB (negative for loss, 0 if unknown): ").strip() or "0"
        result_bb = float(delta_str)
    except Exception:
        result_bb = 0.0
    went = input("Went to showdown? [y/N]: ").strip().lower().startswith("y")
    # If you know it, you can change the line below to pass allin_street="flop"|"turn"|"river"
    session_ctx.end_hand(result_bb=result_bb, went_to_showdown=went)


def game(money, prudence, predictability):
    """main function, operates the game"""
    bet = 0

    # get cards to the hand
    cards = c_card_sets()

    # BEGIN HAND (preflop context)
    if session_ctx:
        # start new hand context and capture initial state
        session_ctx.begin_hand()
        session_ctx.set_street("preflop")
        session_ctx.set_stack_eff_bb(money)
        session_ctx.set_players(2)  # adjust if you track real # of opponents
        session_ctx.update_from_cards_obj(cards)

    # make first bet based on heuristic with cards in the hand (no complicated computations)
    try:
        current_bet = make_bet(make_first_matg(money, cards), money, prudence, predictability)
        money -= current_bet
        bet += current_bet
        if session_ctx:
            session_ctx.update_from_cards_obj(cards)  # keep context fresh
    except (fold, all_in):
        _log_outcome_and_end_hand()
        return

    # reveal 3 cards (FLOP) and make bet based on computations and betting heuristic
    cards.table_next_stage()
    if session_ctx:
        session_ctx.set_street("flop")
        session_ctx.update_from_cards_obj(cards)
    try:
        current_bet = make_bet(make_matg(money, bet, cards), money, prudence, predictability)
        money -= current_bet
        bet += current_bet
    except (fold, all_in):
        _log_outcome_and_end_hand()
        return

    # reveal 1 card (TURN) and make bet based on computations and betting heuristic
    cards.table_next_stage()
    if session_ctx:
        session_ctx.set_street("turn")
        session_ctx.update_from_cards_obj(cards)
    try:
        current_bet = make_bet(make_matg(money, bet, cards), money, prudence, predictability)
        money -= current_bet
        bet += current_bet
    except (fold, all_in):
        _log_outcome_and_end_hand()
        return

    # reveal 1 card (RIVER) and make bet based on computations and betting heuristic
    cards.table_next_stage()
    if session_ctx:
        session_ctx.set_street("river")
        session_ctx.update_from_cards_obj(cards)
    try:
        current_bet = make_bet(make_matg(money, bet, cards), money, prudence, predictability)
        money -= current_bet
        bet += current_bet
    except (fold, all_in):
        _log_outcome_and_end_hand()
        return

    print("total bet for this game is:", bet)

    # Normal end-of-hand path
    _log_outcome_and_end_hand()

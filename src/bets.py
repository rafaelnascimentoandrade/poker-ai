"""module for making bets"""
from math import ceil
import random

import colors
from calculations import calculate
from evaluation import check_pair
from exceptions import fold, all_in

# NEW: session context for structured logging across modules
try:
    import session_ctx
except Exception:
    session_ctx = None  # type: ignore


def set_recorder(recorder, mode_labels=None):
    """Backward-compatible shim. Called by main.py once at startup."""
    if session_ctx:
        try:
            session_ctx.set_recorder(recorder)
            if mode_labels:
                session_ctx.set_modes(mode_labels.get("prudence"), mode_labels.get("predictability"))
        except Exception:
            pass


def make_first_matg(money, cards):
    """
    for special situations, when I have only a little money
    to not be afraid to go to the all in
    """
    money += 10
    # batg = being able to give in percent
    batg = 0.01
    if check_pair(cards.hand):
        batg += 0.02
    for card in cards.hand:
        if card.rank.value > 10:
            batg += 0.03

    # matg = money being able to give
    matg = ceil(money * batg)
    return matg


def make_matg(money, old_bets, cards):
    """
    amplified matg
    when low chance I do not want to spend so much
    if I have high chance, I can spend safely
    1/5 of old bets included, when I already invested into this round, I do not want to lose it
    and I want to look confident
    """
    win_chance = calculate(cards)           # percentage 0..100
    matg = ceil(money * (win_chance / 100) ** 4 + old_bets / 5)

    # Update live context if available
    if session_ctx:
        try:
            session_ctx.update_from_cards_obj(cards)
            session_ctx.set_win_prob(win_chance)
            # stack effective (best-effort): the 'money' you input per round
            session_ctx.set_stack_eff_bb(money)
        except Exception:
            pass
    return matg


def make_bet(matg, money, prudence, predictability):
    """
    create natural bet based on maximum amount of money, that I am able to invest
    """
    # Register modes for logging
    if session_ctx:
        try:
            session_ctx.set_modes(prudence, predictability)
        except Exception:
            pass

    mean = ceil(prudence * matg)
    var = ceil(matg / predictability)
    natural_bet = round(random.gauss(mean, var))

    ans = ""
    bet = 0
    print(colors.BLUE + "Now it is time for betting", colors.NORMAL)
    print(colors.BLUE + "your money left:", money, colors.NORMAL)
    print("type type ok when betting is done or")
    print("type end if round is done")

    for _ in range(2):
        # this is only amount that I should add
        # if I already gave something, I will only add the rest
        ans = input(colors.RED + "ammount to add: " + colors.NORMAL).lower()

        while not ans.isnumeric():
            if ans == "end":
                # LOG fold via 'end'
                if session_ctx:
                    session_ctx.log_decision("fold", 0.0, notes="user typed 'end'")
                raise fold("end of the round, others probably fold")
            if ans == "ok":
                # user signals betting sequence done (no action to log here)
                return bet
            print("bet should be positive integer")
            ans = input(colors.RED + "ammount to add: " + colors.NORMAL).lower()

        ammount_to_call = int(ans)

        if ammount_to_call < natural_bet:
            # RAISE path
            bet += natural_bet
            if money - natural_bet > 0:
                print("raise:", natural_bet)
                if session_ctx:
                    session_ctx.log_decision("raise", float(natural_bet),
                                             notes=f"to_call={ammount_to_call}, natural_bet={natural_bet}")
                    session_ctx.add_invested_bb(float(natural_bet))
            else:
                print("all in")
                if session_ctx:
                    session_ctx.log_decision("allin", float(money),
                                             notes=f"to_call={ammount_to_call}, natural_bet={natural_bet}")
                    session_ctx.add_invested_bb(float(money))
                raise all_in("no betting needed")

        elif ammount_to_call <= matg:
            # CALL path
            bet += ammount_to_call
            if money - natural_bet > 0:
                print("call")
                if session_ctx:
                    session_ctx.log_decision("call", float(ammount_to_call),
                                             notes=f"to_call={ammount_to_call}, natural_bet={natural_bet}")
                    session_ctx.add_invested_bb(float(ammount_to_call))
            else:
                print("all in")
                if session_ctx:
                    session_ctx.log_decision("allin", float(money),
                                             notes=f"to_call={ammount_to_call}, natural_bet={natural_bet}")
                    session_ctx.add_invested_bb(float(money))
                raise all_in("no betting needed")
        else:
            print("fold")
            if session_ctx:
                session_ctx.log_decision("fold", 0.0, notes=f"to_call={ammount_to_call}, matg={matg}")
            raise fold("fold")

        # increase amount of money I am willing to give,
        # because I have already invested more into this round
        # so I do not want to lose it
        matg += ceil(bet * 0.3)
        # and remove from it money, that I have already gave
        matg -= bet

        # now I have to just check, what others raised or fold
        # I do not have right to raise bet anymore
        natural_bet = 0

    if ans == "end":
        if session_ctx:
            session_ctx.log_decision("fold", 0.0, notes="user typed 'end' after loop")
        raise fold("end of the round, others probably fold")
    return bet

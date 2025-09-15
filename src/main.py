"""main module for running the program"""
import sys
import argparse
import colors
from game import game
import hyperparameters

# analytics (stdlib-only)
try:
    from analytics import AnalyticsRecorder
except Exception as _e:
    AnalyticsRecorder = None  # graceful degrade

# Both bets and session_ctx will accept the recorder
import bets
try:
    import session_ctx
except Exception:
    session_ctx = None  # type: ignore


def parse_args(argv):
    p = argparse.ArgumentParser(
        description="Poker assistant",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    p.add_argument("prudence", choices=list(hyperparameters.PRUDENCE.keys()),
                   help="conservative | optimal | risky")
    p.add_argument("predictability", choices=list(hyperparameters.PREDICTABILITY.keys()),
                   help="low | optimal | high")
    p.add_argument("--log-dir", default="logs", help="where to write JSONL logs")
    p.add_argument("--session-tag", default="default", help="free text to tag this session")
    return p.parse_args(argv)


def main(argv=None):
    args = parse_args(argv if argv is not None else sys.argv[1:])

    prudence_label = args.prudence
    predictability_label = args.predictability

    # Resolve numeric hyperparams (existing behavior)
    prudence = hyperparameters.PRUDENCE[prudence_label]
    predictability = hyperparameters.PREDICTABILITY[predictability_label]

    # Init recorder (optional but recommended)
    recorder = None
    if AnalyticsRecorder is not None:
        recorder = AnalyticsRecorder(out_dir=args.log_dir, session_tag=args.session_tag)

    # Hand off the recorder to logging layers
    if recorder:
        bets.set_recorder(recorder, {
            "prudence": prudence_label,
            "predictability": predictability_label
        })
        if session_ctx:
            session_ctx.set_recorder(recorder)
            session_ctx.set_modes(prudence_label, predictability_label)

    print(colors.GREEN + "Welcome in poker assistant." + colors.NORMAL)
    print(colors.BLUE + """
This program plays poker for you, but requires your assistance.
You will be asked to share information about cards in your hand and on the table.
You will be also asked to share information about bets.
Program suppose only one opponent with strongest possible hand. But is able to play against multiple opponents.
""" + colors.NORMAL)

    try:
        # cycle, each round ask for money
        while True:
            money = input(colors.GREEN + "your money for this round: " + colors.NORMAL)
            if money.isnumeric():
                money = int(money)
                break
            print(colors.RED + "enter positive integer!" + colors.NORMAL)

        print(colors.GREEN + "OK!" + colors.NORMAL)

        # existing call
        game(money, prudence, predictability)

    except KeyboardInterrupt:
        print(colors.RED + "\nInterrupted, program about to end" + colors.NORMAL)

    print("program ends")


if __name__ == "__main__":
    main()

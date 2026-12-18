"""python3 -m unterrichtsassistent <werkzeug> [Argumente] | einrichten [--pruefe] | pfad [<werkzeug>]"""
import sys

import unterrichtsassistent as ua


def main() -> None:
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help"):
        print(__doc__)
        print("Werkzeuge:", " ".join(sorted(p.stem for p in ua.WERKZEUGE.glob("*.py") if p.stem != "pfade")))
        return
    name, sys.argv = sys.argv[1], [sys.argv[0], *sys.argv[2:]]
    if name == "pfad":
        print(ua.pfad(sys.argv[1]) if len(sys.argv) > 1 else ua.KERN)
        return
    if name == "einrichten":
        from unterrichtsassistent import einrichten
        sys.exit(einrichten.main(sys.argv[1:]))
    ua.weiterleiten("__main__", name)


if __name__ == "__main__":
    main()

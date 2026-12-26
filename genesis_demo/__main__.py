"""Run from a checkout with python -m genesis_demo."""

import argparse
from datetime import date

from .optimizer import solve
from .research import AS_OF, load, shortlist


def main():
    data = load()
    funds = {r["id"]: r["name"] for r in data["funds"]}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fund", choices=funds, default=next(iter(funds)), help=str(funds))
    parser.add_argument("--minimum", type=int, default=80, help="Identity threshold, 0–100")
    parser.add_argument("--as-of", type=date.fromisoformat, default=AS_OF)
    parser.add_argument("--engine", choices=["python", "pyrel"], default="python")
    parser.add_argument("--cap", type=int, default=1, help="Maximum prospects per consultant")
    args = parser.parse_args()
    leads = shortlist(data, args.fund, args.as_of, args.minimum, args.engine)
    print(f"{funds[args.fund]}  /  {args.as_of}  /  Fictional records")
    for rank, lead in enumerate(leads, 1):
        print(f"{rank:2}. {lead.name:32} {lead.score:2}   {' + '.join(lead.families)}")
        for pair in lead.links:
            print(f"    {pair['left_id']} ↔ {pair['right_id']}   {pair['score']}/100 · {pair['decision']}")
    plan = solve([r for lead in leads for r in lead.routes], max_per_consultant=args.cap)
    print(f"\nOutreach options  /  consultant cap {args.cap}  /  {plan['total_score']} points")
    for row in plan["selections"]:
        print(f"  {row['kind']} · {row['route']}  [{row['source_id']}]")
    print("Consultant associations are research leads. Introductions require confirmation.")


if __name__ == "__main__":
    main()

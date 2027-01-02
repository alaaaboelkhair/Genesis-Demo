"""Choose at most one outreach route per investor, subject to team capacity."""

from collections import Counter, defaultdict
from itertools import combinations


def _feasible(rows, limit, cap, minimum):
    counts = Counter(r["consultant"] for r in rows if r["consultant"])
    return (
        len(rows) <= limit
        and len({r["investor"] for r in rows}) == len(rows)
        and max(counts.values(), default=0) <= cap
        and sum(r["warm"] for r in rows) >= minimum
    )


def _enumerate(rows, limit, cap, minimum):
    """Exact reference solver for small examples without optional dependencies."""
    if len(rows) > 18:
        raise ImportError("Install highspy for more than 18 route options.")
    plans = (
        subset
        for size in range(minimum, min(limit, len(rows)) + 1)
        for subset in combinations(rows, size)
        if _feasible(subset, limit, cap, minimum)
    )
    return max(
        plans,
        key=lambda plan: (sum(r["score"] for r in plan), -sum(r["hops"] for r in plan)),
        default=None,
    )


def _highs(rows, limit, cap, minimum):
    from highspy import Highs, HighsModelStatus

    model = Highs()
    model.setOptionValue("output_flag", False)
    model.setOptionValue("mip_rel_gap", 0.0)
    model.setOptionValue("mip_abs_gap", 0.0)

    # One point must outweigh every possible saving in total hops.
    score_weight = 1 + limit * max(r["hops"] for r in rows)
    choices, warm = [], []
    investors, consultants = defaultdict(list), defaultdict(list)
    for i, row in enumerate(rows):
        x = model.addBinary(obj=row["score"] * score_weight - row["hops"], name=f"route_{i}")
        choices.append(x)
        investors[row["investor"]].append(x)
        if row["consultant"]:
            consultants[row["consultant"]].append(x)
        if row["warm"]:
            warm.append(x)

    model.addConstr(model.qsum(choices) <= limit, name="prospect_limit")
    for group in investors.values():
        model.addConstr(model.qsum(group) <= 1)
    for group in consultants.values():
        model.addConstr(model.qsum(group) <= cap)
    if minimum:
        model.addConstr(model.qsum(warm) >= minimum, name="warm_minimum")

    model.maximize()
    status = model.getModelStatus()
    if status == HighsModelStatus.kInfeasible:
        return None
    if status != HighsModelStatus.kOptimal:
        raise RuntimeError(f"HiGHS did not prove optimality ({model.modelStatusToString(status)})")
    return [r for r, x in zip(rows, model.getSolution().col_value) if x > 0.5]


def solve(options, max_prospects=3, max_per_consultant=1, min_warm=0):
    """Maximize total integer score, then minimize total hops.

    Each option supplies investor, route, consultant (empty for a direct
    route), score, hops and warm. The limit is a ceiling. A zero-score
    route may be left out unless needed to meet the warm minimum.
    """
    rows = list(options)
    for value in (max_prospects, max_per_consultant, min_warm):
        if type(value) is not int or value < 0:
            raise ValueError("Limits and minimums must be nonnegative integers")
    for r in rows:
        if type(r["score"]) is not int or type(r["hops"]) is not int or r["hops"] < 0:
            raise ValueError("Each route needs an integer score and a nonnegative integer hop count")
        if not r["investor"] or not r["route"] or type(r["warm"]) is not bool:
            raise ValueError("Each route needs an investor, a route description and a boolean warm flag")

    limit = min(max_prospects, len(rows))
    impossible = {"status": "infeasible", "selections": [], "total_score": 0}
    if min_warm > min(limit, len({r["investor"] for r in rows if r["warm"]})):
        return impossible
    if not limit:
        return {"status": "optimal", "selections": [], "total_score": 0}
    try:
        chosen = _highs(rows, limit, max_per_consultant, min_warm)
    except ModuleNotFoundError as exc:
        if exc.name != "highspy":
            raise
        chosen = _enumerate(rows, limit, max_per_consultant, min_warm)
    if chosen is None:
        return impossible
    if not _feasible(chosen, limit, max_per_consultant, min_warm):
        raise RuntimeError("The selected plan failed an independent constraint check")
    ranked = sorted(chosen, key=lambda r: (-r["score"], r["hops"], r["investor"]))
    return {"status": "optimal", "selections": ranked, "total_score": sum(r["score"] for r in ranked)}

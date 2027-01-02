"""Transparent candidate scoring and reversible, one-hop identity links."""

import re
from difflib import SequenceMatcher


def tokens(name):
    suffixes = {"inc", "ltd", "llc", "fund"}
    return [t for t in re.findall(r"\w+", name.casefold()) if t not in suffixes]


def compare(a, b):
    """Return review points and reasons. Points are not probabilities."""
    left, right = tokens(a["name"]), tokens(b["name"])
    if not left or not right:
        return 0, ["Insufficient name information"]
    ratio = SequenceMatcher(None, " ".join(left), " ".join(right)).ratio()
    if sorted(left) == sorted(right):
        score, reasons = 90, ["Same words after normalization"]
    else:
        score, reasons = round(85 * ratio), ["Name similarity"]
    if a["country"] and b["country"]:
        same = a["country"] == b["country"]
        score += 5 if same else -30
        reasons.append("Countries agree" if same else "Countries differ")
    groups = {"teachers", "police", "transit", "firefighters"}
    first, second = groups.intersection(left), groups.intersection(right)
    if first and second and first.isdisjoint(second):
        score = min(45, score)
        reasons.append("Different beneficiary groups")
    return max(0, score), reasons


def proposals(organizations, decisions=None):
    """Compare the two external sources against the CRM; retain plausible pairs."""
    decisions = decisions or {}
    crm = [r for r in organizations if r["source"] == "crm"]
    for external in organizations:
        if external["source"] == "crm":
            continue
        for internal in crm:
            points, reasons = compare(internal, external)
            if points < 40:
                continue
            pair = internal["id"], external["id"]
            yield dict(left_id=pair[0], right_id=pair[1], score=str(points),
                       decision=decisions.get(pair, "proposed"), reason=" · ".join(reasons))


def resolve(pairs, minimum):
    """One CRM parent per external record. Ambiguous best scores stay separate."""
    if not 0 <= minimum <= 100:
        raise ValueError("Minimum score must be between 0 and 100")
    by_record = {}
    for pair in pairs:
        status = pair["decision"]
        if status == "accepted" or (status == "proposed" and int(pair["score"]) >= minimum):
            by_record.setdefault(pair["right_id"], []).append(pair)
    links = {}
    for external, options in by_record.items():
        approved = [p for p in options if p["decision"] == "accepted"]
        if len(approved) > 1:
            raise ValueError(f"Conflicting approvals for {external}")
        best = max(int(p["score"]) for p in options)
        winners = approved or [p for p in options if int(p["score"]) == best]
        if len(winners) == 1:
            links[external] = winners[0]
    return links

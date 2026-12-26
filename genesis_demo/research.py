"""Build a shortlist and retain the exact observations behind each score."""

import csv
from calendar import monthrange
from collections import defaultdict, deque
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from .matching import proposals, resolve

DATA = Path(__file__).resolve().parents[1] / "data"
AS_OF = date(2026, 6, 1)
POINTS = {"CRM": 10, "Research": 20, "Mandate": 40}
ACTIVE = {"Prospecting", "Discovery", "Initial call"}


def load(folder=DATA, decisions=None):
    data = {}
    for table in ("funds", "organizations", "contacts", "pipeline", "documents", "opportunities"):
        with (folder / f"{table}.csv").open(encoding="utf-8", newline="") as src:
            data[table] = list(csv.DictReader(src))
    data["matches"] = list(proposals(data["organizations"], decisions))
    return data


def direct_facts(data, as_of):
    """Yield only evidence valid on the requested date."""
    year = as_of.year - 2
    since = as_of.replace(year=year, day=min(as_of.day, monthrange(year, as_of.month)[1]))
    for row in data["pipeline"]:
        if row["stage"] in ACTIVE:
            yield "CRM", row
    for row in data["opportunities"]:
        if (row["status"] == "open" and row["deadline"]
                and date.fromisoformat(row["deadline"]) >= as_of and float(row["fit"] or 0) >= 0.5):
            yield "Mandate", row
    for row in data["documents"]:
        if row["date"] and since <= date.fromisoformat(row["date"]) <= as_of:
            yield "Research", row


def evidence(data, as_of=AS_OF, minimum=80, engine="python"):
    """Both engines receive the same unambiguous review candidates."""
    links = resolve(data["matches"], minimum)
    if engine == "pyrel":
        from .ontology import evaluate
        return set(evaluate(dict(data, matches=list(links.values())), as_of, minimum))
    if engine != "python":
        raise ValueError("Choose python or pyrel")
    peers = defaultdict(set)
    for external, pair in links.items():
        crm = pair["left_id"]
        peers[external].add(crm)
        peers[crm].add(external)
    return {(key, row["fund_id"], family)
            for family, row in direct_facts(data, as_of)
            for key in peers[row["org_id"]] | {row["org_id"]}}


def shortest_path(edges, start, target):
    """One shortest directed path per origin, with cycle protection."""
    queue = deque([(start,)])
    visited = {start}
    while queue:
        path = queue.popleft()
        if path[-1] == target:
            return path
        for node in sorted(edges.get(path[-1], ())):
            if node not in visited:
                visited.add(node)
                queue.append((*path, node))
    return ()


@dataclass
class Lead:
    id: str
    name: str
    families: list[str]
    score: int
    facts: list[tuple[str, dict]]
    links: list[dict]
    routes: list[dict]


def routes_for(data, lead, names):
    """Direct contacts and consultant associations have different meanings."""
    edges, labels, origins = defaultdict(set), dict(names), {}
    for p in data["contacts"]:
        if p["org_id"] != lead.id:
            continue
        person = f"person:{p['id']}"
        labels[person] = p["name"]
        edges[person].add(lead.id)
        origins[person] = ("Contact", "", p["id"])
        if p["introducer"]:
            source = f"source:{p['id']}"
            labels[source] = p["introducer"]
            edges[source].add(person)
            origins[source] = ("Recorded introducer", "", p["id"])
    for family, fact in lead.facts:
        if family == "Research" and fact["consultant"]:
            firm = fact["consultant"]
            node = f"advisor:{fact['id']}"
            labels[node] = firm
            origins[node] = ("Consultant association", firm, fact["id"])
            edges[node].add(fact["org_id"])
            if fact["org_id"] != lead.id:
                edges[fact["org_id"]].add(lead.id)
    warm = any(family == "CRM" and r["health"] in {"Fresh", "Warm"} for family, r in lead.facts)
    for origin, (kind, consultant, source_id) in origins.items():
        path = shortest_path(edges, origin, lead.id)
        if path:
            # Collapse identical display labels while keeping both source IDs.
            display = [labels[k] for i, k in enumerate(path) if i == 0 or labels[k] != labels[path[i-1]]]
            yield dict(investor=lead.id, route=" → ".join(display), node_ids=path,
                       consultant=consultant, score=lead.score, hops=len(path) - 1,
                       warm=warm, kind=kind, source_id=source_id)


def shortlist(data, fund, as_of=AS_OF, minimum=80, engine="python"):
    """Prefer CRM display names. Never discard a standalone external record."""
    links = resolve(data["matches"], minimum)
    names = {r["id"]: r["name"] for r in data["organizations"]}
    if fund not in {r["id"] for r in data["funds"]}:
        raise ValueError("Unknown fund")
    families = defaultdict(set)
    for org, product, family in evidence(data, as_of, minimum, engine):
        if product == fund:
            families[org].add(family)
    closed = {r["org_id"] for r in data["pipeline"] if r["fund_id"] == fund
              and r["stage"] in {"Closed", "Committed", "Lost"}}
    facts = defaultdict(list)
    for family, row in direct_facts(data, as_of):
        if row["fund_id"] == fund:
            key = links.get(row["org_id"], {}).get("left_id", row["org_id"])
            facts[key].append((family, row))
    result = []
    for key, rows in facts.items():
        if key in closed or not families[key]:
            continue
        if families[key] != {family for family, _ in rows}:
            raise ValueError(f"Source citations disagree with evidence families for {key}")
        score = sum(POINTS[f] for f in families[key])
        used = sorted({r["org_id"] for _, r in rows} & links.keys())
        lead = Lead(key, names[key], sorted(families[key]), score, rows, [links[x] for x in used], [])
        lead.routes = list(routes_for(data, lead, names))
        result.append(lead)
    return sorted(result, key=lambda l: (-l.score, l.name, l.id))

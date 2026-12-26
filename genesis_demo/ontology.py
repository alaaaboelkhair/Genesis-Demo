"""Optional PyRel implementation of the evidence rules, using in-memory DuckDB.

Each organization ID identifies one source record. A link can carry evidence
across sources without merging the underlying organizations or their contacts.
"""

from calendar import monthrange
from datetime import date


def evaluate(data: dict, as_of: date, min_score: int = 80) -> list[tuple[str, str, str]]:
    """Return sorted, distinct (organization ID, fund ID, evidence family) triples.

    An empty result means no qualifying evidence. Research indicates a recent
    document about a fund theme, never a commitment to invest.
    """
    from importlib.metadata import version

    from relationalai.config import Config, DuckDBConnection
    from relationalai.semantics import Date, Float, Integer, Model, String
    from relationalai.semantics.std import datetime as dates

    if not 0 <= min_score <= 100:
        raise ValueError("min_score must be between 0 and 100")

    # The local schema keys changed between PyRel 1.x and 2.x.
    schemas = {"public_schema": "demo", "identity": {"internal_schema": "demo_internal"}}
    if version("relationalai").startswith("1."):
        schemas = {"schema": "demo", "meta_schema": "demo_internal"}
    config = Config(
        connections={"local": DuckDBConnection(path=":memory:")},
        default_connection="local",
        deployment={**schemas, "auto_deploy": True},
        model={"implicit_properties": False},
        oplog={"enabled": False},
    )
    m = Model("investor_research", config=config)
    Organization = m.Concept("Organization", identify_by={"id": String})
    Fund = m.Concept("Fund", identify_by={"id": String})
    Person = m.Concept("Person", identify_by={"id": String})
    Document = m.Concept("Document", identify_by={"id": String})
    Opportunity = m.Concept("Opportunity", identify_by={"id": String})
    PipelineEntry = m.Concept("PipelineEntry", identify_by={"id": String})

    def table(name, **schema):
        # Declare types even if the input file has no rows.
        def parse(value, dtype):
            if dtype is Integer:
                return int(value)
            if dtype is Float:
                return float(value) if value else None
            return value

        rows = [tuple(parse(row[key], dtype) for key, dtype in schema.items())
                for row in data[name]]
        return m.data(rows, columns=list(schema), schema=schema)

    orgs = table("organizations", id=String)
    funds = table("funds", id=String)
    people = table("contacts", id=String, org_id=String)
    entries = table("pipeline", id=String, org_id=String, fund_id=String, stage=String)
    docs = table("documents", id=String, org_id=String, fund_id=String, date=String)
    mandates = table("opportunities", id=String, org_id=String, fund_id=String,
                     status=String, deadline=String, fit=Float)
    pairs = table("matches", left_id=String, right_id=String, score=Integer, decision=String)
    m.define(
        Organization.new(id=orgs.id), Fund.new(id=funds.id), Person.new(id=people.id),
        Document.new(id=docs.id), Opportunity.new(id=mandates.id), PipelineEntry.new(id=entries.id),
    )

    # A contact is an affiliation. It cannot establish active CRM interest by itself.
    Person.employer = m.Property(f"{Person} works at {Organization:org}")
    PipelineEntry.stage = m.Property(
        f"{PipelineEntry} for {Organization:org} and {Fund:fund} has stage {String:stage}")
    Document.mentions = m.Relationship(
        f"{Document} covers {Organization:org} for {Fund:fund} on {Date:published}")
    Opportunity.assessment = m.Relationship(
        f"{Opportunity} for {Organization:org} and {Fund:fund} has status {String:status} "
        f"with deadline {Date:deadline} and fit {Float:fit}")
    org, peer = Organization.ref(), Organization.ref()
    fund = Fund.ref()
    m.where(Person.id == people.id, org.id == people.org_id).define(Person.employer(org))
    m.where(PipelineEntry.id == entries.id, org.id == entries.org_id, fund.id == entries.fund_id).define(
        PipelineEntry.stage(org, fund, entries.stage))
    m.where(Document.id == docs.id, org.id == docs.org_id, fund.id == docs.fund_id, docs.date != "").define(
        Document.mentions(org, fund, dates.date.fromisoformat(docs.date)))
    m.where(Opportunity.id == mandates.id, org.id == mandates.org_id,
            fund.id == mandates.fund_id, mandates.deadline != "").define(
        Opportunity.assessment(org, fund, mandates.status, dates.date.fromisoformat(mandates.deadline),
                               mandates.fit))

    # Explicit review decisions take precedence over the name-similarity threshold.
    Organization.link = m.Relationship(f"{Organization:left} can use facts from {Organization:right}")
    endpoints = m.where(org.id == pairs.left_id, peer.id == pairs.right_id)
    endpoints.where(pairs.decision == "accepted").define(org.link(peer), peer.link(org))
    endpoints.where(pairs.decision == "proposed", pairs.score >= min_score).define(
        org.link(peer), peer.link(org))

    Organization.direct = m.Relationship(f"{Organization} has direct {String:family} for {Fund}")
    Organization.evidence = m.Relationship(f"{Organization} has usable {String:family} for {Fund}")
    deadline, published, fit = Date.ref(), Date.ref(), Float.ref()
    year = as_of.year - 2
    since = as_of.replace(year=year, day=min(as_of.day, monthrange(year, as_of.month)[1]))
    for stage in ("Prospecting", "Discovery", "Initial call"):
        m.where(PipelineEntry.stage(org, fund, stage)).define(org.direct("CRM", fund))
    m.where(Opportunity.assessment(org, fund, "open", deadline, fit),
            deadline >= as_of, fit >= 0.5).define(org.direct("Mandate", fund))
    m.where(Document.mentions(org, fund, published),
            published >= since, published <= as_of).define(org.direct("Research", fund))

    # Use only the peer's direct evidence to avoid transitive chains of weak matches.
    family = String.ref()
    m.where(org.direct(family, fund)).define(org.evidence(family, fund))
    m.where(org.link(peer), peer.direct(family, fund)).define(org.evidence(family, fund))
    rows = m.where(org.evidence(family, fund)).select(
        org.id.alias("organization_id"), fund.id.alias("fund_id"), family.alias("family")
    ).to_df()
    return sorted(rows.itertuples(index=False, name=None))

# PE Demo

**Private-equity investor research with explainable entity matching, graph traversal and constrained optimization.**

An independent demo with fictional institutions, people and records. No client identity or confidential client data is included.

A single institution can appear under different names in a relationship database, a research note and an open investment mandate. I built this demo to answer two questions. Which institutions are worth investigating, and how could a team reach them?

[Try it locally](#run-it-locally) · [Explore the PyRel model](pe_demo/ontology.py) · [Inspect the optimizer](pe_demo/optimizer.py) · [Read the tests](tests)

![Investor shortlist with an evidence breakdown, proposed identity links and introduction paths](docs/preview.png)

This public edition runs locally on **entirely fictional data**. All names, relationships, documents, dates and scores were created for this example. No account, API key or database server is required.

## One missing letter changes the recommendation

The CRM lists **Larkhaven Retirement Trust**. A research note refers to **Larkhavn Retirement Trust**. The proposed link scores 83 out of 100. Changing the review threshold reveals exactly which evidence depends on that spelling difference.

| Identity threshold | Evidence attached to the CRM record | Research priority |
|---|---|---:|
| 80 | Active relationship, open mandate, research note | 70 |
| 90 | Active relationship, open mandate | 50 |

At 90, the research record remains visible on its own. The original contact and mandate stay with the CRM record. A reviewer can accept or reject the match and undo the decision during the session.

## Run it locally

The command-line demo uses the Python standard library. Python 3.13 is recommended.

```bash
git clone https://github.com/alaaaboelkhair/PE-Demo.git
cd PE-Demo
python3 -m pe_demo
python3 -m pe_demo --minimum 90
```

For the interactive Streamlit app and HiGHS solver, run the following in a virtual environment.

```bash
python3 -m pip install -r requirements.txt
python3 -m streamlit run app.py
```

In **Match review**, compare the teachers’ and police pension records from the same town. In **Outreach plan**, change the consultant cap from one to two. The best three-investor plan moves from **120 to 130 points** because a second institution can use the same adviser.

## How it works

| Component | Design decision |
|---|---|
| [Entity resolution](pe_demo/matching.py) | Compare normalized names and countries, penalize conflicting beneficiary groups and leave ties unresolved. Preserve each source ID. |
| [Evidence model](pe_demo/ontology.py) | Six PyRel concepts represent organizations, people, funds, opportunities, documents and pipeline entries. Allow evidence to cross one eligible identity link. |
| [Research and reach](pe_demo/research.py) | Screen by fund and date. Use breadth-first search to trace contacts, recorded introducers and consultant associations back to source rows. |
| [Outreach optimizer](pe_demo/optimizer.py) | Choose up to one route per investor. Maximize total priority, then minimize hops, subject to capacity and relationship constraints. |
| [Interface](app.py) | Let a reviewer inspect the evidence, change a decision and see its effect on the shortlist and plan. |

### Scoring and limits

Each qualifying source counts once. An open mandate with an unexpired deadline and an illustrative fit value of at least 0.50 adds **40** points. Research from the trailing 24 months adds **20**. An active pipeline entry adds **10**. A closed, committed or lost entry excludes that institution for the corresponding fund.

The [sample files](data) include fund tags, fit values and a fixed screening date of June 1, 2026 for reproducibility. Research priority is a heuristic. It does not estimate the probability of investment. Consultant associations are leads to verify, and a recent research note alone cannot establish available capital.

### Optional PyRel engine and verification

The default app uses Python. To evaluate the same evidence rules in a six-concept RelationalAI model backed by in-memory DuckDB, use the optional CLI engine.

```bash
python3 -m pip install "relationalai==2.4.0"
python3 -m pe_demo --engine pyrel
python3 -m unittest discover -s tests -v
```

Tests compare PyRel with the Python implementation and HiGHS with exhaustive search. Tests for missing optional packages skip automatically. Without HiGHS, the exact reference solver accepts up to 18 route options. The portfolio example uses small CSV files and session-local review decisions.

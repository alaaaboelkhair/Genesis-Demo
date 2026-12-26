"""Run locally with streamlit run app.py."""

from html import escape

import streamlit as st

from genesis_demo.optimizer import solve
from genesis_demo.research import AS_OF, POINTS, load, shortlist


def evidence_text(family, row):
    if family == "CRM":
        return f"{row['stage']} · {row['health']} relationship · {row['owner'] or 'Unassigned'}"
    if family == "Mandate":
        return f"{row['title']} · Fit {row['fit']} · Due {row['deadline']}"
    return f"{row['summary']} ({row['date']})"


def show_leads():
    if not leads:
        st.info("No institutions meet these filters.")
        return
    left, right = st.columns([1.38, 1], gap="large")
    with left:
        st.subheader("Investor shortlist")
        st.caption("Select a row to inspect its score, sources and routes.")
        rows = [{"Rank": i, "Institution": lead.name, "Evidence": " + ".join(lead.families),
                 "Points": lead.score} for i, lead in enumerate(leads, 1)]
        event = st.dataframe(rows, hide_index=True, on_select="rerun", selection_mode="single-row",
                             key=f"grid-{fund}-{minimum}-{day}-{len(history)}", width="stretch",
                             row_height=47, column_config={
                                 "Rank": st.column_config.NumberColumn(width=56),
                                 "Institution": st.column_config.TextColumn(width="medium"),
                                 "Evidence": st.column_config.TextColumn(width="medium"),
                                 "Points": st.column_config.NumberColumn(width=70)})
        st.caption("A qualifying mandate adds 40 points, recent research adds 20 and an active CRM entry adds 10. Each counts once.")
    with right:
        lead = leads[event.selection.rows[0] if event.selection.rows else 0]
        card = [
            f'<div class="case"><div class="case-head"><div>{escape(lead.name)}</div>'
            f'<div class="score">{lead.score} pts</div></div>',
            '<div class="facts">',
        ]
        for family, row in lead.facts:
            card.append(f'<p><strong>{family} · {POINTS[family]} pts</strong>'
                        f'<span class="tag">{escape(row["id"])}</span><br>'
                        f'{escape(evidence_text(family, row))}</p>')
        if lead.links:
            card.append('<h4>Identity links</h4>')
            for pair in lead.links:
                card.append(f'<div class="identity">{escape(names[pair["right_id"]])}'
                            f'<span>{int(pair["score"])}/100 · {escape(pair["decision"])}</span></div>')
        card.append('<h4>Ways to reach them</h4>')
        for route in lead.routes:
            card.append(f'<div class="route"><b>{escape(route["kind"])}</b> · {escape(route["route"])}</div>')
        if not lead.routes:
            card.append("No contact or adviser association recorded.")
        st.html("".join(card) + "</div></div>")


def show_matches():
    st.subheader("Match review")
    st.caption("Review a proposed link. Your decisions change the shortlist for this session only.")
    pairs = sorted(data["matches"], key=lambda p: -int(p["score"]))
    by_id = {(p["left_id"], p["right_id"]): p for p in pairs}
    key = st.selectbox("Candidate", list(by_id), format_func=lambda k:
                       f"{names[k[0]]} ↔ {names[k[1]]}  ·  {by_id[k]['score']}/100")
    pair = by_id[key]
    records = {r["id"]: r for r in data["organizations"]}
    for col, record in zip(st.columns(2), key):
        org = records[record]
        with col.container(border=True):
            st.caption(f"{org['source'].upper()} · {org['country'] or 'Country missing'} · {record}")
            st.subheader(org["name"])
    st.write(f"{pair['reason']}  ·  {pair['decision'].title()}")
    st.caption("Accept overrides the threshold. Reject keeps the records separate. Undo restores your previous decision.")
    accept, reject, undo, _ = st.columns([1, 1, 1, 4])
    decision = None
    if accept.button("Accept", type="primary", width="stretch"):
        decision = "accepted"
    if reject.button("Reject", width="stretch"):
        decision = "rejected"
    if undo.button("Undo", disabled=not history, width="stretch"):
        history.pop()
        st.rerun()
    if decision:
        history.append(((pair["left_id"], pair["right_id"]), decision))
        st.rerun()


def show_plan():
    st.subheader("Outreach plan")
    a, b, c = st.columns(3)
    limit = a.slider("Maximum investors", 1, 6, 3)
    cap = b.slider("Maximum per consultant", 0, 4, 1)
    warm = c.slider("Minimum fresh or warm relationships", 0, 6, 0)
    result = solve([option for lead in leads for option in lead.routes], limit, cap, warm)
    if result["status"] == "infeasible":
        st.warning("No plan satisfies all constraints. Try reducing the warm minimum or increasing capacity.")
    elif result["selections"]:
        st.write(f"**{result['total_score']} points** across {len(result['selections'])} institutions")
        st.dataframe([{"Institution": names[r["investor"]], "Route type": r["kind"],
                       "Route": r["route"], "Points": r["score"]} for r in result["selections"]],
                     hide_index=True, width="stretch")
    else:
        st.info("No routes available under these constraints.")


st.set_page_config(page_title="Genesis Demo · Investor research", layout="wide")
st.html("""<style>
.block-container {padding-top: 2.7rem; max-width: 1450px;}
[data-testid="stHeader"] {background: transparent;}
.case {background:white; border-radius:14px; border:1px solid #dfe5ed; overflow:hidden;}
.case-head {display:flex; justify-content:space-between; align-items:center; gap:15px; padding:18px 22px;
            background:#14375c; color:white; font-weight:650; font-size:18px; line-height:1.2;}
.score {background:#d3f3ee; color:#0a524c; padding:6px 10px; border-radius:7px; white-space:nowrap; font-size:15px;}
.facts {padding:16px 22px 19px; font-size:14px; line-height:1.44;}
.facts p {font-size:14px; margin:0 0 11px; color:#3c5169;}
.facts strong, .facts b {color:#15355d;}
.tag {float:right; color:#62758c; font-family:monospace; text-transform:uppercase; font-size:12px;}
.facts h4 {font-size:12px; text-transform:uppercase; letter-spacing:.1em; color:#245dc5; padding:13px 0 6px;
           margin:14px 0 0; border-top:1px solid #e5ebf4;}
.identity {display:flex; flex-wrap:wrap; gap:5px; justify-content:space-between; padding-top:4px;}
.identity span {color:#586f87;}
.route {margin-top:6px;}
[data-testid="stVerticalBlockBorderWrapper"] {background:white;}
h1, h3 {letter-spacing:-.035em;}
[data-testid="stMetricValue"] {font-weight:650;}
.brand {color:#245dc5; font-weight:750; font-size:13px; letter-spacing:.13em;}
</style><div class="brand">GENESIS &nbsp; / &nbsp; FICTIONAL PORTFOLIO</div>""")
st.title("Investor research")
history = st.session_state.setdefault("history", [])
data = load(decisions=dict(history))
names = {org["id"]: org["name"] for org in data["organizations"]}
funds = {f["id"]: f["name"] for f in data["funds"]}
a, b, c = st.columns([1.35, 1, 1.3], gap="large")
fund = a.selectbox("Fund", funds.keys(), format_func=funds.get)
day = b.date_input("Screening date", value=AS_OF)
minimum = c.slider("Minimum identity score", 50, 100, 80)
try:
    leads = shortlist(data, fund, day, minimum)
except ValueError as exc:
    st.error(str(exc))
    if st.button("Undo last review", disabled=not history):
        history.pop()
        st.rerun()
    st.stop()
overview, matches, plan = st.tabs(["Shortlist", "Match review", "Outreach plan"])
with overview:
    show_leads()
with matches:
    show_matches()
with plan:
    show_plan()
st.divider()
st.caption("Fictional data · Research signals do not establish available capital. Consultant associations require verification.")

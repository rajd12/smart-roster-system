import streamlit as st
import pandas as pd
from datetime import date
from db import get_conn

from engine.rules import load_rules_data, month_days, build_requirements
from engine.generator import build_offs
from engine.changes import coverage_gaps, suggest_fixes

st.set_page_config(page_title="Smart Roster", layout="wide")


@st.cache_data
def get_data():
    return load_rules_data()


@st.cache_data
def get_base_offs(year, month):
    return build_offs(get_data(), year, month)


data = get_data()
emps, procs = data["employees"], data["processes"]

# ---------- sidebar: choose month ----------
st.sidebar.title("Smart Roster")
year = st.sidebar.number_input("Year", 2024, 2030, 2026)
month = st.sidebar.selectbox(
    "Month", list(range(1, 13)), index=11,
    format_func=lambda m: date(2000, m, 1).strftime("%B"),
)
days = month_days(year, month)
isos = [d.isoformat() for d in days]
cols = [d.strftime("%d %a") for d in days]
reqs = build_requirements(data, days)

# ---------- offs = generated offs + leaves added in this session ----------
if "extra_leaves" not in st.session_state:
    st.session_state.extra_leaves = {}
base_offs, gen_warnings = get_base_offs(year, month)
offs = dict(base_offs)
offs.update({k: v for k, v in st.session_state.extra_leaves.items() if k[1] in isos})

SYM = {"LEAVE": "L", "COMP_OFF": "CO", "WEEKLY_OFF": "WO"}


def roster_df(eids):
    rows = [[SYM.get(offs.get((e, iso)), "✓") for iso in isos] for e in eids]
    return pd.DataFrame(rows, index=[emps[e]["name"] for e in eids], columns=cols)


def style_map(df, fn):
    s = df.style
    return s.map(fn) if hasattr(s, "map") else s.applymap(fn)




def coverage_df(pids):
    rows = {}
    for pid in pids:
        row = []
        for iso in isos:
            need = reqs.get((pid, iso), 0)
            if need == 0:
                row.append("closed")
            else:
                have = sum(1 for e in data["assigned"][pid] if (e, iso) not in offs)
                row.append(f"{have}/{need}")
        rows[procs[pid]["label"]] = row
    return pd.DataFrame(rows, index=cols).T


def roster_color(v):
    return {
        "L":  "background-color:#fde2e2; color:#7a1f1f; font-weight:600",
        "CO": "background-color:#e2ecfd; color:#1f3d7a; font-weight:600",
        "WO": "background-color:#e6e6e6; color:#333333; font-weight:600",
    }.get(v, "")


def coverage_color(v):
    if v == "closed":
        return "color:#888888"
    have, need = v.split("/")
    if int(have) < int(need):
        return "background-color:#f8b4b4; color:#7a1f1f; font-weight:600"
    return ""

def save_leave(emp_id, iso):
    conn = get_conn()
    exists = conn.execute(
        "SELECT 1 FROM leaves WHERE employee_id=? AND date=?", (emp_id, iso)
    ).fetchone()
    if not exists:
        conn.execute(
            "INSERT INTO leaves (employee_id, date, status) VALUES (?, ?, 'approved')",
            (emp_id, iso),
        )
        conn.commit()
    conn.close()
    st.cache_data.clear()      # reload data and regenerate the roster

@st.cache_data
def get_pods():
    conn = get_conn()
    rows = conn.execute("SELECT id, name, lead_employee_id FROM pods").fetchall()
    conn.close()
    return {r["id"]: {"name": r["name"], "lead": r["lead_employee_id"]} for r in rows}

st.caption("✓ working · WO weekly off · L leave · CO comp-off")
tabs = st.tabs(["Company", "Pod", "Brand", "Process", "Employee", "Conflicts & changes", "Manage"])
# ---------- Company ----------
with tabs[0]:
    st.subheader("Company-wide roster")
    st.dataframe(style_map(roster_df(list(emps)), roster_color), use_container_width=True)

# ---------- Pod ----------
# ---------- Pod ----------
with tabs[1]:
    pods = get_pods()
    pod = st.selectbox("Pod", list(pods), format_func=lambda p: pods[p]["name"])
    lead = pods[pod]["lead"]
    if lead in emps:
        st.write(f"Pod lead: **{emps[lead]['name']}**")
    members = [e for e, v in emps.items() if v["pod_id"] == pod]
    st.dataframe(style_map(roster_df(members), roster_color), use_container_width=True)
# ---------- Brand ----------
with tabs[2]:
    brands = sorted({p["brand"] for p in procs.values()})
    brand = st.selectbox("Brand", brands)
    pids = [p for p, v in procs.items() if v["brand"] == brand]
    for pid in pids:
        names = ", ".join(emps[e]["name"] for e in data["assigned"][pid]) or "nobody"
        st.write(f"**{procs[pid]['process']}** ({procs[pid]['calendar_type']}): {names}")
    st.write("Coverage (working / needed):")
    st.dataframe(style_map(coverage_df(pids), coverage_color), use_container_width=True)

# ---------- Process ----------
with tabs[3]:
    pid = st.selectbox("Process", list(procs), format_func=lambda p: procs[p]["label"])
    st.write("Coverage (working / needed):")
    st.dataframe(style_map(coverage_df([pid]), coverage_color), use_container_width=True)
    st.write("Assigned employees:")
    st.dataframe(style_map(roster_df(data["assigned"][pid]), roster_color), use_container_width=True)

# ---------- Employee ----------
with tabs[4]:
    eid = st.selectbox("Employee", list(emps), format_func=lambda e: emps[e]["name"])
    st.write("Handles: " + ", ".join(procs[p]["label"] for p in data["emp_procs"][eid]))
    st.dataframe(style_map(roster_df([eid]), roster_color), use_container_width=True)
    mine = [offs.get((eid, iso)) for iso in isos]
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Working days", sum(1 for x in mine if x is None))
    c2.metric("Weekly offs", mine.count("WEEKLY_OFF"))
    c3.metric("Leaves", mine.count("LEAVE"))
    c4.metric("Comp-offs", mine.count("COMP_OFF"))

# ---------- Conflicts & changes ----------
with tabs[5]:
    st.subheader("Add a leave and see the impact")
    c1, c2, c3, c4 = st.columns([2, 2, 1, 1])
    leave_emp = c1.selectbox("Employee", list(emps), format_func=lambda e: emps[e]["name"], key="le")
    leave_day = c2.selectbox("Date", isos, key="ld")
    if c3.button("Preview"):
        st.session_state.extra_leaves[(leave_emp, leave_day)] = "LEAVE"
        st.rerun()
    if c4.button("Approve & save"):
        save_leave(leave_emp, leave_day)
        st.session_state.extra_leaves = {}
        st.rerun()
    if st.session_state.extra_leaves and st.button("Clear previews"):
        st.session_state.extra_leaves = {}
        st.rerun()

    gaps = coverage_gaps(data, offs, days)
    st.metric("Coverage gaps", len(gaps))
    for w in gen_warnings:
        st.warning(w[1])
    for pid, iso, need, have in gaps[:50]:
        with st.expander(f"{iso} · {procs[pid]['label']} · needs {need}, has {have}"):
            for idea in suggest_fixes(data, offs, days, pid, iso):
                st.write("→ " + idea)
                # ---------- Manage ----------
with tabs[6]:
    def run_sql(sql, params):
        conn = get_conn()
        conn.execute(sql, params)
        conn.commit()
        conn.close()
        st.cache_data.clear()
        st.rerun()

    st.subheader("Assignments")
    m_emp = st.selectbox("Employee", list(emps), format_func=lambda e: emps[e]["name"], key="m_emp")
    current = data["emp_procs"][m_emp]
    st.write("Currently handles: " + (", ".join(procs[p]["label"] for p in current) or "nothing"))

    available = [p for p in procs if p not in current]
    if available:
        add_pid = st.selectbox("Add process", available, format_func=lambda p: procs[p]["label"], key="m_add")
        if st.button("Assign"):
            run_sql("INSERT OR IGNORE INTO assignments (employee_id, process_id) VALUES (?, ?)", (m_emp, add_pid))
    if current:
        rem_pid = st.selectbox("Remove process", current, format_func=lambda p: procs[p]["label"], key="m_rem")
        if st.button("Unassign"):
            run_sql("DELETE FROM assignments WHERE employee_id=? AND process_id=?", (m_emp, rem_pid))

    st.subheader("Comp-off")
    co_emp = st.selectbox("Employee ", list(emps), format_func=lambda e: emps[e]["name"], key="co_emp")
    co_day = st.selectbox("Date ", isos, key="co_day")
    if st.button("Add comp-off"):
        run_sql("INSERT INTO comp_offs (employee_id, date) VALUES (?, ?)", (co_emp, co_day))
import streamlit as st
import pandas as pd
from db import get_conn, init_db

init_db()
st.set_page_config(page_title="Roster Manager", layout="wide")
st.title("Smart Roster Management")

DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
CAL_LABELS = {
    "ALL_365": "365 days (incl. Sundays & holidays)",
    "ALL_EXCEPT_HOLIDAYS": "Every day except public holidays",
    "MON_SAT_NO_HOLIDAYS": "Mon-Sat (Sundays & holidays off)",
}


# ---------- helpers ----------
def q(sql, params=()):
    conn = get_conn()
    df = pd.read_sql_query(sql, conn, params=params)
    conn.close()
    return df


def run(sql, params=()):
    conn = get_conn()
    try:
        conn.execute(sql, params)
        conn.commit()
    finally:
        conn.close()


def delete_employee(emp_id):
    conn = get_conn()
    try:
        conn.execute("UPDATE pods SET lead_employee_id=NULL WHERE lead_employee_id=?", (emp_id,))
        for t in ["assignments", "leaves", "comp_offs", "roster"]:
            conn.execute(f"DELETE FROM {t} WHERE employee_id=?", (emp_id,))
        conn.execute("DELETE FROM employees WHERE id=?", (emp_id,))
        conn.commit()
    finally:
        conn.close()


def delete_process(proc_id):
    conn = get_conn()
    try:
        conn.execute("DELETE FROM assignments WHERE process_id=?", (proc_id,))
        conn.execute("DELETE FROM coverage_overrides WHERE process_id=?", (proc_id,))
        conn.execute("DELETE FROM processes WHERE id=?", (proc_id,))
        conn.commit()
    finally:
        conn.close()


tab_emp, tab_proc, tab_assign, tab_cal = st.tabs(
    ["Employees & Pods", "Brands & Processes", "Assignments", "Holidays, Leaves & Comp-offs"]
)

# =====================================================
# TAB 1: Employees & Pods
# =====================================================
with tab_emp:
    emps = q("""
        SELECT e.id, e.name, p.name AS pod, e.preferred_off_day,
               CASE WHEN p.lead_employee_id = e.id THEN 'Yes' ELSE '' END AS pod_lead
        FROM employees e LEFT JOIN pods p ON p.id = e.pod_id
        ORDER BY p.name, e.name
    """)
    emps["preferred_off"] = emps["preferred_off_day"].map(
        lambda x: DAYS[int(x)] if pd.notna(x) else "-")
    st.subheader(f"Employees ({len(emps)})")
    st.dataframe(emps[["id", "name", "pod", "pod_lead", "preferred_off"]],
                 use_container_width=True, hide_index=True)

    pods = q("SELECT id, name FROM pods ORDER BY name")
    pod_map = dict(zip(pods["id"], pods["name"]))

    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**Add employee**")
        with st.form("add_emp", clear_on_submit=True):
            name = st.text_input("Name")
            pod = st.selectbox("Pod", list(pod_map), format_func=lambda i: pod_map[i])
            pref = st.selectbox("Preferred weekly off", [None] + list(range(7)),
                                format_func=lambda d: "No preference" if d is None else DAYS[d])
            if st.form_submit_button("Add") and name.strip():
                run("INSERT INTO employees(name, pod_id, preferred_off_day) VALUES (?,?,?)",
                    (name.strip(), pod, pref))
                st.rerun()
    with c2:
        st.markdown("**Remove employee**")
        emp_map = dict(zip(emps["id"], emps["name"]))
        victim = st.selectbox("Employee", list(emp_map), format_func=lambda i: emp_map[i],
                              key="del_emp")
        if st.button("Delete employee"):
            delete_employee(victim)
            st.rerun()

    st.divider()
    st.subheader("Pods")
    pc1, pc2 = st.columns(2)
    with pc1:
        st.markdown("**Set pod lead**")
        with st.form("set_lead"):
            p_sel = st.selectbox("Pod", list(pod_map), format_func=lambda i: pod_map[i])
            l_sel = st.selectbox("Lead", list(emp_map), format_func=lambda i: emp_map[i])
            if st.form_submit_button("Save lead"):
                run("UPDATE pods SET lead_employee_id=? WHERE id=?", (l_sel, p_sel))
                run("UPDATE employees SET pod_id=? WHERE id=?", (p_sel, l_sel))
                st.rerun()
    with pc2:
        st.markdown("**Add pod**")
        with st.form("add_pod", clear_on_submit=True):
            pod_name = st.text_input("Pod name")
            if st.form_submit_button("Add pod") and pod_name.strip():
                run("INSERT OR IGNORE INTO pods(name) VALUES (?)", (pod_name.strip(),))
                st.rerun()

# =====================================================
# TAB 2: Brands & Processes
# =====================================================
with tab_proc:
    procs = q("""
        SELECT p.id, b.name AS brand, p.name AS process, p.calendar_type,
               p.min_staff, GROUP_CONCAT(e.name, ', ') AS employees
        FROM processes p
        JOIN brands b ON b.id = p.brand_id
        LEFT JOIN assignments a ON a.process_id = p.id
        LEFT JOIN employees e ON e.id = a.employee_id
        GROUP BY p.id ORDER BY b.name, p.name
    """)
    procs["operating_calendar"] = procs["calendar_type"].map(CAL_LABELS)
    st.subheader(f"Processes ({len(procs)})")
    st.dataframe(procs[["id", "brand", "process", "operating_calendar", "min_staff", "employees"]],
                 use_container_width=True, hide_index=True)

    brands = q("SELECT id, name FROM brands ORDER BY name")
    brand_map = dict(zip(brands["id"], brands["name"]))

    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**Add brand**")
        with st.form("add_brand", clear_on_submit=True):
            bname = st.text_input("Brand name")
            if st.form_submit_button("Add brand") and bname.strip():
                run("INSERT OR IGNORE INTO brands(name) VALUES (?)", (bname.strip(),))
                st.rerun()
    with c2:
        st.markdown("**Add process to a brand**")
        with st.form("add_proc", clear_on_submit=True):
            b_sel = st.selectbox("Brand", list(brand_map), format_func=lambda i: brand_map[i])
            pname = st.text_input("Process name (CS, ACC, NDR, Retention...)")
            cal = st.selectbox("Operating calendar", list(CAL_LABELS),
                               format_func=lambda c: CAL_LABELS[c])
            ms = st.number_input("Minimum staff per day", 1, 10, 1)
            if st.form_submit_button("Add process") and pname.strip():
                run("INSERT INTO processes(brand_id, name, calendar_type, min_staff) VALUES (?,?,?,?)",
                    (b_sel, pname.strip(), cal, int(ms)))
                st.rerun()

    st.divider()
    st.markdown("**Edit or delete a process**")
    proc_map = {r.id: f"{r.brand} - {r.process}" for r in procs.itertuples()}
    p_sel = st.selectbox("Process", list(proc_map), format_func=lambda i: proc_map[i], key="edit_proc")
    cur = procs[procs["id"] == p_sel].iloc[0]
    e1, e2, e3 = st.columns(3)
    new_cal = e1.selectbox("Calendar", list(CAL_LABELS), format_func=lambda c: CAL_LABELS[c],
                           index=list(CAL_LABELS).index(cur["calendar_type"]), key=f"cal_{p_sel}")
    new_ms = e2.number_input("Min staff", 1, 10, int(cur["min_staff"]), key=f"ms_{p_sel}")
    if e3.button("Update process"):
        run("UPDATE processes SET calendar_type=?, min_staff=? WHERE id=?",
            (new_cal, int(new_ms), p_sel))
        st.rerun()
    if e3.button("Delete process"):
        delete_process(p_sel)
        st.rerun()

# =====================================================
# TAB 3: Assignments
# =====================================================
with tab_assign:
    st.subheader("Who can work on which process")
    all_emps = q("SELECT id, name FROM employees ORDER BY name")
    emp_lookup = dict(zip(all_emps["id"], all_emps["name"]))
    p_sel = st.selectbox("Process", list(proc_map), format_func=lambda i: proc_map[i], key="assign_proc")
    current = q("SELECT employee_id FROM assignments WHERE process_id=?", (p_sel,))["employee_id"].tolist()
    chosen = st.multiselect("Assigned employees", list(emp_lookup), default=current,
                            format_func=lambda i: emp_lookup[i], key=f"assign_{p_sel}")
    if st.button("Save assignments"):
        conn = get_conn()
        conn.execute("DELETE FROM assignments WHERE process_id=?", (p_sel,))
        for e in chosen:
            conn.execute("INSERT INTO assignments(employee_id, process_id) VALUES (?,?)", (e, p_sel))
        conn.commit()
        conn.close()
        st.success("Saved")
        st.rerun()

# =====================================================
# TAB 4: Holidays, Leaves, Comp-offs
# =====================================================
with tab_cal:
    h1, h2, h3 = st.columns(3)

    with h1:
        st.subheader("Public holidays")
        st.dataframe(q("SELECT date, name FROM holidays ORDER BY date"),
                     use_container_width=True, hide_index=True)
        with st.form("add_hol", clear_on_submit=True):
            hd = st.date_input("Date", key="hol_date")
            hn = st.text_input("Holiday name")
            if st.form_submit_button("Add holiday"):
                run("INSERT OR REPLACE INTO holidays(date, name) VALUES (?,?)", (hd.isoformat(), hn))
                st.rerun()
        hol_dates = q("SELECT date FROM holidays ORDER BY date")["date"].tolist()
        if hol_dates:
            del_h = st.selectbox("Remove holiday", hol_dates)
            if st.button("Delete holiday"):
                run("DELETE FROM holidays WHERE date=?", (del_h,))
                st.rerun()

    with h2:
        st.subheader("Leaves")
        leaves = q("""SELECT l.id, e.name AS employee, l.date FROM leaves l
                      JOIN employees e ON e.id = l.employee_id ORDER BY l.date""")
        st.dataframe(leaves, use_container_width=True, hide_index=True)
        with st.form("add_leave", clear_on_submit=True):
            le = st.selectbox("Employee", list(emp_lookup), format_func=lambda i: emp_lookup[i])
            ld = st.date_input("Leave date", key="leave_date")
            if st.form_submit_button("Add leave"):
                run("INSERT INTO leaves(employee_id, date) VALUES (?,?)", (le, ld.isoformat()))
                st.rerun()
        if len(leaves):
            del_l = st.selectbox("Remove leave (id)", leaves["id"].tolist())
            if st.button("Delete leave"):
                run("DELETE FROM leaves WHERE id=?", (int(del_l),))
                st.rerun()

    with h3:
        st.subheader("Comp-offs")
        comps = q("""SELECT c.id, e.name AS employee, c.date FROM comp_offs c
                     JOIN employees e ON e.id = c.employee_id ORDER BY c.date""")
        st.dataframe(comps, use_container_width=True, hide_index=True)
        with st.form("add_comp", clear_on_submit=True):
            ce = st.selectbox("Employee", list(emp_lookup), format_func=lambda i: emp_lookup[i],
                              key="comp_emp")
            cd = st.date_input("Comp-off date", key="comp_date")
            if st.form_submit_button("Add comp-off"):
                run("INSERT INTO comp_offs(employee_id, date) VALUES (?,?)", (ce, cd.isoformat()))
                st.rerun()
        if len(comps):
            del_c = st.selectbox("Remove comp-off (id)", comps["id"].tolist())
            if st.button("Delete comp-off"):
                run("DELETE FROM comp_offs WHERE id=?", (int(del_c),))
                st.rerun()
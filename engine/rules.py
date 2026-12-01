import calendar
from datetime import date

from db import get_conn


# ---------------------------------------------------------
# Loading data
# ---------------------------------------------------------
def load_rules_data():
    """Read everything the engine needs from the database in one go."""
    conn = get_conn()

    holidays = {r["date"]: r["name"] for r in conn.execute("SELECT date, name FROM holidays")}

    processes = {}
    for r in conn.execute("""
        SELECT p.id, p.name, p.calendar_type, p.min_staff, b.name AS brand
        FROM processes p JOIN brands b ON b.id = p.brand_id
    """):
        processes[r["id"]] = {
            "id": r["id"],
            "label": f"{r['brand']} - {r['name']}",
            "brand": r["brand"],
            "process": r["name"],
            "calendar_type": r["calendar_type"],
            "min_staff": r["min_staff"],
        }

    employees = {}
    for r in conn.execute("SELECT id, name, pod_id, preferred_off_day FROM employees"):
        employees[r["id"]] = dict(r)

    assigned = {pid: [] for pid in processes}   # process -> [employee ids]
    emp_procs = {eid: [] for eid in employees}  # employee -> [process ids]
    for r in conn.execute("SELECT employee_id, process_id FROM assignments"):
        assigned[r["process_id"]].append(r["employee_id"])
        emp_procs[r["employee_id"]].append(r["process_id"])

    overrides = {(r["process_id"], r["date"]): r["min_staff"]
                 for r in conn.execute("SELECT process_id, date, min_staff FROM coverage_overrides")}

    unavailable = {}  # (employee_id, date) -> reason
    for r in conn.execute("SELECT employee_id, date FROM leaves WHERE status='approved'"):
        unavailable[(r["employee_id"], r["date"])] = "LEAVE"
    for r in conn.execute("SELECT employee_id, date FROM comp_offs"):
        unavailable[(r["employee_id"], r["date"])] = "COMP_OFF"

    conn.close()
    return {
        "holidays": holidays,
        "processes": processes,
        "employees": employees,
        "assigned": assigned,
        "emp_procs": emp_procs,
        "overrides": overrides,
        "unavailable": unavailable,
    }


# ---------------------------------------------------------
# Calendar rules (the BRAND side)
# ---------------------------------------------------------
def month_days(year, month):
    n = calendar.monthrange(year, month)[1]
    return [date(year, month, d) for d in range(1, n + 1)]


def is_operating_day(calendar_type, d, holidays):
    """Does a process with this calendar need to run on date d?"""
    is_holiday = d.isoformat() in holidays
    if calendar_type == "ALL_365":
        return True
    if calendar_type == "ALL_EXCEPT_HOLIDAYS":
        return not is_holiday
    if calendar_type == "MON_SAT_NO_HOLIDAYS":
        return d.weekday() != 6 and not is_holiday   # 6 = Sunday
    raise ValueError(f"Unknown calendar type: {calendar_type}")


def required_staff(proc, d, data):
    """How many people must be working this process on date d (0 = closed)."""
    key = (proc["id"], d.isoformat())
    if key in data["overrides"]:          # a manual override always wins
        return data["overrides"][key]
    if is_operating_day(proc["calendar_type"], d, data["holidays"]):
        return proc["min_staff"]
    return 0


def build_requirements(data, days):
    """{(process_id, 'YYYY-MM-DD'): people_needed} - only days that need cover."""
    reqs = {}
    for pid, proc in data["processes"].items():
        for d in days:
            need = required_staff(proc, d, data)
            if need > 0:
                reqs[(pid, d.isoformat())] = need
    return reqs


# ---------------------------------------------------------
# Employee side
# ---------------------------------------------------------
def employee_demand(data, emp_id, d, reqs):
    """Processes assigned to this employee that need cover on date d."""
    return [pid for pid in data["emp_procs"][emp_id] if (pid, d.isoformat()) in reqs]


def fixed_unavailability(data, days):
    """Leaves and comp-offs that fall inside the given days."""
    wanted = {d.isoformat() for d in days}
    return {k: v for k, v in data["unavailable"].items() if k[1] in wanted}


# ---------------------------------------------------------
# Structural checks (problems no roster could ever fix)
# ---------------------------------------------------------
def static_checks(data):
    """Return a list of (severity, message) for impossible setups."""
    issues = []
    for pid, proc in data["processes"].items():
        n = len(data["assigned"][pid])
        label = proc["label"]
        if n == 0:
            issues.append(("ERROR", f"{label}: no employee assigned."))
        elif n < proc["min_staff"]:
            issues.append(("ERROR", f"{label}: needs {proc['min_staff']} staff but only {n} assigned."))
        elif proc["calendar_type"] != "MON_SAT_NO_HOLIDAYS" and n <= proc["min_staff"]:
            issues.append(("ERROR",
                f"{label}: runs 7 days a week with {n} assigned for {proc['min_staff']} required, "
                f"so nobody can ever take a weekly off. Assign another person."))
    return issues
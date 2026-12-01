from datetime import date
from engine.rules import (
    load_rules_data, month_days, build_requirements, employee_demand,
)
from engine.generator import build_offs


def coverage_gaps(data, offs, days):
    """[(process_id, iso, needed, working)] for every uncovered process-day."""
    reqs = build_requirements(data, days)
    gaps = []
    for (pid, iso), need in reqs.items():
        working = [e for e in data["assigned"][pid] if (e, iso) not in offs]
        if len(working) < need:
            gaps.append((pid, iso, need, len(working)))
    return sorted(gaps, key=lambda g: (g[1], g[0]))


def apply_leave(offs, emp_id, iso):
    new = dict(offs)
    new[(emp_id, iso)] = "LEAVE"
    return new


def suggest_fixes(data, offs, days, pid, iso, top=3):
    """Ranked ideas for fixing one uncovered process-day."""
    reqs = build_requirements(data, days)
    d = date.fromisoformat(iso)
    emps = data["employees"]
    ideas = []

    # 1. Cheapest fix: an assigned employee whose WEEKLY OFF is on this day
    for e in data["assigned"][pid]:
        if offs.get((e, iso)) == "WEEKLY_OFF":
            ideas.append(f"Move {emps[e]['name']}'s weekly off to another day that week")

    # 2. Backup: someone not assigned to this process who is working that day
    off_pods = {emps[e]["pod_id"] for e in data["assigned"][pid] if (e, iso) in offs}
    backups = []
    for e, emp in emps.items():
        if e in data["assigned"][pid] or (e, iso) in offs:
            continue
        load = len(employee_demand(data, e, d, reqs))
        same_pod = emp["pod_id"] in off_pods
        backups.append((not same_pod, load, emp["name"], same_pod))
    backups.sort()
    for _, load, name, same_pod in backups[:top]:
        pod_txt = "same pod" if same_pod else "other pod"
        ideas.append(f"Backup: {name} ({pod_txt}, already covering {load} process(es) that day)")

    return ideas


if __name__ == "__main__":
    data = load_rules_data()
    days = month_days(2026, 12)
    offs, _ = build_offs(data, 2026, 12)
    print("Gaps before change:", len(coverage_gaps(data, offs, days)))

    # Change: Sneha Iyer (sole cover of Velvet Skincare - NDR) takes leave on a working day
    sneha = next(e for e, v in data["employees"].items() if v["name"] == "Sneha Iyer")
    reqs = build_requirements(data, days)
    pid = next(p for p, v in data["processes"].items() if v["label"] == "Velvet Skincare - NDR")
    iso = next(d.isoformat() for d in days
               if (pid, d.isoformat()) in reqs and (sneha, d.isoformat()) not in offs)

    new_offs = apply_leave(offs, sneha, iso)
    print(f"\nSneha Iyer applies for leave on {iso}")
    for gpid, giso, need, has in coverage_gaps(data, new_offs, days):
        print(f"  GAP {giso} {data['processes'][gpid]['label']}: needs {need}, has {has}")
        for idea in suggest_fixes(data, new_offs, days, gpid, giso):
            print("     ->", idea)
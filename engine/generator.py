from collections import Counter, defaultdict
from engine.rules import (
    load_rules_data, month_days, build_requirements, fixed_unavailability,
)


def preferred_weekday(emp):
    off = emp.get("preferred_off_day")
    return off if isinstance(off, int) else None   # 0 = Monday ... 6 = Sunday


def plan_weekly_offs(data, days, reqs, unavailable):
    """
    One weekly off per employee per week: preferred day first, otherwise the
    least-crowded day where every process they cover stays staffed.
    Returns ({(emp_id, iso): 'WEEKLY_OFF'}, warnings)
    """
    offs, warnings = {}, []
    blocked = set(unavailable.keys())
    offs_per_day = Counter()

    def can_take_off(eid, iso):
        for pid in data["emp_procs"][eid]:
            need = reqs.get((pid, iso), 0)
            if need == 0:
                continue
            others = [e for e in data["assigned"][pid]
                      if e != eid and (e, iso) not in blocked]
            if len(others) < need:
                return False
        return True

    weeks = defaultdict(list)
    for d in days:
        weeks[d.isocalendar()[:2]].append(d)

    for week_days in weeks.values():
        week_isos = {d.isoformat() for d in week_days}
        week_weekdays = {d.weekday() for d in week_days}
        for eid, emp in data["employees"].items():
            if any((eid, iso) in unavailable for iso in week_isos):
                continue                      # already off this week (leave/comp-off)
            pref = preferred_weekday(emp)
            if len(week_days) < 7 and pref not in week_weekdays:
                continue                      # their off day falls outside this month
            ordered = sorted(
                week_days,
                key=lambda d: (d.weekday() != pref, offs_per_day[d.isoformat()], d),
            )
            for d in ordered:
                iso = d.isoformat()
                if can_take_off(eid, iso):
                    offs[(eid, iso)] = "WEEKLY_OFF"
                    blocked.add((eid, iso))
                    offs_per_day[iso] += 1
                    break
            else:
                if len(week_days) == 7:   # only warn for complete weeks
                    warnings.append(("WARNING",
                        f"Week of {week_days[0].isoformat()}: {emp['name']} cannot get a weekly off "
                        f"without leaving a process uncovered"))
    """
    Give each employee one weekly off per week, preferred day first,
    otherwise another day where every process they cover stays staffed.
    Returns ({(emp_id, iso): 'WEEKLY_OFF'}, warnings)
    """
    offs, warnings = {}, []
    blocked = set(unavailable.keys())          # people already off (leave/comp-off)

    def can_take_off(eid, iso):
        for pid in data["emp_procs"][eid]:
            need = reqs.get((pid, iso), 0)
            if need == 0:
                continue                        # process closed that day
            others = [e for e in data["assigned"][pid]
                      if e != eid and (e, iso) not in blocked]
            if len(others) < need:
                return False
        return True

    weeks = defaultdict(list)
    for d in days:
        weeks[d.isocalendar()[:2]].append(d)

    for week_days in weeks.values():
        week_isos = {d.isoformat() for d in week_days}
        for eid, emp in data["employees"].items():
            # assumption: someone already on leave/comp-off this week skips the weekly off
            if any((eid, iso) in unavailable for iso in week_isos):
                continue
            pref = preferred_weekday(emp)
            ordered = sorted(week_days, key=lambda d: (d.weekday() != pref, d))
            for d in ordered:
                iso = d.isoformat()
                if can_take_off(eid, iso):
                    offs[(eid, iso)] = "WEEKLY_OFF"
                    blocked.add((eid, iso))
                    break
            else:
                warnings.append(("WARNING",
                    f"Week of {week_days[0].isoformat()}: {emp['name']} cannot get a weekly off "
                    f"without leaving a process uncovered"))
    return offs, warnings


def generate_roster(data, year, month):
    """
    Returns (present, roster, problems)
      present:  {'YYYY-MM-DD': set(employee_ids working)}
      roster:   {(process_id, 'YYYY-MM-DD'): [employee_ids covering]}
      problems: [(severity, message)]
    """
    days = month_days(year, month)
    reqs = build_requirements(data, days)
    unavailable = fixed_unavailability(data, days)
    offs, problems = plan_weekly_offs(data, days, reqs, unavailable)
    present, roster = {}, {}

    for d in days:
        iso = d.isoformat()
        present[iso] = {
            eid for eid in data["employees"]
            if (eid, iso) not in unavailable and (eid, iso) not in offs
        }
        for pid in data["processes"]:
            need = reqs.get((pid, iso), 0)
            if need == 0:
                continue
            covering = [e for e in data["assigned"][pid] if e in present[iso]]
            roster[(pid, iso)] = covering
            if len(covering) < need:
                label = data["processes"][pid]["label"]
                problems.append(("ERROR", f"{iso} {label}: needs {need}, has {len(covering)}"))

    return present, roster, problems

def build_offs(data, year, month):
    """All offs for the month: {(emp_id, iso): 'LEAVE' | 'COMP_OFF' | 'WEEKLY_OFF'}"""
    days = month_days(year, month)
    reqs = build_requirements(data, days)
    unavailable = fixed_unavailability(data, days)
    weekly, warnings = plan_weekly_offs(data, days, reqs, unavailable)
    offs = dict(unavailable)
    offs.update(weekly)
    return offs, warnings
if __name__ == "__main__":
    data = load_rules_data()

    print("=== Processes with only ONE assigned employee ===")
    for pid, emps in data["assigned"].items():
        if len(emps) == 1:
            print(data["processes"][pid]["label"], "->", data["employees"][emps[0]]["name"])

    present, roster, problems = generate_roster(data, 2026, 12)
    errors = [p for p in problems if p[0] == "ERROR"]
    warns = [p for p in problems if p[0] == "WARNING"]
    print("\nErrors:", len(errors), "| Warnings:", len(warns))
    for p in errors[:5] + warns[:8]:
        print(p)

    # how many weekly offs did the people with a Sunday preference actually get on Sunday?
    sundays = [d for d in month_days(2026, 12) if d.weekday() == 6]
    print("\nWorking on a Sunday (avg per Sunday):",
          sum(len(present[d.isoformat()]) for d in sundays) / len(sundays), "of", len(data["employees"]))
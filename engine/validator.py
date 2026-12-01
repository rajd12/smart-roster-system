from engine.rules import load_rules_data, month_days, build_requirements
from engine.generator import build_offs


def validate(data, offs, days):
    """Check a set of offs against the rules. Returns [(severity, message)]."""
    reqs = build_requirements(data, days)
    issues = []

    # 1. Coverage: every open process must have enough people working
    for (pid, iso), need in sorted(reqs.items(), key=lambda x: (x[0][1], x[0][0])):
        working = [e for e in data["assigned"][pid] if (e, iso) not in offs]
        if len(working) < need:
            off_list = [f"{data['employees'][e]['name']} ({offs[(e, iso)]})"
                        for e in data["assigned"][pid] if (e, iso) in offs]
            issues.append(("ERROR",
                f"{iso} {data['processes'][pid]['label']}: needs {need}, has {len(working)}"
                + (f" - off: {', '.join(off_list)}" if off_list else "")))

    # 2. Every employee should have at least one off in each complete week
    weeks = {}
    for d in days:
        weeks.setdefault(d.isocalendar()[:2], []).append(d)
    for week_days in weeks.values():
        if len(week_days) < 7:
            continue
        for eid, emp in data["employees"].items():
            if not any((eid, d.isoformat()) in offs for d in week_days):
                issues.append(("WARNING",
                    f"Week of {week_days[0].isoformat()}: {emp['name']} has no day off"))
    return issues


if __name__ == "__main__":
    data = load_rules_data()
    days = month_days(2026, 12)
    offs, _ = build_offs(data, 2026, 12)

    print("Clean roster:", validate(data, offs, days) or "no issues")

    # Break it on purpose: give Sneha Iyer (sole cover of Velvet Skincare - NDR) a leave
    sneha = next(e for e, v in data["employees"].items() if v["name"] == "Sneha Iyer")
    offs[(sneha, "2026-12-10")] = "LEAVE"
    print("\nAfter adding a leave for Sneha Iyer on 2026-12-10:")
    for issue in validate(data, offs, days):
        print(issue)
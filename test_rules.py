from engine.rules import (load_rules_data, month_days, build_requirements,
                          fixed_unavailability, static_checks)

data = load_rules_data()
days = month_days(2026, 12)
reqs = build_requirements(data, days)

print("=== Operating days in Dec 2026 ===")
for pid, proc in data["processes"].items():
    if proc["brand"] in ("Velvet Skincare", "UrbanThread Apparel", "Bloom Organics"):
        open_days = [k[1] for k in reqs if k[0] == pid]
        need = proc["min_staff"]
        print(f"{proc['label']:35} {proc['calendar_type']:22} open {len(open_days):2} days, needs {need}/day")

print("\n=== Closed days for Bloom Organics - CS ===")
bloom = next(p for p in data["processes"].values() if p["label"] == "Bloom Organics - CS")
closed = [d.isoformat() for d in days if (bloom["id"], d.isoformat()) not in reqs]
print(closed)

print("\n=== Fixed unavailability in Dec 2026 ===")
for (eid, d), why in sorted(fixed_unavailability(data, days).items(), key=lambda x: x[0][1]):
    print(d, data["employees"][eid]["name"], why)

print("\n=== Structural checks ===")
issues = static_checks(data)
print("No structural issues" if not issues else "")
for sev, msg in issues:
    print(sev, msg)
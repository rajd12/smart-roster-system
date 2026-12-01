from db import get_conn, init_db

# calendar types
ALL_365 = "ALL_365"                    # every day, incl. Sundays + holidays
NO_HOL = "ALL_EXCEPT_HOLIDAYS"         # every day except public holidays
MON_SAT = "MON_SAT_NO_HOLIDAYS"        # Sundays + public holidays off

MON, TUE, WED, THU, FRI, SAT, SUN = range(7)

# pod -> lead
PODS = {
    "Alpha": "Aarav Sharma",
    "Bravo": "Meera Kulkarni",
    "Charlie": "Ritu Malhotra",
    "Delta": "Sanjay Deshmukh",
}

# (name, pod, preferred weekly-off day)
EMPLOYEES = [
    # Alpha
    ("Aarav Sharma", "Alpha", SUN), ("Priya Nair", "Alpha", TUE),
    ("Rohan Mehta", "Alpha", WED), ("Sneha Iyer", "Alpha", SUN),
    ("Karan Verma", "Alpha", SUN), ("Neha Gupta", "Alpha", SUN),
    ("Vikram Singh", "Alpha", WED), ("Ananya Rao", "Alpha", SUN),
    # Bravo
    ("Meera Kulkarni", "Bravo", SUN), ("Arjun Patil", "Bravo", MON),
    ("Divya Reddy", "Bravo", THU), ("Siddharth Jain", "Bravo", SUN),
    ("Pooja Desai", "Bravo", SUN), ("Amit Kapoor", "Bravo", SUN),
    ("Kavya Menon", "Bravo", FRI), ("Nikhil Bhat", "Bravo", SUN),
    # Charlie
    ("Ritu Malhotra", "Charlie", SUN), ("Manish Yadav", "Charlie", TUE),
    ("Shruti Pillai", "Charlie", WED), ("Aditya Kumar", "Charlie", THU),
    ("Isha Chopra", "Charlie", SUN), ("Varun Shetty", "Charlie", SUN),
    ("Tanvi Ghosh", "Charlie", SUN), ("Harsh Vora", "Charlie", SUN),
    # Delta
    ("Sanjay Deshmukh", "Delta", SUN), ("Lakshmi Krishnan", "Delta", SUN),
    ("Deepak Chauhan", "Delta", MON), ("Nisha Bansal", "Delta", TUE),
    ("Yash Agarwal", "Delta", SUN), ("Simran Kaur", "Delta", SUN),
    ("Gaurav Mishra", "Delta", SAT),
]


def single(emp, processes):
    """Single-employee brand: one person handles every process (Mon-Sat)."""
    return {p: (MON_SAT, 1, [emp]) for p in processes}


# brand -> { process: (calendar_type, min_staff, [assigned employees]) }
BRANDS = {
    # ---- 5 multi-employee brands ----
    "Velvet Skincare": {
        "CS":  (ALL_365, 1, ["Priya Nair", "Rohan Mehta"]),
        "ACC": (NO_HOL,  1, ["Rohan Mehta", "Sneha Iyer"]),
        "NDR": (MON_SAT, 1, ["Sneha Iyer"]),
    },
    "UrbanThread Apparel": {
        "CS":  (ALL_365, 2, ["Arjun Patil", "Divya Reddy", "Siddharth Jain"]),
        "NDR": (NO_HOL,  1, ["Siddharth Jain", "Divya Reddy"]),
    },
    "FitFuel Nutrition": {
        "CS":  (ALL_365, 1, ["Manish Yadav", "Aditya Kumar"]),
        "ACC": (NO_HOL,  1, ["Shruti Pillai", "Aditya Kumar"]),
    },
    "PetPal": {
        "CS":  (MON_SAT, 1, ["Lakshmi Krishnan", "Deepak Chauhan"]),
        "NDR": (NO_HOL,  1, ["Deepak Chauhan", "Lakshmi Krishnan"]),
    },
    "HomeNest Decor": {
        "CS":  (ALL_365, 1, ["Nisha Bansal", "Yash Agarwal"]),
        "ACC": (MON_SAT, 1, ["Yash Agarwal"]),
    },
    # ---- 20 single-employee brands ----
    "Bloom Organics":   single("Aarav Sharma",   ["CS", "ACC"]),
    "Stride Kicks":     single("Karan Verma",    ["CS", "NDR"]),
    "PureLeaf Tea":     single("Karan Verma",    ["CS"]),
    "Nova Gadgets":     single("Neha Gupta",     ["CS", "ACC", "NDR"]),
    "Luxe Locks":       single("Vikram Singh",   ["CS"]),
    "UrbanBrew Coffee": single("Ananya Rao",     ["CS", "Retention"]),
    "Kiddo Kart":       single("Meera Kulkarni", ["CS", "NDR"]),
    "SilkRoute Sarees": single("Pooja Desai",    ["CS"]),
    "TrailBlazer Gear": single("Amit Kapoor",    ["CS", "ACC"]),
    "Zen Yoga":         single("Kavya Menon",    ["CS"]),
    "Snack Box":        single("Nikhil Bhat",    ["CS", "NDR"]),
    "GlowUp Cosmetics": single("Ritu Malhotra",  ["CS", "ACC"]),
    "TechNest Mobiles": single("Isha Chopra",    ["CS", "NDR"]),
    "GreenGrow Plants": single("Isha Chopra",    ["CS"]),
    "Aroma Candles":    single("Varun Shetty",   ["CS"]),
    "Classic Watches":  single("Tanvi Ghosh",    ["CS", "ACC"]),
    "Baby Bloom":       single("Harsh Vora",     ["CS", "Retention"]),
    "MediMart":         single("Sanjay Deshmukh", ["CS"]),
    "FreshCrate Foods": single("Simran Kaur",    ["CS", "NDR"]),
    "Pixel Print":      single("Gaurav Mishra",  ["CS"]),
}

# Sample holidays (edit freely; some are fictional)
HOLIDAYS = [
    ("2026-11-08", "Diwali"),
    ("2026-12-11", "Company Foundation Day"),
    ("2026-12-25", "Christmas"),
    ("2027-01-01", "New Year's Day"),
    ("2027-01-26", "Republic Day"),
]

# Planned leaves (employee, date) - all on multi-employee brands
LEAVES = [
    ("Priya Nair", "2026-12-14"),
    ("Arjun Patil", "2026-12-21"),
    ("Arjun Patil", "2026-12-22"),
    ("Shruti Pillai", "2026-12-16"),
]

# Approved comp-offs (employee, date)
COMP_OFFS = [
    ("Rohan Mehta", "2026-12-28"),
    ("Deepak Chauhan", "2026-12-29"),
]


def seed():
    init_db()
    conn = get_conn()
    cur = conn.cursor()

    # wipe old data so the script can be re-run safely
    for t in ["roster", "comp_offs", "leaves", "holidays", "coverage_overrides",
              "assignments", "processes", "brands", "employees", "pods"]:
        cur.execute(f"DELETE FROM {t}")
    cur.execute("DELETE FROM sqlite_sequence")

    # pods
    pod_id = {}
    for pod in PODS:
        cur.execute("INSERT INTO pods(name) VALUES (?)", (pod,))
        pod_id[pod] = cur.lastrowid

    # employees
    emp_id = {}
    for name, pod, pref in EMPLOYEES:
        cur.execute(
            "INSERT INTO employees(name, pod_id, preferred_off_day) VALUES (?,?,?)",
            (name, pod_id[pod], pref),
        )
        emp_id[name] = cur.lastrowid

    # pod leads
    for pod, lead in PODS.items():
        cur.execute("UPDATE pods SET lead_employee_id=? WHERE id=?",
                    (emp_id[lead], pod_id[pod]))

    # brands, processes, assignments
    for brand, procs in BRANDS.items():
        cur.execute("INSERT INTO brands(name) VALUES (?)", (brand,))
        brand_id = cur.lastrowid
        for pname, (cal, min_staff, emps) in procs.items():
            cur.execute(
                "INSERT INTO processes(brand_id, name, calendar_type, min_staff) "
                "VALUES (?,?,?,?)", (brand_id, pname, cal, min_staff))
            proc_id = cur.lastrowid
            for e in emps:
                cur.execute(
                    "INSERT INTO assignments(employee_id, process_id) VALUES (?,?)",
                    (emp_id[e], proc_id))

    for d, n in HOLIDAYS:
        cur.execute("INSERT INTO holidays(date, name) VALUES (?,?)", (d, n))
    for e, d in LEAVES:
        cur.execute("INSERT INTO leaves(employee_id, date) VALUES (?,?)", (emp_id[e], d))
    for e, d in COMP_OFFS:
        cur.execute("INSERT INTO comp_offs(employee_id, date) VALUES (?,?)", (emp_id[e], d))

    conn.commit()

    # quick summary
    n_emp = cur.execute("SELECT COUNT(*) FROM employees").fetchone()[0]
    rows = cur.execute("""
        SELECT b.name, COUNT(DISTINCT a.employee_id) AS n
        FROM brands b
        JOIN processes p ON p.brand_id = b.id
        JOIN assignments a ON a.process_id = p.id
        GROUP BY b.id
    """).fetchall()
    singles = sum(1 for r in rows if r["n"] == 1)
    n_proc = cur.execute("SELECT COUNT(*) FROM processes").fetchone()[0]
    print(f"Employees: {n_emp}")
    print(f"Brands: {len(rows)} ({singles} single-employee = {singles*100//len(rows)}%)")
    print(f"Processes: {n_proc}")
    conn.close()


if __name__ == "__main__":
    seed()
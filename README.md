# Smart Roster Management System

A browser-based tool that helps an operations manager generate, validate and adjust monthly rosters across brands, processes and pods, and flags coverage gaps before they become problems.

**Live app:** https://smart-roster-system-2j6yahwblhh7xhh6zwf5dw.streamlit.app/
**Repository:** https://github.com/rajd12/smart-roster-system
**Stack:** Python, SQLite, Streamlit, pandas (deterministic scheduling logic, no external services)

## Screenshots

<img width="1883" height="801" alt="Screenshot 2026-12-01 132606" src="https://github.com/user-attachments/assets/9a62767e-ac25-494b-a224-68c430ef5020" />
<img width="1892" height="797" alt="Screenshot 2026-12-01 132616" src="https://github.com/user-attachments/assets/9d27de55-8cc4-4bb3-9799-e4e67a82b653" />
<img width="1892" height="797" alt="Screenshot 2026-12-01 132616" src="https://github.com/user-attachments/assets/a32fb30d-0098-4e2d-915c-6c0dbb31de60" />
<img width="1887" height="811" alt="Screenshot 2026-12-01 132545" src="https://github.com/user-attachments/assets/7a6ae9fa-35f8-4f9a-958a-a27d2a88880d" />
<img width="1887" height="817" alt="Screenshot 2026-12-01 132626" src="https://github.com/user-attachments/assets/8e46893f-211e-45d3-ba6e-60c1d59448c2" />



## What it does

- Central database of employees, pods (with pod leads), brands, processes and employee-to-process assignments
- Configurable operating calendars per process: 365 days, all days except public holidays, or Monday to Saturday excluding holidays
- Minimum staffing per process, with optional per-day overrides
- Monthly roster generation that grants weekly offs only where coverage allows
- Coverage validation that explains every gap (which process, which day, who is off and why)
- Views: company, pod, brand, process, employee
- Change handling: preview a leave, see the coverage gaps it causes with ranked fix suggestions, then approve and save it
- Manage tab: assign or unassign employees to processes and add comp-offs without touching code

## Run it locally

```bash
python -m venv venv
venv\Scripts\activate          # Windows (use source venv/bin/activate on Mac/Linux)
pip install -r requirements.txt
streamlit run roster_app.py
```

The repo includes `roster.db` with sample data (31 employees across multiple brands, processes and pods). `seed.py` rebuilds the sample data from scratch.

Command-line checks used during development:

```bash
python -m engine.generator     # generate December 2026 and print a summary
python -m engine.validator     # validate a roster and show a deliberate conflict
python -m engine.changes       # simulate a leave and print gaps with suggested fixes
```

## Project structure

```
roster_app.py        Streamlit app (views, conflicts, manage)
db.py                database connection
seed.py              sample data
engine/rules.py      loads data; calendar rules; requirements; structural checks
engine/generator.py  weekly-off planning and roster generation
engine/validator.py  validates a set of offs against the rules
engine/changes.py    coverage gaps and suggested fixes after a change
```

## Assumptions

The brief leaves some rules open, so these are my assumptions. All of them are easy to change in `engine/generator.py`.

1. Each employee gets one weekly off per complete Monday-to-Sunday week.
2. Someone already on leave or comp-off in a week does not also get a weekly off that week.
3. In the partial week at the end (or start) of a month, an employee whose preferred off day falls outside the month gets no weekly off in this month's roster; it belongs to the next month's.
4. An employee works all of their assigned processes on any day they are present.
5. Approved leaves and comp-offs are fixed constraints; weekly offs are planned around them.
6. A weekly off is only granted on a day when every process the employee covers is still staffed to its minimum.

## Tell us how you think

### 1. How did you model employees, brands, processes, pods and their relationships?

Relational tables in SQLite. A **brand** has many **processes** (CS, ACC, NDR, Retention and so on). A **process** carries its own operating calendar type and minimum staffing. An **employee** belongs to one **pod**, and each pod has a lead (an employee). The many-to-many link is the `assignments` table (employee to process), so one person can cover several processes or brands and one process can have several people. Leaves, comp-offs, public holidays and per-day coverage overrides are separate tables. A brand's operating calendar (what the client needs) is kept apart from an employee's schedule (who is available), as the brief asks.

### 2. How does the system generate a roster and decide it satisfies the constraints?

1. Expand each process's calendar into the days it needs coverage and how many people it needs on each (`build_requirements`).
2. Load fixed unavailability (approved leaves and comp-offs).
3. For each week and each employee, try the preferred off day first, then other days, and grant the off only if every process the employee covers keeps enough people present.
4. Check every process and day: working assigned employees against required staff.

The validator repeats the coverage check independently on any set of offs, so it also works on manual changes. Anything unsatisfied is reported with the day, the process and who is off and why.

### 3. How did you handle single-resource brands versus brands with multiple employees?

They use the same model: a process is covered if enough of its assigned employees are present. For a single-resource process, one absence means zero coverage, so that employee can never take a weekday off while the process is open. The generator detects this and does not give them that off. For multi-employee processes, the remaining staff are counted, so one person's off is allowed whenever the others can still meet the minimum. In the sample data most processes have a single assigned employee, so this logic is exercised heavily.

### 4. What happens when an employee managing all processes for a brand is unavailable on a required working day?

Every process of that brand shows a coverage gap for that day. In the Conflicts tab each gap is listed with its process, date, required and available headcount. The system then suggests fixes: move the person's weekly off if the gap came from one, or use a backup. Backups are employees who are working that day and not already off, ranked with the same pod first and then by lightest load that day. The manager decides; nothing is reassigned automatically.

### 5. How does the system handle conflicting requirements or insufficient staffing?

Coverage is mandatory and weekly-off preference is soft. When a preferred off day would break coverage, the generator moves the off to another day, and if no day works it flags a warning instead of silently breaking coverage. Leaves and comp-offs are never overridden, so if they create a gap the gap is reported as an error with its cause. Structural problems (a process with nobody assigned, or fewer people assigned than the minimum) are caught before generation by `static_checks`.

### 6. Which parts did you automate, and which are left under human control?

Automated: calendar expansion, weekly-off planning, coverage validation and gap detection, and ranking of backup suggestions. Human decisions: approving leaves, choosing which backup to use, and changing assignments. The system recommends and explains; it does not reassign people on its own, because those choices involve context the data does not have (skills, client relationships, fairness over time).

### 7. If the company doubled its team and brand count, what would change?

- Move from SQLite to a hosted database (for example Postgres) so edits persist and several managers can work at once.
- Replace the greedy weekly-off planner with a constraint solver (such as OR-Tools CP-SAT) to get globally better and fairer weekly-off distributions.
- Cache generated rosters and recompute only the affected days and processes after a change, instead of regenerating the month.
- Add authentication and roles (pod lead versus operations manager) with an approval flow.

### 8. With one more week, what would I improve first?

Manual editing of individual roster cells (for example moving a weekly off) with live validation and a saved `is_manual` flag so regeneration respects manual edits. Next: fairness of weekly offs across the month, skill or backup tagging per employee, and CSV or Excel export.

## Known limitations

- The hosted demo uses a SQLite file on Streamlit Cloud, so changes made in the live app reset when the app restarts. Run locally to keep changes.
- Weekly offs are generated automatically but cannot yet be edited cell by cell.
- The planner is greedy, so it is not guaranteed to find the best arrangement when a month is very tight.

import sqlite3

DB_PATH = "roster.db"

def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init_db():
    conn = get_conn()
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS pods (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT UNIQUE NOT NULL,
        lead_employee_id INTEGER
    );

    CREATE TABLE IF NOT EXISTS employees (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        pod_id INTEGER REFERENCES pods(id),
        preferred_off_day INTEGER
    );

    CREATE TABLE IF NOT EXISTS brands (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT UNIQUE NOT NULL
    );

    CREATE TABLE IF NOT EXISTS processes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        brand_id INTEGER NOT NULL REFERENCES brands(id),
        name TEXT NOT NULL,
        calendar_type TEXT NOT NULL,
        min_staff INTEGER NOT NULL DEFAULT 1
    );

    CREATE TABLE IF NOT EXISTS assignments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        employee_id INTEGER NOT NULL REFERENCES employees(id),
        process_id INTEGER NOT NULL REFERENCES processes(id),
        UNIQUE(employee_id, process_id)
    );

    CREATE TABLE IF NOT EXISTS coverage_overrides (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        process_id INTEGER NOT NULL REFERENCES processes(id),
        date TEXT NOT NULL,
        min_staff INTEGER NOT NULL
    );

    CREATE TABLE IF NOT EXISTS holidays (
        date TEXT PRIMARY KEY,
        name TEXT
    );

    CREATE TABLE IF NOT EXISTS leaves (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        employee_id INTEGER NOT NULL REFERENCES employees(id),
        date TEXT NOT NULL,
        status TEXT DEFAULT 'approved'
    );

    CREATE TABLE IF NOT EXISTS comp_offs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        employee_id INTEGER NOT NULL REFERENCES employees(id),
        date TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS roster (
        employee_id INTEGER NOT NULL REFERENCES employees(id),
        date TEXT NOT NULL,
        status TEXT NOT NULL,
        is_manual INTEGER DEFAULT 0,
        PRIMARY KEY (employee_id, date)
    );
    """)
    conn.commit()
    conn.close()

if __name__ == "__main__":
    init_db()
    print("Database created.")
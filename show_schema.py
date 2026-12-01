import sqlite3

conn = sqlite3.connect("roster.db")
for (sql,) in conn.execute("SELECT sql FROM sqlite_master WHERE type='table'"):
    print(sql)
    print()
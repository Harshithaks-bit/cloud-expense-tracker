import sqlite3
from datetime import datetime

DB = "dashboard.db"

def conn():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    return c

def init_db():
    with conn() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS monitoring_history(
            id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, instance_id TEXT,
            cpu REAL, memory REAL, source TEXT);
        CREATE TABLE IF NOT EXISTS optimization_history(
            id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, instance_id TEXT,
            action TEXT, old_type TEXT, new_type TEXT, monthly_savings REAL, mode TEXT);
        """)

def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

def save_monitoring(instance_id, cpu, memory, source):
    with conn() as c:
        c.execute("INSERT INTO monitoring_history(ts,instance_id,cpu,memory,source) VALUES(?,?,?,?,?)",
                  (now(), instance_id, cpu, memory, source))

def get_monitoring(limit=30):
    with conn() as c:
        return [dict(r) for r in c.execute(
            "SELECT * FROM monitoring_history ORDER BY id DESC LIMIT ?", (limit,))]

def save_optimization(instance_id, action, old_type, new_type, savings, mode):
    with conn() as c:
        c.execute("""INSERT INTO optimization_history
            (ts,instance_id,action,old_type,new_type,monthly_savings,mode) VALUES(?,?,?,?,?,?,?)""",
                  (now(), instance_id, action, old_type, new_type, savings, mode))

def get_optimizations(limit=30):
    with conn() as c:
        return [dict(r) for r in c.execute(
            "SELECT * FROM optimization_history ORDER BY id DESC LIMIT ?", (limit,))]

def clear_optimizations():
    with conn() as c:
        c.execute("DELETE FROM optimization_history")

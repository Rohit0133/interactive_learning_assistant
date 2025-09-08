import sqlite3, os, csv, sys

DB = "db.sqlite"

if not os.path.exists(DB):
    print(f"ERROR: '{DB}' not found in current folder: {os.getcwd()}")
    sys.exit(1)

conn = sqlite3.connect(DB)
cur = conn.cursor()

print("=== Tables in database ===")
cur.execute("SELECT name, type FROM sqlite_master WHERE type IN ('table','view')")
for r in cur.fetchall():
    print(" ", r)

print("\n=== Schema for 'attempts' (if present) ===")
try:
    cur.execute("PRAGMA table_info('attempts')")
    cols = cur.fetchall()
    if not cols:
        print("  -> No 'attempts' table found.")
    else:
        for c in cols:
            print("  ", c)
except Exception as e:
    print("  PRAGMA error:", e)

print("\n=== Last 20 attempts (topic, user, score, total, ts) ===")
try:
    cur.execute("SELECT topic, user, score, total, ts FROM attempts ORDER BY ts DESC LIMIT 20")
    rows = cur.fetchall()
    if not rows:
        print("  -> no rows returned")
    else:
        for r in rows:
            print(" ", r)
except Exception as e:
    print("  SELECT error:", e)

print("\n=== Basic per-user stats (count, avg score ratio) ===")
try:
    cur.execute("SELECT user, COUNT(*), ROUND(AVG(score*1.0/total),3) FROM attempts GROUP BY user ORDER BY COUNT(*) DESC")
    for r in cur.fetchall():
        print(" ", r)
except Exception as e:
    print("  STATS error:", e)

# Export to CSV
csv_file = "attempts_export.csv"
try:
    cur.execute("SELECT topic, user, score, total, ts FROM attempts ORDER BY ts DESC")
    all_rows = cur.fetchall()
    with open(csv_file, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["topic","user","score","total","ts"])
        w.writerows(all_rows)
    print(f"\nExported {len(all_rows)} rows to {csv_file}")
except Exception as e:
    print("  Export error:", e)

conn.close()

import sqlite3

# Update with your actual database filename if different (e.g., 'app.db' or 'sql_app.db')
db_file = "attendance.db"

try:
    conn = sqlite3.connect(db_file)
    cursor = conn.cursor()
    cursor.execute("ALTER TABLE employees ADD COLUMN is_present BOOLEAN DEFAULT 0;")
    conn.commit()
    print("Successfully added 'is_present' column to employees table!")
except sqlite3.OperationalError as e:
    print(f"Notice: {e}")
finally:
    conn.close()
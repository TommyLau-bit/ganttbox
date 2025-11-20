"""
Migration script to add outcome tracking fields to alerts table.
Run this once to update your database schema.
"""
import sqlite3
from pathlib import Path

def migrate():
    db_path = Path("ganttgold.db")
    if not db_path.exists():
        print("Database not found. It will be created automatically on first run.")
        return
    
    conn = sqlite3.connect(str(db_path))
    cursor = conn.cursor()
    
    try:
        # Check if columns already exist
        cursor.execute("PRAGMA table_info(alerts)")
        columns = [row[1] for row in cursor.fetchall()]
        
        if "outcome" not in columns:
            print("Adding 'outcome' column...")
            cursor.execute("ALTER TABLE alerts ADD COLUMN outcome VARCHAR(16)")
        
        if "outcome_price" not in columns:
            print("Adding 'outcome_price' column...")
            cursor.execute("ALTER TABLE alerts ADD COLUMN outcome_price FLOAT")
        
        if "outcome_time" not in columns:
            print("Adding 'outcome_time' column...")
            cursor.execute("ALTER TABLE alerts ADD COLUMN outcome_time DATETIME")
        
        conn.commit()
        print("✅ Migration completed successfully!")
        
    except Exception as e:
        print(f"❌ Migration failed: {e}")
        conn.rollback()
    finally:
        conn.close()

if __name__ == "__main__":
    migrate()


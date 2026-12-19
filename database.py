
import sqlite3

DATABASE = "gramacare.db"


def get_db_connection():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


def create_tables():

    conn = get_db_connection()

    try:

        # ==========================================
        # DOCTORS TABLE
        # ==========================================

        conn.execute("""
            CREATE TABLE IF NOT EXISTS doctors (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                specialization TEXT NOT NULL,
                qualification TEXT NOT NULL,
                registration_number TEXT NOT NULL UNIQUE,
                phone TEXT NOT NULL,
                village TEXT NOT NULL,
                visiting_date TEXT,
                visiting_time TEXT,
                status TEXT DEFAULT 'Pending',
                availability TEXT DEFAULT 'Not Available',
                username TEXT,
                password_hash TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # ==========================================
        # AMBULANCE DRIVERS TABLE
        # ==========================================

        conn.execute("""
            CREATE TABLE IF NOT EXISTS ambulance_drivers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                phone TEXT NOT NULL,
                village TEXT NOT NULL,
                vehicle_number TEXT,
                ambulance_type TEXT,
                availability TEXT DEFAULT 'Available',
                status TEXT DEFAULT 'Pending',
                registration_method TEXT DEFAULT 'Self',
                consent INTEGER DEFAULT 0,
                username TEXT UNIQUE,
                password_hash TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # ==========================================
        # SAFE DOCTOR DATABASE MIGRATION
        # ==========================================

        doctor_columns = [
            row["name"]
            for row in conn.execute(
                "PRAGMA table_info(doctors)"
            ).fetchall()
        ]

        if "username" not in doctor_columns:
            conn.execute("""
                ALTER TABLE doctors
                ADD COLUMN username TEXT
            """)

        if "password_hash" not in doctor_columns:
            conn.execute("""
                ALTER TABLE doctors
                ADD COLUMN password_hash TEXT
            """)

        # Prevent duplicate doctor usernames.
        # Existing doctors without usernames remain unaffected.

        conn.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS
            idx_doctors_username
            ON doctors(username)
        """)

        # ==========================================
        # SAFE AMBULANCE DRIVER DATABASE MIGRATION
        # ==========================================

        driver_columns = [
            row["name"]
            for row in conn.execute(
                "PRAGMA table_info(ambulance_drivers)"
            ).fetchall()
        ]

        if "username" not in driver_columns:
            conn.execute("""
                ALTER TABLE ambulance_drivers
                ADD COLUMN username TEXT
            """)

        if "password_hash" not in driver_columns:
            conn.execute("""
                ALTER TABLE ambulance_drivers
                ADD COLUMN password_hash TEXT
            """)

        # ==========================================
        # PROVIDER LIVE LOCATION TRACKING
        # ==========================================

        conn.execute("""
            CREATE TABLE IF NOT EXISTS provider_tracking (
                id INTEGER PRIMARY KEY AUTOINCREMENT,

                provider_type TEXT NOT NULL
                    CHECK(provider_type IN ('doctor', 'ambulance')),

                provider_id INTEGER NOT NULL,

                token_hash TEXT UNIQUE,

                latitude REAL,
                longitude REAL,

                is_sharing INTEGER DEFAULT 0,

                updated_at TIMESTAMP,

                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

                UNIQUE(provider_type, provider_id)
            )
        """)

        # ==========================================
        # LOCATION TRACKING INDEXES
        # ==========================================

        conn.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_provider_tracking_type
            ON provider_tracking(provider_type, provider_id)
        """)

        conn.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_provider_tracking_sharing
            ON provider_tracking(is_sharing, updated_at)
        """)

        conn.commit()

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


if __name__ == "__main__":

    create_tables()

    print("GramaCare database updated successfully!")

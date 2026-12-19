
from database import get_db_connection
from werkzeug.security import generate_password_hash
from getpass import getpass

print("===== GramaCare Admin Setup =====")

username = input("Enter admin username: ").strip()
password = getpass("Create admin password: ")
confirm_password = getpass("Confirm admin password: ")

if not username or not password:
    print("Username and password cannot be empty.")

elif password != confirm_password:
    print("Passwords do not match.")

else:
    conn = get_db_connection()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS admins (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL
        )
    """)

    try:
        conn.execute(
            "INSERT INTO admins (username, password_hash) VALUES (?, ?)",
            (username, generate_password_hash(password))
        )
        conn.commit()
        print("Admin account created successfully!")

    except Exception as e:
        print("Could not create admin account:", e)

    finally:
        conn.close()

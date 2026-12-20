
import sqlite3
import pandas as pd


def create_database():

    conn = sqlite3.connect("students.db")

    cursor = conn.cursor()

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS students (
        id INTEGER PRIMARY KEY,
        name TEXT,
        branch TEXT,
        cgpa REAL,
        skills TEXT,
        placement_status TEXT,
        package REAL
    )
    """)

    cursor.execute("SELECT COUNT(*) FROM students")

    count = cursor.fetchone()[0]

    if count == 0:

        students = [
            (1, "Ravi", "CSE", 8.5, "Python Java", "Placed", 6.0),
            (2, "Priya", "AIML", 9.1, "Python ML", "Placed", 8.0),
            (3, "Kiran", "ECE", 7.2, "C Programming", "Not Placed", 0),
            (4, "Sneha", "CSE", 8.9, "Java SQL", "Placed", 7.0),
            (5, "Arjun", "AIML", 7.8, "Python SQL", "Not Placed", 0),
            (6, "Divya", "CSE", 9.3, "Python AI", "Placed", 10.0),
            (7, "Manoj", "ECE", 8.1, "Java Python", "Placed", 5.0),
            (8, "Anu", "AIML", 8.7, "ML Python", "Placed", 9.0)
        ]

        cursor.executemany("""
        INSERT INTO students
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """, students)

    conn.commit()
    conn.close()


def get_data():

    conn = sqlite3.connect("students.db")

    df = pd.read_sql(
        "SELECT * FROM students", conn
    )

    conn.close()

    return df

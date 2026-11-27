import pyodbc

for database in ["PriceTrack_Dev", "sandbox_project-track"]:
    connection = pyodbc.connect(
        "DRIVER={ODBC Driver 18 for SQL Server};"
        "SERVER=localhost;"
        f"DATABASE={database};"
        "Trusted_Connection=yes;"
        "Encrypt=yes;"
        "TrustServerCertificate=yes;",
        timeout=5,
    )

    try:
        cursor = connection.cursor()
        cursor.execute(
            "SELECT DB_NAME(), ORIGINAL_LOGIN()"
        )
        name, login = cursor.fetchone()
        print(f"Connected to {name} as {login}")
    finally:
        connection.close()
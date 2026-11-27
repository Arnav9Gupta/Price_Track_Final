
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

databases = [
    "PriceTrack_Dev",
    "sandbox_project-track",
]

for database in databases:
    print(f"\nTesting {database}...")

    try:
        connection_string = (
            "DRIVER={ODBC Driver 18 for SQL Server};"
            "SERVER=localhost;"
            f"DATABASE={database};"
            "Trusted_Connection=yes;"
            "Encrypt=yes;"
            "TrustServerCertificate=yes;"
        )

        url = URL.create(
            "mssql+pyodbc",
            query={"odbc_connect": connection_string},
        )

        engine = create_engine(
            url,
            pool_pre_ping=True,
            connect_args={"timeout": 5},
        )

        try:
            with engine.connect() as connection:
                result = connection.execute(
                    text("SELECT DB_NAME()")
                ).scalar_one()

                print(f"SUCCESS: {result}")

        finally:
            engine.dispose()

    except Exception as error:
        print(f"FAILED: {type(error).__name__}")
        print(str(error))

import os
from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from dotenv import load_dotenv

load_dotenv()

# We check environment variables first.
DATABASE_URL = os.getenv("DATABASE_URL")

engine = None
if DATABASE_URL:
    try:
        # Attempt to connect to the custom DB url (MySQL/Postgres)
        engine = create_engine(DATABASE_URL)
        # Try to connect to verify
        connection = engine.connect()
        connection.close()
        print(f"Successfully connected to Database via URL: {DATABASE_URL}")
    except Exception as e:
        print(f"Could not connect to {DATABASE_URL}. Error: {e}. Falling back to SQLite.")
        engine = None

if engine is None:
    # SQLite fallback for offline robustness
    SQLITE_URL = "sqlite:///./crm_hcp.db"
    engine = create_engine(
        SQLITE_URL, connect_args={"check_same_thread": False}
    )
    print("Connected to fallback SQLite database: crm_hcp.db")

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

def get_engine():
    return engine

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

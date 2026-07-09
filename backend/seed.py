from sqlalchemy.orm import Session
from database import get_engine, SessionLocal, Base


def initialize_database():
    """
    Creates all DB tables. Does NOT seed any dummy data.
    The database starts completely empty — all data is created through the AI agent.
    """
    engine = get_engine()
    Base.metadata.create_all(bind=engine)
    print("Database tables created. Starting with empty data — use the AI agent to add HCPs, materials, and interactions.")


if __name__ == "__main__":
    initialize_database()

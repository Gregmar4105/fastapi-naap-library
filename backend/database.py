import sqlalchemy
from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
import pymysql

DATABASE_URL_WITHOUT_DB = "mysql+pymysql://root:root@127.0.0.1:3306"
DATABASE_URL = "mysql+pymysql://root:root@127.0.0.1:3306/library"

# Automatically create database if it doesn't exist
try:
    temp_engine = create_engine(DATABASE_URL_WITHOUT_DB)
    with temp_engine.connect() as conn:
        conn.execute(sqlalchemy.text("CREATE DATABASE IF NOT EXISTS library CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"))
    temp_engine.dispose()
except Exception as e:
    print(f"Warning: Could not check/create database 'library' automatically: {e}")

engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
    pool_recycle=3600
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

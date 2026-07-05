from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, Boolean
from sqlalchemy.orm import relationship
from datetime import datetime
from database import Base

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    email = Column(String(255), unique=True, index=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(50), default="member")  # 'admin' or 'member'
    
    # Store face encodings as a JSON-serialized string of 128 floats
    face_encoding = Column(Text, nullable=True)
    
    # Two-factor authentication fields (if needed)
    two_factor_secret = Column(String(255), nullable=True)
    two_factor_recovery_codes = Column(Text, nullable=True)
    
    borrowings = relationship("Borrowing", back_populates="user")

class Book(Base):
    __tablename__ = "books"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(255), nullable=False)
    author = Column(String(255), nullable=False)
    isbn = Column(String(50), nullable=True)
    category = Column(String(100), nullable=True)
    total_copies = Column(Integer, default=1)
    available_copies = Column(Integer, default=1)
    cover_image = Column(String(500), nullable=True)

    borrowings = relationship("Borrowing", back_populates="book")

class Borrowing(Base):
    __tablename__ = "borrowings"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    book_id = Column(Integer, ForeignKey("books.id"), nullable=False)
    borrow_date = Column(DateTime, default=datetime.utcnow)
    due_date = Column(DateTime, nullable=False)
    return_date = Column(DateTime, nullable=True)
    status = Column(String(50), default="borrowed")  # 'borrowed', 'returned', 'overdue'

    user = relationship("User", back_populates="borrowings")
    book = relationship("Book", back_populates="borrowings")

class Student(Base):
    __tablename__ = "students"

    LIBRARY_ID = Column(String(50), primary_key=True, index=True)
    STUDENT_NUMBER = Column(String(50), unique=True, index=True, nullable=False)
    STUDENT_RFID_NUMBER = Column(String(50), unique=True, index=True, nullable=True)
    FN = Column(String(100), nullable=False)
    MN = Column(String(100), nullable=True)
    LN = Column(String(100), nullable=False)
    SEX = Column(String(10), nullable=False)
    BIRTHDAY = Column(String(50), nullable=False)
    CONTACT_NUMBER = Column(String(50), nullable=False)
    EMAIL = Column(String(100), nullable=False)
    COURSE = Column(String(255), nullable=False)
    ADDRESS = Column(Text, nullable=False)
    PIC = Column(Text, nullable=True)
    ID_STATUS = Column(String(50), default="Active")

class Locker(Base):
    __tablename__ = "lockers"

    RFID_NUMBER = Column(String(100), primary_key=True, index=True)
    LOCKER_NUMBER = Column(String(50), unique=True, nullable=False)
    IS_AVAILABLE = Column(String(10), default="Yes")

class DepositoryRecord(Base):
    __tablename__ = "depository_records"

    id = Column(Integer, primary_key=True, index=True)
    RFID_CARD_NUMBER = Column(String(100), nullable=False)
    LIBRARY_ID = Column(String(50), nullable=False)
    BORROW_ON = Column(DateTime, default=datetime.utcnow)
    RETURN_ON = Column(DateTime, nullable=True)

class TapLog(Base):
    __tablename__ = "tap_logs"

    id = Column(Integer, primary_key=True, index=True)
    LIBRARY_ID = Column(String(50), nullable=False)
    LOG_DATE = Column(String(50), nullable=False)
    LOG_TIME = Column(String(50), nullable=False)
    LOG_SESSION = Column(String(100), nullable=False)
    log_type = Column(String(10), nullable=False)


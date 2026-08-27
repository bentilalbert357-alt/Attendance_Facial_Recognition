"""
Database tables.

Employee        -- one row per enrolled employee
AttendanceLog   -- one row per check-in event

Note: `face_encoding` is left as a plain text column for now (unused).
In Step 2, when we add real face recognition, we'll store each employee's
face "fingerprint" here as a string of numbers, so we can compare a new
check-in photo against everyone's fingerprint to find the match.
"""

from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String , Text, DateTime, ForeignKey, Float, Boolean
from sqlalchemy.orm import relationship
from database import Base

class Employee(Base):
    __tablename__ = "employees"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    department = Column(String, nullable=True)
    photo_path = Column(String, nullable=False)     # Reference photo saved on disk
    face_encoding = Column(Text, nullable=True)     # Stores the numerical vector as JSON string
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    # 👈 Add this line if missing:
    is_present = Column(Boolean, default=False)

    attendance_logs = relationship("AttendanceLog", back_populates="employee")


class AttendanceLog(Base):
    __tablename__ = "attendance_logs"

    id = Column(Integer, primary_key=True, index=True)
    employee_id = Column(Integer, ForeignKey("employees.id"), nullable=True)
    photo_path = Column(String, nullable=True)  # 👈 Changed to nullable=True for manual logs
    status = Column(String, nullable=False)
    timestamp = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    event_type = Column(String)
    work_hours = Column(String, nullable=True)  # 👈 Changed to String for human-readable format
    notes = Column(String, nullable=True)       # 👈 Added if you want to save HR notes

    employee = relationship("Employee", back_populates="attendance_logs")
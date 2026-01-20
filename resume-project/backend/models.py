from sqlalchemy import Column, Integer, String, Text, TIMESTAMP, ForeignKey
from sqlalchemy.sql import func
from .database import Base

class Job(Base):
    __tablename__ = 'jobs'
    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(255))
    jd_text = Column(Text)
    created_at = Column(TIMESTAMP, server_default=func.now())

class Resume(Base):
    __tablename__ = 'resumes'
    id = Column(Integer, primary_key=True, index=True)
    job_id = Column(Integer, ForeignKey('jobs.id'), nullable=True)
    filename = Column(String(255))
    text = Column(Text)
    uploaded_at = Column(TIMESTAMP, server_default=func.now())

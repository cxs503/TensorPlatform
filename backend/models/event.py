"""
Event Model for Database (if needed)
"""
from sqlalchemy import Column, String, Text, DateTime, JSON
from sqlalchemy.ext.declarative import declarative_base
from datetime import datetime

Base = declarative_base()


class EventModel(Base):
    __tablename__ = 'events'

    id = Column(String, primary_key=True)
    entity_type = Column(String, nullable=False)
    entity_id = Column(String, nullable=False)
    action = Column(String, nullable=False)
    timestamp = Column(DateTime, default=datetime.utcnow)
    payload = Column(JSON, default=dict)
    prev_hash = Column(String)
    event_hash = Column(String)

from sqlalchemy import Column, Integer, String, Text, ForeignKey, Table
from sqlalchemy.orm import relationship
from database import Base

class HCP(Base):
    __tablename__ = "hcps"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    specialty = Column(String(100), nullable=False)
    hospital = Column(String(200), nullable=False)
    email = Column(String(100), nullable=True)
    phone = Column(String(50), nullable=True)
    last_interaction_date = Column(String(50), nullable=True)

    interactions = relationship("Interaction", back_populates="hcp")
    follow_ups = relationship("FollowUp", back_populates="hcp")


class Material(Base):
    __tablename__ = "materials"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    type = Column(String(50), nullable=False)  # Brochure, Drug Sample, Case Study, etc.
    description = Column(Text, nullable=True)
    stock = Column(Integer, default=0)


class Interaction(Base):
    __tablename__ = "interactions"

    id = Column(Integer, primary_key=True, index=True)
    hcp_id = Column(Integer, ForeignKey("hcps.id"), nullable=False)
    type = Column(String(50), nullable=False)  # In-Person, Virtual, Email, Phone
    date = Column(String(50), nullable=False)
    time = Column(String(50), nullable=True)
    topics = Column(Text, nullable=True)        # Store as comma-separated or JSON
    attendees = Column(Text, nullable=True)     # Store as comma-separated or JSON
    materials_shared = Column(Text, nullable=True) # JSON or Comma-separated string of Material IDs/Quantities
    summary = Column(Text, nullable=True)       # AI-generated meeting summary
    next_action = Column(Text, nullable=True)   # Short desc of what to do next
    status = Column(String(20), default="Draft")  # "Draft" or "Saved"

    hcp = relationship("HCP", back_populates="interactions")
    follow_ups = relationship("FollowUp", back_populates="interaction")


class FollowUp(Base):
    __tablename__ = "follow_ups"

    id = Column(Integer, primary_key=True, index=True)
    interaction_id = Column(Integer, ForeignKey("interactions.id"), nullable=False)
    hcp_id = Column(Integer, ForeignKey("hcps.id"), nullable=False)
    task_description = Column(Text, nullable=False)
    due_date = Column(String(50), nullable=False)
    status = Column(String(20), default="Pending")  # Pending, Completed

    hcp = relationship("HCP", back_populates="follow_ups")
    interaction = relationship("Interaction", back_populates="follow_ups")

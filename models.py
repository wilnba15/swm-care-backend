from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy.orm import relationship

from database import Base


class SwmVehicle(Base):
    __tablename__ = "swm_vehicles"

    id = Column(Integer, primary_key=True, index=True)
    owner_name = Column(String(120), nullable=True)
    model = Column(String(50), nullable=False)
    year = Column(Integer, nullable=False)
    engine = Column(String(80), nullable=True)
    transmission = Column(String(80), nullable=True)
    city = Column(String(80), nullable=True)
    usage_type = Column(String(80), nullable=True)
    current_mileage = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    service_records = relationship(
        "SwmServiceRecord",
        back_populates="vehicle",
        cascade="all, delete-orphan",
    )

    ai_queries = relationship(
        "SwmAiQuery",
        back_populates="vehicle",
        cascade="all, delete-orphan",
    )


class SwmMaintenanceSchedule(Base):
    __tablename__ = "swm_maintenance_schedule"

    id = Column(Integer, primary_key=True, index=True)
    mileage = Column(Integer, nullable=False, index=True)
    item_code = Column(String(80), nullable=False)
    item_name = Column(String(200), nullable=False)
    category = Column(String(80), nullable=True)
    description = Column(Text, nullable=True)
    is_required = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, server_default=func.now())

    service_records = relationship("SwmServiceRecord", back_populates="schedule")


class SwmServiceRecord(Base):
    __tablename__ = "swm_service_records"

    id = Column(Integer, primary_key=True, index=True)
    vehicle_id = Column(
        Integer,
        ForeignKey("swm_vehicles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    schedule_id = Column(
        Integer,
        ForeignKey("swm_maintenance_schedule.id"),
        nullable=True,
    )
    service_mileage = Column(Integer, nullable=False)
    service_date = Column(Date, nullable=False)
    workshop = Column(String(150), nullable=True)
    cost = Column(Numeric(10, 2), nullable=False, default=0)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, server_default=func.now())

    vehicle = relationship("SwmVehicle", back_populates="service_records")
    schedule = relationship("SwmMaintenanceSchedule", back_populates="service_records")


class SwmAiQuery(Base):
    __tablename__ = "swm_ai_queries"

    id = Column(Integer, primary_key=True, index=True)
    vehicle_id = Column(
        Integer,
        ForeignKey("swm_vehicles.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    symptom = Column(Text, nullable=False)
    ai_response = Column(Text, nullable=True)
    created_at = Column(DateTime, server_default=func.now())

    vehicle = relationship("SwmVehicle", back_populates="ai_queries")
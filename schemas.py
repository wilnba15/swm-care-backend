from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


# =========================
# VEHÍCULOS
# =========================

class VehicleBase(BaseModel):
    owner_name: Optional[str] = Field(default=None, max_length=120)
    model: str = Field(..., max_length=50)
    year: int = Field(..., ge=1900, le=2100)
    engine: Optional[str] = Field(default=None, max_length=80)
    transmission: Optional[str] = Field(default=None, max_length=80)
    city: Optional[str] = Field(default=None, max_length=80)
    usage_type: Optional[str] = Field(default=None, max_length=80)
    current_mileage: int = Field(default=0, ge=0)


class VehicleCreate(VehicleBase):
    pass


class VehicleUpdate(BaseModel):
    owner_name: Optional[str] = Field(default=None, max_length=120)
    model: Optional[str] = Field(default=None, max_length=50)
    year: Optional[int] = Field(default=None, ge=1900, le=2100)
    engine: Optional[str] = Field(default=None, max_length=80)
    transmission: Optional[str] = Field(default=None, max_length=80)
    city: Optional[str] = Field(default=None, max_length=80)
    usage_type: Optional[str] = Field(default=None, max_length=80)
    current_mileage: Optional[int] = Field(default=None, ge=0)


class VehicleResponse(VehicleBase):
    id: int
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


# =========================
# CALENDARIO DE MANTENIMIENTO
# =========================

class MaintenanceScheduleResponse(BaseModel):
    id: int
    mileage: int
    item_code: str
    item_name: str
    category: Optional[str] = None
    description: Optional[str] = None
    is_required: bool

    model_config = ConfigDict(from_attributes=True)


# =========================
# SERVICIOS REALIZADOS
# =========================

class ServiceRecordCreate(BaseModel):
    vehicle_id: int = Field(..., gt=0)
    schedule_id: Optional[int] = Field(default=None, gt=0)
    service_mileage: int = Field(..., ge=0)
    service_date: date
    workshop: Optional[str] = Field(default=None, max_length=150)
    cost: Decimal = Field(default=Decimal("0.00"), ge=0)
    notes: Optional[str] = None


class ServiceRecordResponse(ServiceRecordCreate):
    id: int
    created_at: datetime
    item_name: Optional[str] = None
    item_code: Optional[str] = None
    category: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


# =========================
# DASHBOARD / MANTENIMIENTO
# =========================

class MaintenanceItemStatus(MaintenanceScheduleResponse):
    status: str
    completed: bool


class DashboardResponse(BaseModel):
    vehicle: VehicleResponse
    next_maintenance_mileage: Optional[int] = None
    kilometers_remaining: Optional[int] = None
    pending_items: int
    completed_items: int
    total_items: int
    general_status: str


class MaintenanceResponse(BaseModel):
    vehicle_id: int
    current_mileage: int
    overdue_mileages: list[int]
    current_maintenance_mileage: Optional[int] = None
    next_maintenance_mileage: Optional[int] = None
    items: list[MaintenanceItemStatus]


# =========================
# SWM CARE IA
# =========================

class AiQueryCreate(BaseModel):
    vehicle_id: Optional[int] = Field(default=None, gt=0)
    symptom: str = Field(..., min_length=3)


class AiQueryResponse(BaseModel):
    id: int
    vehicle_id: Optional[int] = None
    symptom: str
    ai_response: Optional[str] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
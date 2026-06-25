from datetime import date
from decimal import Decimal
from typing import Optional

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session, joinedload

import models
import schemas
from database import get_db


app = FastAPI(
    title="SWM Care API",
    description="API para gestión de vehículos y mantenimiento SWM Care.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "https://swm-care.vercel.app",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_vehicle_or_404(vehicle_id: int, db: Session) -> models.SwmVehicle:
    vehicle = (
        db.query(models.SwmVehicle)
        .filter(models.SwmVehicle.id == vehicle_id)
        .first()
    )

    if not vehicle:
        raise HTTPException(status_code=404, detail="Vehículo no encontrado.")

    return vehicle


def get_next_maintenance_mileage(current_mileage: int, db: Session) -> Optional[int]:
    next_schedule = (
        db.query(models.SwmMaintenanceSchedule.mileage)
        .filter(models.SwmMaintenanceSchedule.mileage >= current_mileage)
        .order_by(models.SwmMaintenanceSchedule.mileage.asc())
        .first()
    )

    return next_schedule[0] if next_schedule else None


@app.get("/")
def root():
    return {
        "message": "SWM Care API funcionando",
        "docs": "/docs",
    }


@app.get("/health")
def health_check(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {
        "status": "ok",
        "database": "connected",
    }


# =========================
# VEHÍCULOS
# =========================

@app.get("/swm/vehicles", response_model=list[schemas.VehicleResponse])
def list_vehicles(db: Session = Depends(get_db)):
    return (
        db.query(models.SwmVehicle)
        .order_by(models.SwmVehicle.id.desc())
        .all()
    )


@app.get("/swm/vehicles/{vehicle_id}", response_model=schemas.VehicleResponse)
def get_vehicle(vehicle_id: int, db: Session = Depends(get_db)):
    return get_vehicle_or_404(vehicle_id, db)


@app.post(
    "/swm/vehicles",
    response_model=schemas.VehicleResponse,
    status_code=201,
)
def create_vehicle(
    payload: schemas.VehicleCreate,
    db: Session = Depends(get_db),
):
    vehicle = models.SwmVehicle(**payload.model_dump())
    db.add(vehicle)
    db.commit()
    db.refresh(vehicle)
    return vehicle


@app.put("/swm/vehicles/{vehicle_id}", response_model=schemas.VehicleResponse)
def update_vehicle(
    vehicle_id: int,
    payload: schemas.VehicleUpdate,
    db: Session = Depends(get_db),
):
    vehicle = get_vehicle_or_404(vehicle_id, db)

    update_data = payload.model_dump(exclude_unset=True)

    for field, value in update_data.items():
        setattr(vehicle, field, value)

    db.commit()
    db.refresh(vehicle)
    return vehicle


# =========================
# DASHBOARD
# =========================

@app.get(
    "/swm/vehicles/{vehicle_id}/dashboard",
    response_model=schemas.DashboardResponse,
)
def get_dashboard(vehicle_id: int, db: Session = Depends(get_db)):
    vehicle = get_vehicle_or_404(vehicle_id, db)

    next_mileage = get_next_maintenance_mileage(vehicle.current_mileage, db)

    if next_mileage is None:
        return {
            "vehicle": vehicle,
            "next_maintenance_mileage": None,
            "kilometers_remaining": None,
            "pending_items": 0,
            "completed_items": 0,
            "total_items": 0,
            "general_status": "Sin calendario posterior registrado",
        }

    schedule_items = (
        db.query(models.SwmMaintenanceSchedule)
        .filter(models.SwmMaintenanceSchedule.mileage == next_mileage)
        .all()
    )

    completed_schedule_ids = {
        record.schedule_id
        for record in db.query(models.SwmServiceRecord)
        .filter(
            models.SwmServiceRecord.vehicle_id == vehicle_id,
            models.SwmServiceRecord.service_mileage == next_mileage,
        )
        .all()
        if record.schedule_id is not None
    }

    completed_items = sum(
        1 for item in schedule_items if item.id in completed_schedule_ids
    )
    total_items = len(schedule_items)
    pending_items = max(0, total_items - completed_items)
    kilometers_remaining = next_mileage - vehicle.current_mileage

    if pending_items == 0 and total_items > 0:
        general_status = "Al día"
    elif kilometers_remaining <= 0:
        general_status = "Mantenimiento vencido"
    elif kilometers_remaining <= 1000:
        general_status = "Mantenimiento cercano"
    else:
        general_status = "En control"

    return {
        "vehicle": vehicle,
        "next_maintenance_mileage": next_mileage,
        "kilometers_remaining": kilometers_remaining,
        "pending_items": pending_items,
        "completed_items": completed_items,
        "total_items": total_items,
        "general_status": general_status,
    }


# =========================
# MANTENIMIENTO
# =========================

@app.get(
    "/swm/vehicles/{vehicle_id}/maintenance",
    response_model=schemas.MaintenanceResponse,
)
def get_maintenance(vehicle_id: int, db: Session = Depends(get_db)):
    vehicle = get_vehicle_or_404(vehicle_id, db)

    current_mileage = vehicle.current_mileage

    current_maintenance = (
        db.query(models.SwmMaintenanceSchedule.mileage)
        .filter(models.SwmMaintenanceSchedule.mileage <= current_mileage)
        .order_by(models.SwmMaintenanceSchedule.mileage.desc())
        .first()
    )

    current_maintenance_mileage = (
        current_maintenance[0] if current_maintenance else None
    )

    next_maintenance_mileage = get_next_maintenance_mileage(
        current_mileage,
        db,
    )

    overdue_mileages = [
        row[0]
        for row in (
            db.query(models.SwmMaintenanceSchedule.mileage)
            .filter(models.SwmMaintenanceSchedule.mileage < current_mileage)
            .distinct()
            .order_by(models.SwmMaintenanceSchedule.mileage.asc())
            .all()
        )
    ]

    target_mileage = (
        current_maintenance_mileage
        if current_maintenance_mileage is not None
        else next_maintenance_mileage
    )

    if target_mileage is None:
        return {
            "vehicle_id": vehicle_id,
            "current_mileage": current_mileage,
            "overdue_mileages": overdue_mileages,
            "current_maintenance_mileage": None,
            "next_maintenance_mileage": None,
            "items": [],
        }

    schedule_items = (
        db.query(models.SwmMaintenanceSchedule)
        .filter(models.SwmMaintenanceSchedule.mileage == target_mileage)
        .order_by(
            models.SwmMaintenanceSchedule.category.asc(),
            models.SwmMaintenanceSchedule.item_name.asc(),
        )
        .all()
    )

    completed_schedule_ids = {
        record.schedule_id
        for record in db.query(models.SwmServiceRecord)
        .filter(
            models.SwmServiceRecord.vehicle_id == vehicle_id,
            models.SwmServiceRecord.service_mileage == target_mileage,
        )
        .all()
        if record.schedule_id is not None
    }

    items = []

    for item in schedule_items:
        completed = item.id in completed_schedule_ids

        if completed:
            status = "realizado"
        elif target_mileage < current_mileage:
            status = "vencido"
        elif target_mileage == current_mileage:
            status = "ahora"
        else:
            status = "próximo"

        items.append(
            {
                "id": item.id,
                "mileage": item.mileage,
                "item_code": item.item_code,
                "item_name": item.item_name,
                "category": item.category,
                "description": item.description,
                "is_required": item.is_required,
                "status": status,
                "completed": completed,
            }
        )

    return {
        "vehicle_id": vehicle_id,
        "current_mileage": current_mileage,
        "overdue_mileages": overdue_mileages,
        "current_maintenance_mileage": current_maintenance_mileage,
        "next_maintenance_mileage": next_maintenance_mileage,
        "items": items,
    }


# =========================
# HISTORIAL / SERVICIOS
# =========================

@app.post(
    "/swm/services",
    response_model=schemas.ServiceRecordResponse,
    status_code=201,
)
def create_service_record(
    payload: schemas.ServiceRecordCreate,
    db: Session = Depends(get_db),
):
    get_vehicle_or_404(payload.vehicle_id, db)

    if payload.schedule_id is not None:
        schedule_item = (
            db.query(models.SwmMaintenanceSchedule)
            .filter(models.SwmMaintenanceSchedule.id == payload.schedule_id)
            .first()
        )

        if not schedule_item:
            raise HTTPException(
                status_code=404,
                detail="Ítem de mantenimiento no encontrado.",
            )

    service_record = models.SwmServiceRecord(**payload.model_dump())

    db.add(service_record)
    db.commit()
    db.refresh(service_record)

    return {
        "id": service_record.id,
        "vehicle_id": service_record.vehicle_id,
        "schedule_id": service_record.schedule_id,
        "service_mileage": service_record.service_mileage,
        "service_date": service_record.service_date,
        "workshop": service_record.workshop,
        "cost": service_record.cost,
        "notes": service_record.notes,
        "created_at": service_record.created_at,
        "item_name": schedule_item.item_name if payload.schedule_id else None,
        "item_code": schedule_item.item_code if payload.schedule_id else None,
        "category": schedule_item.category if payload.schedule_id else None,
    }


@app.get(
    "/swm/vehicles/{vehicle_id}/history",
    response_model=list[schemas.ServiceRecordResponse],
)
def get_vehicle_history(vehicle_id: int, db: Session = Depends(get_db)):
    get_vehicle_or_404(vehicle_id, db)

    records = (
        db.query(models.SwmServiceRecord)
        .options(joinedload(models.SwmServiceRecord.schedule))
        .filter(models.SwmServiceRecord.vehicle_id == vehicle_id)
        .order_by(
            models.SwmServiceRecord.service_date.desc(),
            models.SwmServiceRecord.id.desc(),
        )
        .all()
    )

    return [
        {
            "id": record.id,
            "vehicle_id": record.vehicle_id,
            "schedule_id": record.schedule_id,
            "service_mileage": record.service_mileage,
            "service_date": record.service_date,
            "workshop": record.workshop,
            "cost": record.cost,
            "notes": record.notes,
            "created_at": record.created_at,
            "item_name": record.schedule.item_name if record.schedule else None,
            "item_code": record.schedule.item_code if record.schedule else None,
            "category": record.schedule.category if record.schedule else None,
        }
        for record in records
    ]


# =========================
# SWM CARE IA - VERSIÓN 1
# =========================

@app.post(
    "/swm/ai/query",
    response_model=schemas.AiQueryResponse,
    status_code=201,
)
def create_ai_query(
    payload: schemas.AiQueryCreate,
    db: Session = Depends(get_db),
):
    if payload.vehicle_id is not None:
        get_vehicle_or_404(payload.vehicle_id, db)

    symptom_lower = payload.symptom.lower()

    if "aceite" in symptom_lower:
        response = (
            "Revisa el nivel de aceite, posibles fugas y el historial de cambios. "
            "Si se enciende un testigo o el nivel baja rápido, agenda una revisión."
        )
    elif "temperatura" in symptom_lower or "refrigerante" in symptom_lower:
        response = (
            "Revisa nivel de refrigerante, mangueras y posibles fugas. "
            "No continúes conduciendo si la temperatura sube de forma anormal."
        )
    elif "freno" in symptom_lower:
        response = (
            "Conviene revisar pastillas, discos, líquido de frenos y posibles ruidos. "
            "Si el pedal se siente diferente, prioriza una inspección profesional."
        )
    elif "turbo" in symptom_lower:
        response = (
            "Revisa pérdida de potencia, ruidos inusuales, mangueras y consumo de aceite. "
            "Una inspección especializada puede descartar problemas en turbo o admisión."
        )
    else:
        response = (
            "La recomendación inicial es revisar el historial de mantenimiento, "
            "anotar cuándo aparece el síntoma y solicitar una inspección si persiste."
        )

    ai_query = models.SwmAiQuery(
        vehicle_id=payload.vehicle_id,
        symptom=payload.symptom,
        ai_response=response,
    )

    db.add(ai_query)
    db.commit()
    db.refresh(ai_query)

    return ai_query
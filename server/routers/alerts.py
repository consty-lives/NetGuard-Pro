from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from server.database import get_db
from server import models

router = APIRouter()

@router.get("/")
def get_alerts(db: Session = Depends(get_db)):
    """
    Récupérer toutes les alertes
    """
    return db.query(models.Alert).all()

@router.post("/")
def create_alert(
    agent_id: int,
    alert_type: str,
    severity: str,
    description: str,
    source_ip: str,
    db: Session = Depends(get_db)
):
    """
    Créer une nouvelle alerte
    """
    alert = models.Alert(
        agent_id=agent_id,
        alert_type=alert_type,
        severity=severity,
        description=description,
        source_ip=source_ip
    )
    db.add(alert)
    db.commit()
    db.refresh(alert)
    return alert

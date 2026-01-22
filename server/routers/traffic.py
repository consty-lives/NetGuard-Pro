from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from server.database import get_db
from server import models

router = APIRouter()

@router.get("/")
def get_traffic(db: Session = Depends(get_db)):
    """
    Récupérer toutes les données de trafic
    """
    return db.query(models.TrafficData).all()

@router.post("/")
def create_traffic(
    agent_id: int,
    source_ip: str,
    dest_ip: str,
    source_port: int,
    dest_port: int,
    protocol: str,
    packet_size: int,
    db: Session = Depends(get_db)
):
    """
    Ajouter une nouvelle donnée de trafic
    """
    traffic = models.TrafficData(
        agent_id=agent_id,
        source_ip=source_ip,
        dest_ip=dest_ip,
        source_port=source_port,
        dest_port=dest_port,
        protocol=protocol,
        packet_size=packet_size
    )
    db.add(traffic)
    db.commit()
    db.refresh(traffic)
    return traffic

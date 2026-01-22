from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from server.database import get_db
from server import models
from datetime import datetime

router = APIRouter()

@router.get("/")
def get_agents(db: Session = Depends(get_db)):
    """
    Récupérer tous les agents
    """
    return db.query(models.Agent).all()

@router.post("/register")
def register_agent(name: str, ip_address: str, db: Session = Depends(get_db)):
    """
    Enregistrer un nouvel agent
    """
    existing_agent = db.query(models.Agent).filter(models.Agent.name == name).first()
    if existing_agent:
        raise HTTPException(status_code=400, detail="Agent déjà enregistré")
    
    new_agent = models.Agent(name=name, ip_address=ip_address)
    db.add(new_agent)
    db.commit()
    db.refresh(new_agent)
    return new_agent

@router.put("/{agent_id}/heartbeat")
def update_heartbeat(agent_id: int, db: Session = Depends(get_db)):
    """
    Mettre à jour le heartbeat d'un agent
    """
    agent = db.query(models.Agent).filter(models.Agent.id == agent_id).first()
    if not agent:
        raise HTTPException(status_code=404, detail="Agent non trouvé")
    
    agent.last_heartbeat = datetime.utcnow()
    agent.status = "active"
    db.commit()
    return {"message": "Heartbeat mis à jour"}

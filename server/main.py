from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse
from fastapi import Request
from server.services.socket_service import get_collector_instance, start_collector_server
from typing import Dict
from sqlalchemy.orm import Session
from typing import List
import asyncio
import logging
import os
from fastapi.templating import Jinja2Templates
from server.database import engine, SessionLocal
from server.models import Base
from server.routers import agents, traffic, alerts, dashboard
from datetime import datetime
from server.services.collector import CollectorServer
from pydantic import BaseModel, EmailStr
from typing import List, Optional
from server.services.notifier_config import (
    get_notifier_instance,
    initialize_notifier,
    initialize_notifier_for_gmail,
    initialize_notifier_for_outlook,
    shutdown_notifier
)

from . import models
from .database import engine, get_db

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("netguard")

# Créer les tables
models.Base.metadata.create_all(bind=engine)

# Initialiser FastAPI
app = FastAPI(
    title="NetGuard Pro API",
    description="API de supervision et détection d'intrusions réseau",
    version="1.0.0"
)

# Servir les fichiers statiques

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

STATIC_DIR = os.path.join(BASE_DIR, "static")
TEMPLATES_DIR = os.path.join(BASE_DIR, "templates")

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
templates = Jinja2Templates(directory=TEMPLATES_DIR)

# app.mount("/static", StaticFiles(directory="server/static"), name="static")

app.include_router(agents.router, prefix="/api/agents", tags=["Agents"])
app.include_router(traffic.router, prefix="/api/traffic", tags=["Traffic"])
app.include_router(alerts.router, prefix="/api/alerts", tags=["Alerts"])
app.include_router(dashboard.router, tags=["Dashboard"])

# --- ENDPOINTS ---

@app.get("/", response_class=HTMLResponse)
async def dashboard_page(request: Request):
    return templates.TemplateResponse(
        "dashboard.html",
        {"request": request}
    )

# @app.get("/", response_class=HTMLResponse)
# async def read_root():
  #  """Page d'accueil du dashboard"""
   # with open("templates/dashboard.html", "r") as f:
    #    return f.read()

@app.get("/api/health")
async def health_check():
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat()
    }

# --- ENDPOINTS AGENTS ---

@app.post("/api/agents/register")
async def register_agent(name: str, ip_address: str, db: Session = Depends(get_db)):
    """Enregistrer un nouvel agent"""
    # Vérifier si l'agent existe déjà
    existing_agent = db.query(models.Agent).filter(models.Agent.name == name).first()
    if existing_agent:
        raise HTTPException(status_code=400, detail="Agent déjà enregistré")
    
    # Créer le nouvel agent
    new_agent = models.Agent(name=name, ip_address=ip_address)
    db.add(new_agent)
    db.commit()
    db.refresh(new_agent)
    
    return {
        "message": "Agent enregistré avec succès",
        "agent_id": new_agent.id,
        "name": new_agent.name
    }

@app.get("/api/agents")
async def get_agents(db: Session = Depends(get_db)):
    """Récupérer la liste des agents"""
    agents = db.query(models.Agent).all()
    return {
        "total": len(agents),
        "agents": [
            {
                "id": agent.id,
                "name": agent.name,
                "ip_address": agent.ip_address,
                "status": agent.status,
                "last_heartbeat": agent.last_heartbeat.isoformat() if agent.last_heartbeat else None
            }
            for agent in agents
        ]
    }

@app.put("/api/agents/{agent_id}/heartbeat")
async def update_heartbeat(agent_id: int, db: Session = Depends(get_db)):
    """Mettre à jour le heartbeat d'un agent"""
    agent = db.query(models.Agent).filter(models.Agent.id == agent_id).first()
    if not agent:
        raise HTTPException(status_code=404, detail="Agent non trouvé")
    
    agent.last_heartbeat = datetime.utcnow()
    agent.status = "active"
    db.commit()
    
    return {"message": "Heartbeat mis à jour"}

# --- ENDPOINTS TRAFIC ---

@app.post("/api/traffic")
async def receive_traffic_data(
    agent_id: int,
    source_ip: str,
    dest_ip: str,
    source_port: int,
    dest_port: int,
    protocol: str,
    packet_size: int,
    flags: str = None,
    db: Session = Depends(get_db)
):
    """Recevoir des données de trafic d'un agent"""
    traffic = models.TrafficData(
        agent_id=agent_id,
        source_ip=source_ip,
        dest_ip=dest_ip,
        source_port=source_port,
        dest_port=dest_port,
        protocol=protocol,
        packet_size=packet_size,
        flags=flags
    )
    db.add(traffic)
    db.commit()
    
    return {"message": "Données de trafic enregistrées", "id": traffic.id}

@app.get("/api/traffic/recent")
async def get_recent_traffic(limit: int = 100, db: Session = Depends(get_db)):
    """Récupérer le trafic récent"""
    traffic = db.query(models.TrafficData)\
        .order_by(models.TrafficData.timestamp.desc())\
        .limit(limit)\
        .all()
    
    return {
        "total": len(traffic),
        "traffic": [
            {
                "id": t.id,
                "agent_id": t.agent_id,
                "source_ip": t.source_ip,
                "dest_ip": t.dest_ip,
                "protocol": t.protocol,
                "timestamp": t.timestamp.isoformat()
            }
            for t in traffic
        ]
    }

# --- ENDPOINTS ALERTES ---

@app.post("/api/alerts")
async def create_alert(
    agent_id: int,
    alert_type: str,
    severity: str,
    description: str,
    source_ip: str,
    db: Session = Depends(get_db)
):
    """Créer une nouvelle alerte"""
    alert = models.Alert(
        agent_id=agent_id,
        alert_type=alert_type,
        severity=severity,
        description=description,
        source_ip=source_ip
    )
    db.add(alert)
    db.commit()
    
    # TODO: Envoyer notification SMTP si critique
    
    return {"message": "Alerte créée", "alert_id": alert.id}

@app.get("/api/alerts")
async def get_alerts(resolved: bool = None, db: Session = Depends(get_db)):
    """Récupérer les alertes"""
    query = db.query(models.Alert)
    if resolved is not None:
        query = query.filter(models.Alert.resolved == resolved)
    
    alerts = query.order_by(models.Alert.timestamp.desc()).all()
    
    return {
        "total": len(alerts),
        "alerts": [
            {
                "id": a.id,
                "agent_id": a.agent_id,
                "type": a.alert_type,
                "severity": a.severity,
                "description": a.description,
                "source_ip": a.source_ip,
                "timestamp": a.timestamp.isoformat(),
                "resolved": a.resolved
            }
            for a in alerts
        ]
    }

# --- ENDPOINTS STATISTIQUES ---

@app.get("/api/statistics/{agent_id}")
async def get_agent_statistics(agent_id: int, db: Session = Depends(get_db)):
    """Récupérer les statistiques d'un agent"""
    stats = db.query(models.Statistics)\
        .filter(models.Statistics.agent_id == agent_id)\
        .order_by(models.Statistics.timestamp.desc())\
        .first()
    
    if not stats:
        return {"message": "Aucune statistique disponible"}
    
    return {
        "agent_id": stats.agent_id,
        "total_packets": stats.total_packets,
        "tcp_packets": stats.tcp_packets,
        "udp_packets": stats.udp_packets,
        "icmp_packets": stats.icmp_packets,
        "total_bytes": stats.total_bytes,
        "timestamp": stats.timestamp.isoformat()
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("server.main:app", host="0.0.0.0", port=8000, reload=True)
   # uvicorn.run(app, host="0.0.0.0", port=8000)


# Ces endpoints s'ajoutent à l'application FastAPI existante

collector = CollectorServer(host="0.0.0.0", port=9000)

@app.on_event("startup")
async def startup_event():
    logger.info("Démarrage du serveur de collecte...")
    collector.start()


@app.on_event("shutdown")
async def shutdown_event():
    """Arrêter le serveur socket à l'arrêt de FastAPI"""
    logger.info("Arrêt du serveur de collecte...")
    collector.stop()
    if collector:
        collector.stop()
    logger.info("Serveur de collecte arrêté")


# --- ENDPOINTS MONITORING SOCKET ---

@app.get("/api/socket/status")
async def get_socket_status():
    """Obtenir le statut du serveur socket"""
    try:
        collector = get_collector_instance()
        stats = collector.get_statistics()
        connections = collector.get_active_connections()
        
        return {
            "status": "running" if collector.base_server.running else "stopped",
            "statistics": stats,
            "active_connections": len(connections),
            "connections": connections
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erreur: {str(e)}")


@app.get("/api/socket/connections")
async def get_socket_connections():
    """Obtenir la liste des connexions actives"""
    try:
        collector = get_collector_instance()
        connections = collector.get_active_connections()
        
        return {
            "total": len(connections),
            "connections": connections
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erreur: {str(e)}")


@app.get("/api/socket/statistics")
async def get_socket_statistics():
    """Obtenir les statistiques du serveur socket"""
    try:
        collector = get_collector_instance()
        stats = collector.get_statistics()
        
        return stats
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erreur: {str(e)}")


@app.post("/api/socket/broadcast")
async def broadcast_to_agents(message: Dict):
    """
    Envoyer un message à tous les agents connectés
    
    Body:
        message: Message à diffuser (JSON)
    """
    try:
        collector = get_collector_instance()
        collector.broadcast_message(message)
        
        return {
            "message": "Message diffusé à tous les agents",
            "recipients": len(collector.get_active_connections())
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erreur: {str(e)}")


@app.post("/api/socket/command/{agent_id}")
async def send_command_to_agent(agent_id: int, command: Dict):
    """
    Envoyer une commande à un agent spécifique
    
    Args:
        agent_id: ID de l'agent cible
        command: Commande à envoyer (JSON)
    """
    try:
        collector = get_collector_instance()
        connections = collector.get_active_connections()
        
        # Trouver la connexion de l'agent
        target_conn = None
        for conn in connections:
            if conn.get('agent_id') == agent_id:
                target_conn = conn
                break
        
        if not target_conn:
            raise HTTPException(
                status_code=404,
                detail=f"Agent {agent_id} non connecté"
            )
        
        # Envoyer la commande
        # TODO: Implémenter l'envoi direct à un agent spécifique
        
        return {
            "message": f"Commande envoyée à l'agent {agent_id}",
            "command": command
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erreur: {str(e)}")


# --- ENDPOINTS DE DIAGNOSTIC ---

@app.get("/api/system/health")
async def system_health():
    """Vérifier la santé globale du système"""
    try:
        # Vérifier la base de données
        db = SessionLocal()
        try:
            db.execute("SELECT 1")
            db_status = "healthy"
        except Exception as e:
            db_status = f"unhealthy: {str(e)}"
        finally:
            db.close()
        
        # Vérifier le serveur socket
        try:
            collector = get_collector_instance()
            socket_status = "healthy" if collector.base_server.running else "stopped"
        except Exception as e:
            socket_status = f"unhealthy: {str(e)}"
        
        # Compter les agents actifs
        agents_count = db.query(models.Agent).filter(
            models.Agent.status == "active"
        ).count()
        
        # Compter les alertes non résolues
        unresolved_alerts = db.query(models.Alert).filter(
            models.Alert.resolved == False
        ).count()
        
        overall_status = "healthy"
        if db_status != "healthy" or socket_status != "healthy":
            overall_status = "degraded"
        
        return {
            "status": overall_status,
            "timestamp": datetime.utcnow().isoformat(),
            "components": {
                "database": db_status,
                "socket_server": socket_status,
                "api": "healthy"
            },
            "metrics": {
                "active_agents": agents_count,
                "unresolved_alerts": unresolved_alerts
            }
        }
    except Exception as e:
        return {
            "status": "unhealthy",
            "error": str(e),
            "timestamp": datetime.utcnow().isoformat()
        }




# --- MODÈLES PYDANTIC ---

class SMTPConfig(BaseModel):
    """Configuration SMTP"""
    smtp_host: str
    smtp_port: int
    username: str
    password: str
    from_email: EmailStr
    default_recipients: List[EmailStr]
    from_name: str = "NetGuard Pro"
    use_tls: bool = True
    use_ssl: bool = False


class GmailConfig(BaseModel):
    """Configuration Gmail simplifiée"""
    email: EmailStr
    app_password: str
    default_recipients: List[EmailStr]


class OutlookConfig(BaseModel):
    """Configuration Outlook simplifiée"""
    email: EmailStr
    password: str
    default_recipients: List[EmailStr]


class TestEmailRequest(BaseModel):
    """Requête pour envoyer un email de test"""
    recipients: Optional[List[EmailStr]] = None


class ManualAlertRequest(BaseModel):
    """Requête pour envoyer une alerte manuelle"""
    alert_type: str
    severity: str
    description: str
    source_ip: str
    agent_id: int
    details: Optional[dict] = None
    recipients: Optional[List[EmailStr]] = None


# --- ENDPOINTS ---

@app.post("/api/notifications/configure")
async def configure_notifications(config: SMTPConfig):
    """
    Configurer le système de notifications SMTP
    
    Body: Configuration SMTP complète
    """
    try:
        notifier = initialize_notifier(
            smtp_host=config.smtp_host,
            smtp_port=config.smtp_port,
            username=config.username,
            password=config.password,
            from_email=config.from_email,
            default_recipients=config.default_recipients,
            from_name=config.from_name,
            use_tls=config.use_tls,
            use_ssl=config.use_ssl
        )
        
        return {
            "message": "Configuration SMTP enregistrée avec succès",
            "recipients_count": len(config.default_recipients)
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erreur de configuration: {str(e)}")


@app.post("/api/notifications/configure/gmail")
async def configure_gmail(config: GmailConfig):
    """
    Configurer les notifications avec Gmail
    
    Body:
        email: Adresse Gmail
        app_password: Mot de passe d'application Gmail
        default_recipients: Liste d'emails destinataires
    """
    try:
        notifier = initialize_notifier_for_gmail(
            email=config.email,
            app_password=config.app_password,
            default_recipients=config.default_recipients
        )
        
        return {
            "message": "Configuration Gmail enregistrée avec succès",
            "from_email": config.email,
            "recipients_count": len(config.default_recipients)
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erreur de configuration Gmail: {str(e)}")


@app.post("/api/notifications/configure/outlook")
async def configure_outlook(config: OutlookConfig):
    """
    Configurer les notifications avec Outlook
    
    Body:
        email: Adresse Outlook
        password: Mot de passe Outlook
        default_recipients: Liste d'emails destinataires
    """
    try:
        notifier = initialize_notifier_for_outlook(
            email=config.email,
            password=config.password,
            default_recipients=config.default_recipients
        )
        
        return {
            "message": "Configuration Outlook enregistrée avec succès",
            "from_email": config.email,
            "recipients_count": len(config.default_recipients)
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erreur de configuration Outlook: {str(e)}")


@app.get("/api/notifications/status")
async def get_notification_status():
    """Obtenir le statut du système de notifications"""
    try:
        notifier = get_notifier_instance()
        
        if not notifier:
            return {
                "configured": False,
                "message": "Système de notifications non configuré"
            }
        
        stats = notifier.get_statistics()
        
        return {
            "configured": True,
            "smtp_host": notifier.config.smtp_host,
            "smtp_port": notifier.config.smtp_port,
            "from_email": notifier.config.from_email,
            "default_recipients": notifier.default_recipients,
            "statistics": stats
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erreur: {str(e)}")


@app.post("/api/notifications/test")
async def send_test_email(request: TestEmailRequest):
    """
    Envoyer un email de test
    
    Body (optionnel):
        recipients: Liste d'emails (utilise default_recipients si non spécifié)
    """
    try:
        notifier = get_notifier_instance()
        
        if not notifier:
            raise HTTPException(
                status_code=400,
                detail="Système de notifications non configuré. Configurez-le d'abord."
            )
        
        success = notifier.send_test_email(to_emails=request.recipients)
        
        if success:
            return {
                "message": "Email de test envoyé avec succès",
                "recipients": request.recipients or notifier.default_recipients
            }
        else:
            raise HTTPException(status_code=500, detail="Échec de l'envoi de l'email de test")
            
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erreur: {str(e)}")


@app.post("/api/notifications/send-alert")
async def send_manual_alert(request: ManualAlertRequest):
    """
    Envoyer manuellement une alerte par email
    
    Body:
        alert_type: Type d'alerte
        severity: Sévérité (low, medium, high, critical)
        description: Description de l'alerte
        source_ip: IP source
        agent_id: ID de l'agent
        details: Détails supplémentaires (optionnel)
        recipients: Destinataires (optionnel)
    """
    try:
        notifier = get_notifier_instance()
        
        if not notifier:
            raise HTTPException(
                status_code=400,
                detail="Système de notifications non configuré"
            )
        
        alert_data = {
            "alert_type": request.alert_type,
            "severity": request.severity,
            "description": request.description,
            "source_ip": request.source_ip,
            "agent_id": request.agent_id,
            "details": request.details or {}
        }
        
        success = notifier.send_alert_email(
            alert=alert_data,
            to_emails=request.recipients
        )
        
        if success:
            return {
                "message": "Alerte envoyée avec succès",
                "alert_type": request.alert_type,
                "severity": request.severity,
                "recipients": request.recipients or notifier.default_recipients
            }
        else:
            raise HTTPException(status_code=500, detail="Échec de l'envoi de l'alerte")
            
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erreur: {str(e)}")


@app.get("/api/notifications/statistics")
async def get_notification_statistics():
    """Obtenir les statistiques d'envoi d'emails"""
    try:
        notifier = get_notifier_instance()
        
        if not notifier:
            return {
                "configured": False,
                "statistics": None
            }
        
        return {
            "configured": True,
            "statistics": notifier.get_statistics()
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erreur: {str(e)}")


@app.post("/api/notifications/shutdown")
async def shutdown_notification_system():
    """Arrêter le système de notifications"""
    try:
        shutdown_notifier()
        return {"message": "Système de notifications arrêté"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erreur: {str(e)}")


# --- STARTUP/SHUTDOWN EVENTS ---

@app.on_event("startup")
async def startup_notification_system():
    """Initialiser le système de notifications au démarrage"""
    from services.notifier_config import initialize_notifier_from_env
    
    try:
        notifier = initialize_notifier_from_env()
        if notifier:
            logger.info("✅ Système de notifications initialisé depuis les variables d'environnement")
        else:
            logger.warning("⚠️  Système de notifications non configuré. Utilisez les endpoints /api/notifications/configure")
    except Exception as e:
        logger.error(f"❌ Erreur lors de l'initialisation des notifications: {e}")


@app.on_event("shutdown")
async def shutdown_notification_system_event():
    """Arrêter le système de notifications à l'arrêt"""
    shutdown_notifier()

"""
Endpoints supplémentaires pour le monitoring du serveur socket
À ajouter dans server/main.py
"""

# Ces endpoints s'ajoutent à l'application FastAPI existante

@app.on_event("startup")
async def startup_event():
    """Démarrer le serveur socket au démarrage de FastAPI"""
    logger.info("Démarrage du serveur de collecte...")
    start_collector_server(host='0.0.0.0', port=9000)
    logger.info("Serveur de collecte démarré")


@app.on_event("shutdown")
async def shutdown_event():
    """Arrêter le serveur socket à l'arrêt de FastAPI"""
    logger.info("Arrêt du serveur de collecte...")
    collector = get_collector_instance()
    if collector:
        collector.stop()
    logger.info("Serveur de collecte arrêté")


# --- ENDPOINTS MONITORING SOCKET ---

@app.get("/api/socket/status")
async def get_socket_status():
    """Obtenir le statut du serveur socket"""
    try:
        collector = get_collector_instance()
        stats = collector.get_statistics()
        connections = collector.get_active_connections()
        
        return {
            "status": "running" if collector.base_server.running else "stopped",
            "statistics": stats,
            "active_connections": len(connections),
            "connections": connections
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erreur: {str(e)}")


@app.get("/api/socket/connections")
async def get_socket_connections():
    """Obtenir la liste des connexions actives"""
    try:
        collector = get_collector_instance()
        connections = collector.get_active_connections()
        
        return {
            "total": len(connections),
            "connections": connections
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erreur: {str(e)}")


@app.get("/api/socket/statistics")
async def get_socket_statistics():
    """Obtenir les statistiques du serveur socket"""
    try:
        collector = get_collector_instance()
        stats = collector.get_statistics()
        
        return stats
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erreur: {str(e)}")


@app.post("/api/socket/broadcast")
async def broadcast_to_agents(message: Dict):
    """
    Envoyer un message à tous les agents connectés
    
    Body:
        message: Message à diffuser (JSON)
    """
    try:
        collector = get_collector_instance()
        collector.broadcast_message(message)
        
        return {
            "message": "Message diffusé à tous les agents",
            "recipients": len(collector.get_active_connections())
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erreur: {str(e)}")


@app.post("/api/socket/command/{agent_id}")
async def send_command_to_agent(agent_id: int, command: Dict):
    """
    Envoyer une commande à un agent spécifique
    
    Args:
        agent_id: ID de l'agent cible
        command: Commande à envoyer (JSON)
    """
    try:
        collector = get_collector_instance()
        connections = collector.get_active_connections()
        
        # Trouver la connexion de l'agent
        target_conn = None
        for conn in connections:
            if conn.get('agent_id') == agent_id:
                target_conn = conn
                break
        
        if not target_conn:
            raise HTTPException(
                status_code=404,
                detail=f"Agent {agent_id} non connecté"
            )
        
        # Envoyer la commande
        # TODO: Implémenter l'envoi direct à un agent spécifique
        
        return {
            "message": f"Commande envoyée à l'agent {agent_id}",
            "command": command
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erreur: {str(e)}")


# --- ENDPOINTS DE DIAGNOSTIC ---

@app.get("/api/system/health")
async def system_health():
    """Vérifier la santé globale du système"""
    try:
        # Vérifier la base de données
        db = SessionLocal()
        try:
            db.execute("SELECT 1")
            db_status = "healthy"
        except Exception as e:
            db_status = f"unhealthy: {str(e)}"
        finally:
            db.close()
        
        # Vérifier le serveur socket
        try:
            collector = get_collector_instance()
            socket_status = "healthy" if collector.base_server.running else "stopped"
        except Exception as e:
            socket_status = f"unhealthy: {str(e)}"
        
        # Compter les agents actifs
        agents_count = db.query(models.Agent).filter(
            models.Agent.status == "active"
        ).count()
        
        # Compter les alertes non résolues
        unresolved_alerts = db.query(models.Alert).filter(
            models.Alert.resolved == False
        ).count()
        
        overall_status = "healthy"
        if db_status != "healthy" or socket_status != "healthy":
            overall_status = "degraded"
        
        return {
            "status": overall_status,
            "timestamp": datetime.utcnow().isoformat(),
            "components": {
                "database": db_status,
                "socket_server": socket_status,
                "api": "healthy"
            },
            "metrics": {
                "active_agents": agents_count,
                "unresolved_alerts": unresolved_alerts
            }
        }
    except Exception as e:
        return {
            "status": "unhealthy",
            "error": str(e),
            "timestamp": datetime.utcnow().isoformat()
        }
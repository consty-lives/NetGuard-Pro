from sqlalchemy import Column, Integer, String, DateTime, Float, Boolean, Text
from datetime import datetime
from .database import Base

class Agent(Base):
    """Modèle pour les agents de supervision"""
    __tablename__ = "agents"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, index=True)
    ip_address = Column(String)
    status = Column(String, default="active")  # active, inactive, error
    last_heartbeat = Column(DateTime, default=datetime.utcnow)
    created_at = Column(DateTime, default=datetime.utcnow)
    
class TrafficData(Base):
    """Modèle pour les données de trafic capturées"""
    __tablename__ = "traffic_data"
    
    id = Column(Integer, primary_key=True, index=True)
    agent_id = Column(Integer)
    timestamp = Column(DateTime, default=datetime.utcnow)
    source_ip = Column(String)
    dest_ip = Column(String)
    source_port = Column(Integer)
    dest_port = Column(Integer)
    protocol = Column(String)
    packet_size = Column(Integer)
    flags = Column(String, nullable=True)
    
class Alert(Base):
    """Modèle pour les alertes de sécurité"""
    __tablename__ = "alerts"
    
    id = Column(Integer, primary_key=True, index=True)
    agent_id = Column(Integer)
    alert_type = Column(String)  # port_scan, syn_flood, abnormal_traffic
    severity = Column(String)  # low, medium, high, critical
    description = Column(Text)
    source_ip = Column(String)
    timestamp = Column(DateTime, default=datetime.utcnow)
    resolved = Column(Boolean, default=False)
    
class Statistics(Base):
    """Modèle pour les statistiques"""
    __tablename__ = "statistics"
    
    id = Column(Integer, primary_key=True, index=True)
    agent_id = Column(Integer)
    timestamp = Column(DateTime, default=datetime.utcnow)
    total_packets = Column(Integer, default=0)
    tcp_packets = Column(Integer, default=0)
    udp_packets = Column(Integer, default=0)
    icmp_packets = Column(Integer, default=0)
    total_bytes = Column(Float, default=0.0)
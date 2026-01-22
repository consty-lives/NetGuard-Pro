"""
Agent de supervision NetGuard Pro
Capture et analyse le trafic réseau avec Scapy
"""

import socket
import json
import time
import threading
from datetime import datetime
from typing import Dict, List, Optional
import logging

from scapy.all import sniff, IP, TCP, UDP, ICMP
from .detectors.port_scan import PortScanDetector
from .detectors.syn_flood import SynFloodDetector
from .client import NetGuardClient

# Configuration du logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class SupervisionAgent:
    """Agent de supervision réseau"""
    
    def __init__(
        self,
        agent_name: str,
        agent_ip: str,
        server_host: str = "localhost",
        server_port: int = 9000,
        api_url: str = "http://localhost:8000",
        interface: Optional[str] = None
    ):
        """
        Initialiser l'agent de supervision
        
        Args:
            agent_name: Nom unique de l'agent
            agent_ip: Adresse IP de l'agent
            server_host: Hôte du serveur socket
            server_port: Port du serveur socket
            api_url: URL de l'API FastAPI
            interface: Interface réseau à surveiller (None = toutes)
        """
        self.agent_name = agent_name
        self.agent_ip = agent_ip
        self.interface = interface
        
        # Client pour communiquer avec le serveur
        self.client = NetGuardClient(server_host, server_port, api_url)
        
        # Détecteurs d'anomalies
        self.port_scan_detector = PortScanDetector(threshold=10, time_window=60)
        self.syn_flood_detector = SynFloodDetector(threshold=100, time_window=10)
        
        # Statistiques locales
        self.stats = {
            "total_packets": 0,
            "tcp_packets": 0,
            "udp_packets": 0,
            "icmp_packets": 0,
            "total_bytes": 0
        }
        
        # Agent ID (sera assigné lors de l'enregistrement)
        self.agent_id = None
        
        # Flag pour arrêter l'agent
        self.running = False
        
        # Thread pour le heartbeat
        self.heartbeat_thread = None
        
    def register(self) -> bool:
        """Enregistrer l'agent auprès du serveur"""
        try:
            result = self.client.register_agent(self.agent_name, self.agent_ip)
            if result:
                self.agent_id = result.get("agent_id")
                logger.info(f"Agent enregistré avec succès. ID: {self.agent_id}")
                return True
            return False
        except Exception as e:
            logger.error(f"Erreur lors de l'enregistrement: {e}")
            return False
    
    def start_heartbeat(self):
        """Démarrer le thread de heartbeat"""
        def heartbeat_loop():
            while self.running:
                try:
                    self.client.send_heartbeat(self.agent_id)
                    logger.debug(f"Heartbeat envoyé pour l'agent {self.agent_id}")
                except Exception as e:
                    logger.error(f"Erreur lors de l'envoi du heartbeat: {e}")
                time.sleep(30)  # Heartbeat toutes les 30 secondes
        
        self.heartbeat_thread = threading.Thread(target=heartbeat_loop, daemon=True)
        self.heartbeat_thread.start()
        logger.info("Thread de heartbeat démarré")
    
    def process_packet(self, packet):
        """
        Traiter un paquet capturé
        
        Args:
            packet: Paquet Scapy capturé
        """
        try:
            # Vérifier si le paquet a une couche IP
            if not packet.haslayer(IP):
                return
            
            ip_layer = packet[IP]
            
            # Extraire les informations de base
            source_ip = ip_layer.src
            dest_ip = ip_layer.dst
            protocol = None
            source_port = 0
            dest_port = 0
            flags = None
            packet_size = len(packet)
            
            # Mettre à jour les statistiques
            self.stats["total_packets"] += 1
            self.stats["total_bytes"] += packet_size
            
            # Analyser selon le protocole
            if packet.haslayer(TCP):
                protocol = "TCP"
                tcp_layer = packet[TCP]
                source_port = tcp_layer.sport
                dest_port = tcp_layer.dport
                flags = str(tcp_layer.flags)
                self.stats["tcp_packets"] += 1
                
                # Détection SYN Flood
                if 'S' in flags and 'A' not in flags:  # Paquet SYN
                    alert = self.syn_flood_detector.analyze(source_ip, dest_ip, dest_port)
                    if alert:
                        self.send_alert(alert)
                
                # Détection Port Scan
                scan_alert = self.port_scan_detector.analyze(source_ip, dest_ip, dest_port)
                if scan_alert:
                    self.send_alert(scan_alert)
                    
            elif packet.haslayer(UDP):
                protocol = "UDP"
                udp_layer = packet[UDP]
                source_port = udp_layer.sport
                dest_port = udp_layer.dport
                self.stats["udp_packets"] += 1
                
            elif packet.haslayer(ICMP):
                protocol = "ICMP"
                self.stats["icmp_packets"] += 1
            
            # Envoyer les données au serveur via socket
            traffic_data = {
                "agent_id": self.agent_id,
                "timestamp": datetime.utcnow().isoformat(),
                "source_ip": source_ip,
                "dest_ip": dest_ip,
                "source_port": source_port,
                "dest_port": dest_port,
                "protocol": protocol,
                "packet_size": packet_size,
                "flags": flags
            }
            
            # Envoyer via socket (ne pas bloquer la capture)
            threading.Thread(
                target=self.client.send_traffic_data,
                args=(traffic_data,),
                daemon=True
            ).start()
            
        except Exception as e:
            logger.error(f"Erreur lors du traitement du paquet: {e}")
    
    def send_alert(self, alert: Dict):
        """
        Envoyer une alerte au serveur
        
        Args:
            alert: Dictionnaire contenant les informations de l'alerte
        """
        try:
            alert["agent_id"] = self.agent_id
            self.client.send_alert(alert)
            logger.warning(f"Alerte envoyée: {alert['alert_type']} - {alert['description']}")
        except Exception as e:
            logger.error(f"Erreur lors de l'envoi de l'alerte: {e}")
    
    def send_statistics(self):
        """Envoyer les statistiques au serveur"""
        try:
            stats_data = {
                "agent_id": self.agent_id,
                "timestamp": datetime.utcnow().isoformat(),
                **self.stats
            }
            self.client.send_statistics(stats_data)
            logger.info(f"Statistiques envoyées: {self.stats['total_packets']} paquets")
        except Exception as e:
            logger.error(f"Erreur lors de l'envoi des statistiques: {e}")
    
    def start_capture(self, packet_count: int = 0):
        """
        Démarrer la capture de paquets
        
        Args:
            packet_count: Nombre de paquets à capturer (0 = infini)
        """
        self.running = True
        
        # Enregistrer l'agent
        if not self.register():
            logger.error("Impossible d'enregistrer l'agent. Arrêt.")
            return
        
        # Connecter au serveur socket
        if not self.client.connect():
            logger.error("Impossible de se connecter au serveur socket. Arrêt.")
            return
        
        # Démarrer le heartbeat
        self.start_heartbeat()
        
        # Thread pour envoyer les statistiques périodiquement
        def stats_loop():
            while self.running:
                time.sleep(60)  # Toutes les 60 secondes
                self.send_statistics()
        
        stats_thread = threading.Thread(target=stats_loop, daemon=True)
        stats_thread.start()
        
        logger.info(f"Démarrage de la capture sur l'interface: {self.interface or 'toutes'}")
        logger.info(f"Agent {self.agent_name} (ID: {self.agent_id}) en surveillance...")
        
        try:
            # Démarrer la capture avec Scapy
            sniff(
                iface=self.interface,
                prn=self.process_packet,
                store=False,  # Ne pas stocker les paquets en mémoire
                count=packet_count
            )
        except KeyboardInterrupt:
            logger.info("Interruption par l'utilisateur")
        except Exception as e:
            logger.error(f"Erreur lors de la capture: {e}")
        finally:
            self.stop()
    
    def stop(self):
        """Arrêter l'agent"""
        logger.info("Arrêt de l'agent...")
        self.running = False
        
        # Envoyer les dernières statistiques
        self.send_statistics()
        
        # Déconnecter le client
        self.client.disconnect()
        
        logger.info("Agent arrêté")


if __name__ == "__main__":
    # Exemple d'utilisation
    import sys
    
    agent_name = sys.argv[1] if len(sys.argv) > 1 else "agent-001"
    interface = sys.argv[2] if len(sys.argv) > 2 else None
    
    agent = SupervisionAgent(
        agent_name=agent_name,
        agent_ip="192.168.1.100",  # À adapter
        interface=interface
    )
    
    agent.start_capture()
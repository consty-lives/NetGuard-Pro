"""
Client de communication pour l'agent NetGuard Pro
Gère les connexions socket TCP et les appels API REST
"""

import socket
import json
import requests
import logging
from typing import Dict, Optional

logger = logging.getLogger(__name__)


class NetGuardClient:
    """Client pour communiquer avec le serveur NetGuard"""
    
    def __init__(self, socket_host: str, socket_port: int, api_url: str):
        """
        Initialiser le client
        
        Args:
            socket_host: Hôte du serveur socket
            socket_port: Port du serveur socket
            api_url: URL de base de l'API REST
        """
        self.socket_host = socket_host
        self.socket_port = socket_port
        self.api_url = api_url.rstrip('/')
        
        # Socket TCP pour la communication en temps réel
        self.sock = None
        self.connected = False
    
    def connect(self) -> bool:
        """
        Se connecter au serveur socket
        
        Returns:
            True si la connexion réussit, False sinon
        """
        try:
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.sock.connect((self.socket_host, self.socket_port))
            self.connected = True
            logger.info(f"Connecté au serveur socket {self.socket_host}:{self.socket_port}")
            return True
        except Exception as e:
            logger.error(f"Erreur de connexion socket: {e}")
            self.connected = False
            return False
    
    def disconnect(self):
        """Fermer la connexion socket"""
        if self.sock:
            try:
                self.sock.close()
                logger.info("Déconnecté du serveur socket")
            except Exception as e:
                logger.error(f"Erreur lors de la déconnexion: {e}")
            finally:
                self.connected = False
                self.sock = None
    
    def send_socket_data(self, data: Dict) -> bool:
        """
        Envoyer des données via socket
        
        Args:
            data: Dictionnaire à envoyer
            
        Returns:
            True si l'envoi réussit, False sinon
        """
        if not self.connected or not self.sock:
            logger.warning("Socket non connecté")
            return False
        
        try:
            # Convertir en JSON et ajouter un délimiteur
            message = json.dumps(data) + "\n"
            self.sock.sendall(message.encode('utf-8'))
            return True
        except Exception as e:
            logger.error(f"Erreur lors de l'envoi socket: {e}")
            self.connected = False
            return False
    
    # --- Méthodes API REST ---
    
    def register_agent(self, name: str, ip_address: str) -> Optional[Dict]:
        """
        Enregistrer l'agent via l'API REST
        
        Args:
            name: Nom de l'agent
            ip_address: Adresse IP de l'agent
            
        Returns:
            Réponse du serveur ou None en cas d'erreur
        """
        try:
            response = requests.post(
                f"{self.api_url}/api/agents/register",
                params={"name": name, "ip_address": ip_address},
                timeout=10
            )
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            logger.error(f"Erreur lors de l'enregistrement: {e}")
            return None
    
    def send_heartbeat(self, agent_id: int) -> bool:
        """
        Envoyer un heartbeat via l'API REST
        
        Args:
            agent_id: ID de l'agent
            
        Returns:
            True si le heartbeat est envoyé avec succès
        """
        try:
            response = requests.put(
                f"{self.api_url}/api/agents/{agent_id}/heartbeat",
                timeout=5
            )
            response.raise_for_status()
            return True
        except requests.exceptions.RequestException as e:
            logger.error(f"Erreur lors de l'envoi du heartbeat: {e}")
            return False
    
    def send_alert(self, alert_data: Dict) -> bool:
        """
        Envoyer une alerte via l'API REST
        
        Args:
            alert_data: Données de l'alerte
            
        Returns:
            True si l'alerte est envoyée avec succès
        """
        try:
            response = requests.post(
                f"{self.api_url}/api/alerts",
                params=alert_data,
                timeout=10
            )
            response.raise_for_status()
            return True
        except requests.exceptions.RequestException as e:
            logger.error(f"Erreur lors de l'envoi de l'alerte: {e}")
            return False
    
    def send_statistics(self, stats_data: Dict) -> bool:
        """
        Envoyer des statistiques via socket
        
        Args:
            stats_data: Données statistiques
            
        Returns:
            True si les statistiques sont envoyées avec succès
        """
        stats_data["message_type"] = "statistics"
        return self.send_socket_data(stats_data)
    
    def send_traffic_data(self, traffic_data: Dict) -> bool:
        """
        Envoyer des données de trafic via socket
        
        Args:
            traffic_data: Données de trafic
            
        Returns:
            True si les données sont envoyées avec succès
        """
        traffic_data["message_type"] = "traffic"
        return self.send_socket_data(traffic_data)
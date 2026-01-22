"""
Serveur de collecte concurrent pour NetGuard Pro
Gère les connexions simultanées de plusieurs agents via socket TCP
"""

import socket
import threading
import json
import time
import logging
from datetime import datetime
from typing import Dict, List, Optional
from queue import Queue
import signal
import sys

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class AgentConnection:
    """Représente une connexion avec un agent"""
    
    def __init__(self, client_socket: socket.socket, address: tuple, agent_id: int = None):
        """
        Initialiser la connexion
        
        Args:
            client_socket: Socket du client
            address: Adresse (IP, port) du client
            agent_id: ID de l'agent (sera défini après identification)
        """
        self.socket = client_socket
        self.address = address
        self.agent_id = agent_id
        self.connected = True
        self.last_activity = time.time()
        self.packets_received = 0
        self.bytes_received = 0
        
    def __repr__(self):
        return f"AgentConnection(id={self.agent_id}, address={self.address}, packets={self.packets_received})"


class CollectorServer:
    """Serveur de collecte concurrent"""
    
    def __init__(
        self,
        host: str = '0.0.0.0',
        port: int = 9000,
        max_connections: int = 10,
        buffer_size: int = 4096,
        timeout: int = 300  # 5 minutes
    ):
        """
        Initialiser le serveur
        
        Args:
            host: Adresse d'écoute (0.0.0.0 = toutes les interfaces)
            port: Port d'écoute
            max_connections: Nombre maximum de connexions simultanées
            buffer_size: Taille du buffer de réception
            timeout: Timeout d'inactivité (secondes)
        """
        self.host = host
        self.port = port
        self.max_connections = max_connections
        self.buffer_size = buffer_size
        self.timeout = timeout
        
        # Socket serveur
        self.server_socket = None
        
        # Gestion des connexions
        self.connections: Dict[str, AgentConnection] = {}  # key: "ip:port"
        self.connections_lock = threading.Lock()
        
        # File d'attente pour les messages reçus
        self.message_queue = Queue()
        
        # Thread workers
        self.running = False
        self.accept_thread = None
        self.process_thread = None
        self.monitor_thread = None
        
        # Statistiques
        self.stats = {
            "total_connections": 0,
            "active_connections": 0,
            "total_messages": 0,
            "total_bytes": 0,
            "start_time": None
        }
        
        # Callbacks pour traiter les messages
        self.message_handlers = {
            "traffic": self._handle_traffic_data,
            "statistics": self._handle_statistics,
            "alert": self._handle_alert,
            "heartbeat": self._handle_heartbeat
        }
    
    def start(self):
        """Démarrer le serveur"""
        try:
            # Créer le socket serveur
            self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.server_socket.bind((self.host, self.port))
            self.server_socket.listen(self.max_connections)
            
            self.running = True
            self.stats["start_time"] = datetime.utcnow()
            
            logger.info(f"🚀 Serveur de collecte démarré sur {self.host}:{self.port}")
            logger.info(f"   Max connexions: {self.max_connections}")
            logger.info(f"   Timeout: {self.timeout}s")
            
            # Démarrer les threads
            self.accept_thread = threading.Thread(target=self._accept_connections, daemon=True)
            self.process_thread = threading.Thread(target=self._process_messages, daemon=True)
            self.monitor_thread = threading.Thread(target=self._monitor_connections, daemon=True)
            
            self.accept_thread.start()
            self.process_thread.start()
            self.monitor_thread.start()
            
            logger.info("✅ Tous les threads démarrés")
            
            # Maintenir le serveur actif
            while self.running:
                time.sleep(1)
                
        except Exception as e:
            logger.error(f"Erreur lors du démarrage du serveur: {e}")
            self.stop()
    
    def stop(self):
        """Arrêter le serveur"""
        logger.info("Arrêt du serveur de collecte...")
        self.running = False
        
        # Fermer toutes les connexions
        with self.connections_lock:
            for conn in list(self.connections.values()):
                try:
                    conn.socket.close()
                except:
                    pass
            self.connections.clear()
        
        # Fermer le socket serveur
        if self.server_socket:
            try:
                self.server_socket.close()
            except:
                pass
        
        logger.info("Serveur arrêté")
    
    def _accept_connections(self):
        """Thread pour accepter les nouvelles connexions"""
        logger.info("Thread d'acceptation démarré")
        
        while self.running:
            try:
                # Accepter une nouvelle connexion
                client_socket, address = self.server_socket.accept()
                
                # Vérifier le nombre de connexions
                with self.connections_lock:
                    if len(self.connections) >= self.max_connections:
                        logger.warning(f"Connexion refusée de {address}: limite atteinte")
                        client_socket.close()
                        continue
                
                logger.info(f"Nouvelle connexion de {address}")
                
                # Créer l'objet de connexion
                conn = AgentConnection(client_socket, address)
                
                # Ajouter aux connexions actives
                conn_key = f"{address[0]}:{address[1]}"
                with self.connections_lock:
                    self.connections[conn_key] = conn
                    self.stats["total_connections"] += 1
                    self.stats["active_connections"] = len(self.connections)
                
                # Créer un thread pour gérer cette connexion
                client_thread = threading.Thread(
                    target=self._handle_client,
                    args=(conn, conn_key),
                    daemon=True
                )
                client_thread.start()
                
            except Exception as e:
                if self.running:
                    logger.error(f"Erreur lors de l'acceptation de connexion: {e}")
    
    def _handle_client(self, conn: AgentConnection, conn_key: str):
        """
        Gérer la communication avec un client
        
        Args:
            conn: Objet de connexion
            conn_key: Clé unique de la connexion
        """
        logger.info(f"Thread client démarré pour {conn.address}")
        buffer = ""
        
        try:
            while self.running and conn.connected:
                # Recevoir les données
                data = conn.socket.recv(self.buffer_size)
                
                if not data:
                    logger.info(f"Connexion fermée par {conn.address}")
                    break
                
                # Décoder et ajouter au buffer
                buffer += data.decode('utf-8')
                conn.last_activity = time.time()
                conn.bytes_received += len(data)
                self.stats["total_bytes"] += len(data)
                
                # Traiter les messages complets (délimités par \n)
                while '\n' in buffer:
                    message, buffer = buffer.split('\n', 1)
                    
                    if message.strip():
                        try:
                            # Parser le JSON
                            msg_data = json.loads(message)
                            
                            # Identifier l'agent si nécessaire
                            if conn.agent_id is None and 'agent_id' in msg_data:
                                conn.agent_id = msg_data['agent_id']
                                logger.info(f"Agent {conn.agent_id} identifié depuis {conn.address}")
                            
                            # Ajouter à la file de traitement
                            self.message_queue.put((conn, msg_data))
                            conn.packets_received += 1
                            self.stats["total_messages"] += 1
                            
                        except json.JSONDecodeError as e:
                            logger.error(f"Message JSON invalide de {conn.address}: {e}")
                        except Exception as e:
                            logger.error(f"Erreur lors du traitement du message: {e}")
                
        except socket.timeout:
            logger.warning(f"Timeout pour {conn.address}")
        except Exception as e:
            logger.error(f"Erreur dans le thread client {conn.address}: {e}")
        finally:
            # Nettoyer la connexion
            self._disconnect_client(conn_key)
    
    def _disconnect_client(self, conn_key: str):
        """
        Déconnecter un client
        
        Args:
            conn_key: Clé de la connexion
        """
        with self.connections_lock:
            if conn_key in self.connections:
                conn = self.connections[conn_key]
                conn.connected = False
                
                try:
                    conn.socket.close()
                except:
                    pass
                
                del self.connections[conn_key]
                self.stats["active_connections"] = len(self.connections)
                
                logger.info(
                    f"Client déconnecté: {conn.address} "
                    f"(Agent ID: {conn.agent_id}, Paquets: {conn.packets_received})"
                )
    
    def _process_messages(self):
        """Thread pour traiter les messages de la file d'attente"""
        logger.info("Thread de traitement des messages démarré")
        
        while self.running:
            try:
                # Récupérer un message (avec timeout pour vérifier self.running)
                if not self.message_queue.empty():
                    conn, message = self.message_queue.get(timeout=1)
                    
                    # Déterminer le type de message
                    message_type = message.get('message_type', 'unknown')
                    
                    # Appeler le handler approprié
                    handler = self.message_handlers.get(message_type)
                    if handler:
                        try:
                            handler(conn, message)
                        except Exception as e:
                            logger.error(f"Erreur dans le handler {message_type}: {e}")
                    else:
                        logger.warning(f"Type de message inconnu: {message_type}")
                    
                    self.message_queue.task_done()
                else:
                    time.sleep(0.1)
                    
            except Exception as e:
                if self.running:
                    logger.error(f"Erreur dans le traitement des messages: {e}")
    
    def _monitor_connections(self):
        """Thread pour surveiller les connexions inactives"""
        logger.info("Thread de monitoring démarré")
        
        while self.running:
            try:
                time.sleep(30)  # Vérifier toutes les 30 secondes
                
                current_time = time.time()
                to_disconnect = []
                
                with self.connections_lock:
                    for conn_key, conn in self.connections.items():
                        # Vérifier l'inactivité
                        if current_time - conn.last_activity > self.timeout:
                            logger.warning(
                                f"Timeout d'inactivité pour {conn.address} "
                                f"(Agent {conn.agent_id})"
                            )
                            to_disconnect.append(conn_key)
                
                # Déconnecter les clients inactifs
                for conn_key in to_disconnect:
                    self._disconnect_client(conn_key)
                    
            except Exception as e:
                if self.running:
                    logger.error(f"Erreur dans le monitoring: {e}")
    
    # --- Handlers de messages ---
    
    def _handle_traffic_data(self, conn: AgentConnection, message: Dict):
        """
        Traiter les données de trafic
        
        Args:
            conn: Connexion de l'agent
            message: Message reçu
        """
        try:
            # Log basique
            if logger.isEnabledFor(logging.DEBUG):
                logger.debug(
                    f"Trafic de Agent {message.get('agent_id')}: "
                    f"{message.get('source_ip')} → {message.get('dest_ip')}:{message.get('dest_port')} "
                    f"[{message.get('protocol')}]"
                )
            
            # TODO: Sauvegarder dans la base de données
            # Ici, on pourrait utiliser une file d'attente vers le serveur FastAPI
            # ou écrire directement dans la DB
            
        except Exception as e:
            logger.error(f"Erreur lors du traitement des données de trafic: {e}")
    
    def _handle_statistics(self, conn: AgentConnection, message: Dict):
        """
        Traiter les statistiques
        
        Args:
            conn: Connexion de l'agent
            message: Message reçu
        """
        try:
            logger.info(
                f"Statistiques de Agent {message.get('agent_id')}: "
                f"{message.get('total_packets')} paquets, "
                f"{message.get('total_bytes', 0) / 1024 / 1024:.2f} MB"
            )
            
            # TODO: Sauvegarder dans la base de données
            
        except Exception as e:
            logger.error(f"Erreur lors du traitement des statistiques: {e}")
    
    def _handle_alert(self, conn: AgentConnection, message: Dict):
        """
        Traiter une alerte
        
        Args:
            conn: Connexion de l'agent
            message: Message reçu
        """
        try:
            logger.warning(
                f"⚠️  ALERTE de Agent {message.get('agent_id')}: "
                f"{message.get('alert_type')} - {message.get('severity')} - "
                f"{message.get('description')}"
            )
            
            # TODO: Sauvegarder l'alerte et envoyer notification SMTP
            
        except Exception as e:
            logger.error(f"Erreur lors du traitement de l'alerte: {e}")
    
    def _handle_heartbeat(self, conn: AgentConnection, message: Dict):
        """
        Traiter un heartbeat
        
        Args:
            conn: Connexion de l'agent
            message: Message reçu
        """
        try:
            if logger.isEnabledFor(logging.DEBUG):
                logger.debug(f"Heartbeat de Agent {message.get('agent_id')}")
            
        except Exception as e:
            logger.error(f"Erreur lors du traitement du heartbeat: {e}")
    
    # --- Méthodes utilitaires ---
    
    def get_active_connections(self) -> List[Dict]:
        """
        Obtenir la liste des connexions actives
        
        Returns:
            Liste des connexions avec leurs informations
        """
        with self.connections_lock:
            return [
                {
                    "address": conn.address,
                    "agent_id": conn.agent_id,
                    "packets_received": conn.packets_received,
                    "bytes_received": conn.bytes_received,
                    "last_activity": datetime.fromtimestamp(conn.last_activity).isoformat()
                }
                for conn in self.connections.values()
            ]
    
    def get_statistics(self) -> Dict:
        """
        Obtenir les statistiques du serveur
        
        Returns:
            Dictionnaire avec les statistiques
        """
        uptime = None
        if self.stats["start_time"]:
            uptime = (datetime.utcnow() - self.stats["start_time"]).total_seconds()
        
        return {
            **self.stats,
            "uptime_seconds": uptime,
            "messages_per_second": self.stats["total_messages"] / uptime if uptime else 0,
            "queue_size": self.message_queue.qsize()
        }
    
    def broadcast_message(self, message: Dict):
        """
        Envoyer un message à tous les agents connectés
        
        Args:
            message: Message à envoyer
        """
        message_str = json.dumps(message) + "\n"
        
        with self.connections_lock:
            for conn in self.connections.values():
                try:
                    conn.socket.sendall(message_str.encode('utf-8'))
                except Exception as e:
                    logger.error(f"Erreur lors de l'envoi à {conn.address}: {e}")


def signal_handler(signum, frame):
    """Gérer les signaux d'interruption"""
    logger.info(f"Signal {signum} reçu, arrêt du serveur...")
    if hasattr(signal_handler, 'server'):
        signal_handler.server.stop()
    sys.exit(0)


def main():
    """Fonction principale"""
    import argparse
    
    parser = argparse.ArgumentParser(description="Serveur de collecte NetGuard Pro")
    parser.add_argument('--host', default='0.0.0.0', help='Adresse d\'écoute')
    parser.add_argument('--port', type=int, default=9000, help='Port d\'écoute')
    parser.add_argument('--max-connections', type=int, default=10, help='Nombre max de connexions')
    parser.add_argument('--timeout', type=int, default=300, help='Timeout d\'inactivité (secondes)')
    parser.add_argument('--debug', action='store_true', help='Mode debug')
    
    args = parser.parse_args()
    
    if args.debug:
        logging.getLogger().setLevel(logging.DEBUG)
    
    # Créer le serveur
    server = CollectorServer(
        host=args.host,
        port=args.port,
        max_connections=args.max_connections,
        timeout=args.timeout
    )
    
    # Configurer le signal handler
    signal_handler.server = server
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    # Démarrer le serveur
    try:
        server.start()
    except KeyboardInterrupt:
        logger.info("Interruption par l'utilisateur")
    finally:
        server.stop()


if __name__ == "__main__":
    main()
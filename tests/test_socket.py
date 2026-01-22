#!/usr/bin/env python3
"""
Script de test pour le serveur socket concurrent
Simule plusieurs agents se connectant simultanément
"""

import socket
import json
import time
import threading
import random
import argparse
from datetime import datetime
import logging

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class MockAgent:
    """Mock d'un agent pour les tests"""
    
    def __init__(self, agent_id: int, server_host: str, server_port: int):
        """
        Initialiser le mock agent
        
        Args:
            agent_id: ID de l'agent
            server_host: Hôte du serveur
            server_port: Port du serveur
        """
        self.agent_id = agent_id
        self.server_host = server_host
        self.server_port = server_port
        self.socket = None
        self.connected = False
        self.messages_sent = 0
    
    def connect(self) -> bool:
        """Se connecter au serveur"""
        try:
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.socket.connect((self.server_host, self.server_port))
            self.connected = True
            logger.info(f"Agent {self.agent_id} connecté")
            return True
        except Exception as e:
            logger.error(f"Agent {self.agent_id} erreur de connexion: {e}")
            return False
    
    def disconnect(self):
        """Se déconnecter du serveur"""
        if self.socket:
            try:
                self.socket.close()
                logger.info(f"Agent {self.agent_id} déconnecté ({self.messages_sent} messages envoyés)")
            except:
                pass
            finally:
                self.connected = False
    
    def send_message(self, message: dict) -> bool:
        """
        Envoyer un message au serveur
        
        Args:
            message: Message à envoyer
            
        Returns:
            True si l'envoi réussit
        """
        if not self.connected or not self.socket:
            return False
        
        try:
            # Ajouter l'agent_id
            message['agent_id'] = self.agent_id
            
            # Convertir en JSON et ajouter le délimiteur
            message_str = json.dumps(message) + "\n"
            self.socket.sendall(message_str.encode('utf-8'))
            self.messages_sent += 1
            return True
        except Exception as e:
            logger.error(f"Agent {self.agent_id} erreur d'envoi: {e}")
            self.connected = False
            return False
    
    def send_traffic_data(self):
        """Envoyer des données de trafic simulées"""
        traffic = {
            "message_type": "traffic",
            "timestamp": datetime.utcnow().isoformat(),
            "source_ip": f"192.168.{random.randint(1, 255)}.{random.randint(1, 255)}",
            "dest_ip": f"10.0.{random.randint(1, 255)}.{random.randint(1, 255)}",
            "source_port": random.randint(1024, 65535),
            "dest_port": random.choice([80, 443, 22, 3306, 5432]),
            "protocol": random.choice(["TCP", "UDP", "ICMP"]),
            "packet_size": random.randint(64, 1500),
            "flags": random.choice(["S", "SA", "A", "F", "R", None])
        }
        return self.send_message(traffic)
    
    def send_statistics(self):
        """Envoyer des statistiques simulées"""
        stats = {
            "message_type": "statistics",
            "timestamp": datetime.utcnow().isoformat(),
            "total_packets": random.randint(1000, 10000),
            "tcp_packets": random.randint(500, 5000),
            "udp_packets": random.randint(200, 2000),
            "icmp_packets": random.randint(50, 500),
            "total_bytes": random.randint(1000000, 10000000)
        }
        return self.send_message(stats)
    
    def send_alert(self):
        """Envoyer une alerte simulée"""
        alert_types = ["port_scan", "syn_flood", "abnormal_traffic"]
        severities = ["low", "medium", "high", "critical"]
        
        alert = {
            "message_type": "alert",
            "alert_type": random.choice(alert_types),
            "severity": random.choice(severities),
            "description": f"Test alert from agent {self.agent_id}",
            "source_ip": f"192.168.{random.randint(1, 255)}.{random.randint(1, 255)}"
        }
        return self.send_message(alert)
    
    def send_heartbeat(self):
        """Envoyer un heartbeat"""
        heartbeat = {
            "message_type": "heartbeat",
            "timestamp": datetime.utcnow().isoformat()
        }
        return self.send_message(heartbeat)
    
    def run_simulation(self, duration: int = 30, message_rate: float = 1.0):
        """
        Simuler l'activité d'un agent
        
        Args:
            duration: Durée de la simulation (secondes)
            message_rate: Messages par seconde
        """
        if not self.connect():
            return
        
        start_time = time.time()
        message_delay = 1.0 / message_rate
        
        try:
            while time.time() - start_time < duration and self.connected:
                # Alterner entre différents types de messages
                action = random.choices(
                    ['traffic', 'heartbeat', 'statistics', 'alert'],
                    weights=[70, 20, 5, 5]
                )[0]
                
                if action == 'traffic':
                    self.send_traffic_data()
                elif action == 'heartbeat':
                    self.send_heartbeat()
                elif action == 'statistics':
                    self.send_statistics()
                elif action == 'alert':
                    self.send_alert()
                
                time.sleep(message_delay + random.uniform(-0.1, 0.1))
        
        except KeyboardInterrupt:
            logger.info(f"Agent {self.agent_id} interrompu")
        finally:
            self.disconnect()


def test_single_connection(host: str, port: int):
    """Tester une connexion unique"""
    logger.info("=== Test connexion unique ===")
    
    agent = MockAgent(1, host, port)
    
    if not agent.connect():
        logger.error("❌ Échec de la connexion")
        return
    
    logger.info("✅ Connexion établie")
    
    # Envoyer quelques messages
    logger.info("Envoi de messages test...")
    agent.send_traffic_data()
    time.sleep(0.5)
    agent.send_statistics()
    time.sleep(0.5)
    agent.send_alert()
    time.sleep(0.5)
    agent.send_heartbeat()
    
    logger.info(f"✅ {agent.messages_sent} messages envoyés avec succès")
    
    agent.disconnect()
    logger.info("✅ Test terminé")


def test_multiple_connections(host: str, port: int, num_agents: int = 5, duration: int = 30):
    """
    Tester plusieurs connexions simultanées
    
    Args:
        host: Hôte du serveur
        port: Port du serveur
        num_agents: Nombre d'agents à simuler
        duration: Durée du test (secondes)
    """
    logger.info(f"=== Test connexions multiples ({num_agents} agents) ===")
    
    # Créer les agents
    agents = [MockAgent(i + 1, host, port) for i in range(num_agents)]
    
    # Créer un thread par agent
    threads = []
    for agent in agents:
        thread = threading.Thread(
            target=agent.run_simulation,
            args=(duration, random.uniform(0.5, 2.0)),  # Message rate variable
            daemon=True
        )
        threads.append(thread)
    
    # Démarrer tous les threads
    logger.info(f"Démarrage de {num_agents} agents...")
    start_time = time.time()
    
    for thread in threads:
        thread.start()
        time.sleep(0.1)  # Petit délai entre chaque démarrage
    
    # Attendre la fin
    for thread in threads:
        thread.join()
    
    elapsed = time.time() - start_time
    
    # Statistiques
    total_messages = sum(agent.messages_sent for agent in agents)
    logger.info("=" * 60)
    logger.info(f"✅ Test terminé en {elapsed:.2f} secondes")
    logger.info(f"   Agents: {num_agents}")
    logger.info(f"   Messages totaux: {total_messages}")
    logger.info(f"   Messages/seconde: {total_messages / elapsed:.2f}")
    logger.info("=" * 60)


def test_connection_stress(host: str, port: int, num_connections: int = 20):
    """
    Test de stress: ouvrir et fermer rapidement de nombreuses connexions
    
    Args:
        host: Hôte du serveur
        port: Port du serveur
        num_connections: Nombre de connexions à tester
    """
    logger.info(f"=== Test de stress ({num_connections} connexions) ===")
    
    successful = 0
    failed = 0
    
    for i in range(num_connections):
        agent = MockAgent(i + 1, host, port)
        
        if agent.connect():
            # Envoyer quelques messages
            for _ in range(random.randint(1, 5)):
                agent.send_traffic_data()
                time.sleep(0.01)
            
            agent.disconnect()
            successful += 1
        else:
            failed += 1
        
        if (i + 1) % 10 == 0:
            logger.info(f"   Progression: {i + 1}/{num_connections}")
    
    logger.info("=" * 60)
    logger.info(f"✅ Test de stress terminé")
    logger.info(f"   Connexions réussies: {successful}")
    logger.info(f"   Connexions échouées: {failed}")
    logger.info(f"   Taux de succès: {successful / num_connections * 100:.1f}%")
    logger.info("=" * 60)


def main():
    """Fonction principale"""
    parser = argparse.ArgumentParser(description="Test du serveur socket NetGuard Pro")
    
    parser.add_argument('--host', default='localhost', help='Hôte du serveur')
    parser.add_argument('--port', type=int, default=9000, help='Port du serveur')
    
    parser.add_argument(
        '--test',
        choices=['single', 'multiple', 'stress', 'all'],
        default='all',
        help='Type de test à exécuter'
    )
    
    parser.add_argument('--agents', type=int, default=5, help='Nombre d\'agents (test multiple)')
    parser.add_argument('--duration', type=int, default=30, help='Durée du test (secondes)')
    parser.add_argument('--connections', type=int, default=20, help='Nombre de connexions (test stress)')
    
    args = parser.parse_args()
    
    logger.info("=" * 60)
    logger.info("TEST DU SERVEUR SOCKET NETGUARD PRO")
    logger.info("=" * 60)
    logger.info(f"Serveur: {args.host}:{args.port}")
    logger.info("=" * 60)
    
    try:
        if args.test == 'single' or args.test == 'all':
            test_single_connection(args.host, args.port)
            if args.test == 'all':
                time.sleep(2)
        
        if args.test == 'multiple' or args.test == 'all':
            test_multiple_connections(args.host, args.port, args.agents, args.duration)
            if args.test == 'all':
                time.sleep(2)
        
        if args.test == 'stress' or args.test == 'all':
            test_connection_stress(args.host, args.port, args.connections)
    
    except KeyboardInterrupt:
        logger.info("\nTest interrompu par l'utilisateur")
    except Exception as e:
        logger.error(f"Erreur lors du test: {e}", exc_info=True)


if __name__ == "__main__":
    main()
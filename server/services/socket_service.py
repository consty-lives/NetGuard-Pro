"""
Service d'intégration entre le serveur socket et FastAPI
Gère l'enregistrement des données en base de données
"""

import threading
import logging
from typing import Dict, Optional
from datetime import datetime
from queue import Queue

from sqlalchemy.orm import Session
from server.database import SessionLocal
from server import models

logger = logging.getLogger(__name__)


class SocketDatabaseService:
    """Service pour sauvegarder les données socket dans la base de données"""
    
    def __init__(self, batch_size: int = 100, flush_interval: int = 5):
        """
        Initialiser le service
        
        Args:
            batch_size: Nombre d'éléments avant un flush en base
            flush_interval: Intervalle de flush en secondes
        """
        self.batch_size = batch_size
        self.flush_interval = flush_interval
        
        # Files d'attente pour chaque type de données
        self.traffic_queue = Queue()
        self.statistics_queue = Queue()
        self.alert_queue = Queue()
        
        # Thread de traitement
        self.running = False
        self.worker_thread = None
    
    def start(self):
        """Démarrer le service"""
        self.running = True
        self.worker_thread = threading.Thread(target=self._worker, daemon=True)
        self.worker_thread.start()
        logger.info("Service de base de données socket démarré")
    
    def stop(self):
        """Arrêter le service"""
        self.running = False
        if self.worker_thread:
            self.worker_thread.join(timeout=10)
        logger.info("Service de base de données socket arrêté")
    
    def _worker(self):
        """Worker thread pour traiter les files d'attente"""
        import time
        
        traffic_batch = []
        last_flush = time.time()
        
        while self.running:
            try:
                current_time = time.time()
                
                # Traiter les données de trafic
                while not self.traffic_queue.empty() and len(traffic_batch) < self.batch_size:
                    traffic_batch.append(self.traffic_queue.get_nowait())
                
                # Flush si nécessaire
                should_flush = (
                    len(traffic_batch) >= self.batch_size or
                    (traffic_batch and current_time - last_flush >= self.flush_interval)
                )
                
                if should_flush:
                    self._flush_traffic_batch(traffic_batch)
                    traffic_batch = []
                    last_flush = current_time
                
                # Traiter les statistiques (immédiatement)
                while not self.statistics_queue.empty():
                    stats_data = self.statistics_queue.get_nowait()
                    self._save_statistics(stats_data)
                
                # Traiter les alertes (immédiatement et avec priorité)
                while not self.alert_queue.empty():
                    alert_data = self.alert_queue.get_nowait()
                    self._save_alert(alert_data)
                
                time.sleep(0.1)  # Petite pause pour ne pas surcharger
                
            except Exception as e:
                logger.error(f"Erreur dans le worker: {e}")
    
    def _flush_traffic_batch(self, batch: list):
        """
        Enregistrer un batch de données de trafic
        
        Args:
            batch: Liste de données de trafic
        """
        if not batch:
            return
        
        db = SessionLocal()
        try:
            for data in batch:
                traffic = models.TrafficData(
                    agent_id=data.get('agent_id'),
                    timestamp=datetime.fromisoformat(data.get('timestamp')),
                    source_ip=data.get('source_ip'),
                    dest_ip=data.get('dest_ip'),
                    source_port=data.get('source_port'),
                    dest_port=data.get('dest_port'),
                    protocol=data.get('protocol'),
                    packet_size=data.get('packet_size'),
                    flags=data.get('flags')
                )
                db.add(traffic)
            
            db.commit()
            logger.debug(f"Batch de {len(batch)} données de trafic enregistré")
            
        except Exception as e:
            db.rollback()
            logger.error(f"Erreur lors de l'enregistrement du batch de trafic: {e}")
        finally:
            db.close()
    
    def _save_statistics(self, stats_data: Dict):
        """
        Enregistrer des statistiques
        
        Args:
            stats_data: Données statistiques
        """
        db = SessionLocal()
        try:
            stats = models.Statistics(
                agent_id=stats_data.get('agent_id'),
                timestamp=datetime.fromisoformat(stats_data.get('timestamp')),
                total_packets=stats_data.get('total_packets', 0),
                tcp_packets=stats_data.get('tcp_packets', 0),
                udp_packets=stats_data.get('udp_packets', 0),
                icmp_packets=stats_data.get('icmp_packets', 0),
                total_bytes=stats_data.get('total_bytes', 0.0)
            )
            db.add(stats)
            db.commit()
            logger.debug(f"Statistiques Agent {stats_data.get('agent_id')} enregistrées")
            
        except Exception as e:
            db.rollback()
            logger.error(f"Erreur lors de l'enregistrement des statistiques: {e}")
        finally:
            db.close()
    
    def _save_alert(self, alert_data: Dict):
        """
        Enregistrer une alerte
        
        Args:
            alert_data: Données de l'alerte
        """
        db = SessionLocal()
        try:
            alert = models.Alert(
                agent_id=alert_data.get('agent_id'),
                alert_type=alert_data.get('alert_type'),
                severity=alert_data.get('severity'),
                description=alert_data.get('description'),
                source_ip=alert_data.get('source_ip'),
                timestamp=datetime.utcnow()
            )
            db.add(alert)
            db.commit()
            logger.info(f"⚠️  Alerte enregistrée: {alert_data.get('alert_type')} - {alert_data.get('severity')}")
            
            # Déclencher la notification SMTP pour les alertes critiques et hautes
            if alert_data.get('severity') in ['critical', 'high']:
                from services.notifier import get_notifier_instance
                notifier = get_notifier_instance()
                if notifier:
                    try:
                        notifier.send_alert_email(alert_data)
                        logger.info(f"📧 Notification email envoyée pour l'alerte {alert.id}")
                    except Exception as e:
                        logger.error(f"Erreur lors de l'envoi de la notification: {e}")
            
        except Exception as e:
            db.rollback()
            logger.error(f"Erreur lors de l'enregistrement de l'alerte: {e}")
        finally:
            db.close()
    
    # --- Méthodes publiques pour ajouter des données ---
    
    def queue_traffic_data(self, data: Dict):
        """Ajouter des données de trafic à la file d'attente"""
        self.traffic_queue.put(data)
    
    def queue_statistics(self, data: Dict):
        """Ajouter des statistiques à la file d'attente"""
        self.statistics_queue.put(data)
    
    def queue_alert(self, data: Dict):
        """Ajouter une alerte à la file d'attente"""
        self.alert_queue.put(data)


class EnhancedCollectorServer:
    """
    Version améliorée du serveur de collecte avec intégration DB
    Hérite du CollectorServer et ajoute la persistence
    """
    
    def __init__(self, *args, **kwargs):
        """Initialiser le serveur avec service DB"""
        from services.collector import CollectorServer
        
        # Initialiser le serveur de base
        self.base_server = CollectorServer(*args, **kwargs)
        
        # Initialiser le service de base de données
        self.db_service = SocketDatabaseService()
        
        # Remplacer les handlers pour ajouter la persistence
        self.base_server.message_handlers = {
            "traffic": self._handle_traffic_with_db,
            "statistics": self._handle_statistics_with_db,
            "alert": self._handle_alert_with_db,
            "heartbeat": self.base_server._handle_heartbeat
        }
    
    def start(self):
        """Démarrer le serveur et le service DB"""
        self.db_service.start()
        self.base_server.start()
    
    def stop(self):
        """Arrêter le serveur et le service DB"""
        self.base_server.stop()
        self.db_service.stop()
    
    def _handle_traffic_with_db(self, conn, message: Dict):
        """Handler de trafic avec persistence"""
        # Appeler le handler original
        self.base_server._handle_traffic_data(conn, message)
        
        # Ajouter à la file DB
        self.db_service.queue_traffic_data(message)
    
    def _handle_statistics_with_db(self, conn, message: Dict):
        """Handler de statistiques avec persistence"""
        # Appeler le handler original
        self.base_server._handle_statistics(conn, message)
        
        # Ajouter à la file DB
        self.db_service.queue_statistics(message)
    
    def _handle_alert_with_db(self, conn, message: Dict):
        """Handler d'alerte avec persistence"""
        # Appeler le handler original
        self.base_server._handle_alert(conn, message)
        
        # Ajouter à la file DB
        self.db_service.queue_alert(message)
    
    # Exposer les méthodes du serveur de base
    def get_active_connections(self):
        return self.base_server.get_active_connections()
    
    def get_statistics(self):
        return self.base_server.get_statistics()
    
    def broadcast_message(self, message: Dict):
        return self.base_server.broadcast_message(message)


# Instance globale du serveur (singleton)
_collector_instance: Optional[EnhancedCollectorServer] = None


def get_collector_instance() -> EnhancedCollectorServer:
    """
    Obtenir l'instance du serveur de collecte (singleton)
    
    Returns:
        Instance du serveur
    """
    global _collector_instance
    if _collector_instance is None:
        _collector_instance = EnhancedCollectorServer()
    return _collector_instance


def start_collector_server(host: str = '0.0.0.0', port: int = 9000):
    """
    Démarrer le serveur de collecte en arrière-plan
    
    Args:
        host: Adresse d'écoute
        port: Port d'écoute
    """
    global _collector_instance
    
    if _collector_instance is None:
        _collector_instance = EnhancedCollectorServer(host=host, port=port)
        
        # Démarrer dans un thread séparé
        collector_thread = threading.Thread(
            target=_collector_instance.start,
            daemon=True
        )
        collector_thread.start()
        
        logger.info(f"Serveur de collecte démarré en arrière-plan sur {host}:{port}")
    else:
        logger.warning("Le serveur de collecte est déjà en cours d'exécution")
"""
Détecteur de scan de ports
Détecte les tentatives de scan de ports en surveillant 
les connexions vers de nombreux ports différents
"""

import time
from collections import defaultdict
from typing import Dict, Optional, Set
import logging

logger = logging.getLogger(__name__)


class PortScanDetector:
    """Détecte les scans de ports"""
    
    def __init__(self, threshold: int = 10, time_window: int = 60):
        """
        Initialiser le détecteur
        
        Args:
            threshold: Nombre de ports différents à scanner pour déclencher une alerte
            time_window: Fenêtre de temps en secondes pour l'analyse
        """
        self.threshold = threshold
        self.time_window = time_window
        
        # Structure: {source_ip: {dest_ip: {ports_set, timestamps_list}}}
        self.scan_tracking = defaultdict(lambda: defaultdict(lambda: {
            'ports': set(),
            'timestamps': []
        }))
        
        # Pour éviter les alertes répétées
        self.alerted_ips = {}  # {(source_ip, dest_ip): last_alert_time}
        self.alert_cooldown = 300  # 5 minutes entre les alertes pour la même paire
    
    def analyze(self, source_ip: str, dest_ip: str, dest_port: int) -> Optional[Dict]:
        """
        Analyser une connexion pour détecter un scan de ports
        
        Args:
            source_ip: IP source
            dest_ip: IP de destination
            dest_port: Port de destination
            
        Returns:
            Dictionnaire d'alerte si un scan est détecté, None sinon
        """
        current_time = time.time()
        
        # Ajouter cette connexion au tracking
        scan_info = self.scan_tracking[source_ip][dest_ip]
        scan_info['ports'].add(dest_port)
        scan_info['timestamps'].append(current_time)
        
        # Nettoyer les anciennes entrées (hors de la fenêtre temporelle)
        scan_info['timestamps'] = [
            ts for ts in scan_info['timestamps']
            if current_time - ts <= self.time_window
        ]
        
        # Vérifier si le seuil est dépassé
        unique_ports = len(scan_info['ports'])
        recent_connections = len(scan_info['timestamps'])
        
        if unique_ports >= self.threshold:
            # Vérifier si on a déjà alerté récemment pour cette paire
            alert_key = (source_ip, dest_ip)
            last_alert_time = self.alerted_ips.get(alert_key, 0)
            
            if current_time - last_alert_time > self.alert_cooldown:
                # Générer l'alerte
                self.alerted_ips[alert_key] = current_time
                
                # Nettoyer les ports pour cette paire (réinitialiser le compteur)
                scan_info['ports'].clear()
                
                logger.warning(
                    f"Port scan détecté: {source_ip} -> {dest_ip} "
                    f"({unique_ports} ports en {self.time_window}s)"
                )
                
                return {
                    "alert_type": "port_scan",
                    "severity": "high",
                    "source_ip": source_ip,
                    "description": (
                        f"Scan de ports détecté: {source_ip} a tenté de se connecter "
                        f"à {unique_ports} ports différents sur {dest_ip} "
                        f"en {self.time_window} secondes. "
                        f"Nombre total de tentatives: {recent_connections}"
                    ),
                    "details": {
                        "target_ip": dest_ip,
                        "unique_ports": unique_ports,
                        "total_attempts": recent_connections,
                        "time_window": self.time_window
                    }
                }
        
        return None
    
    def cleanup_old_entries(self):
        """
        Nettoyer les anciennes entrées pour éviter la surcharge mémoire
        À appeler périodiquement
        """
        current_time = time.time()
        
        # Nettoyer les entrées de tracking
        sources_to_remove = []
        for source_ip, targets in self.scan_tracking.items():
            targets_to_remove = []
            for dest_ip, scan_info in targets.items():
                # Supprimer si aucune activité récente
                if not scan_info['timestamps'] or \
                   current_time - max(scan_info['timestamps']) > self.time_window * 2:
                    targets_to_remove.append(dest_ip)
            
            for dest_ip in targets_to_remove:
                del targets[dest_ip]
            
            if not targets:
                sources_to_remove.append(source_ip)
        
        for source_ip in sources_to_remove:
            del self.scan_tracking[source_ip]
        
        # Nettoyer les alertes anciennes
        alerts_to_remove = [
            key for key, timestamp in self.alerted_ips.items()
            if current_time - timestamp > self.alert_cooldown * 2
        ]
        for key in alerts_to_remove:
            del self.alerted_ips[key]
    
    def get_statistics(self) -> Dict:
        """
        Obtenir des statistiques sur l'activité de scan détectée
        
        Returns:
            Dictionnaire avec les statistiques
        """
        total_sources = len(self.scan_tracking)
        total_pairs = sum(len(targets) for targets in self.scan_tracking.values())
        total_alerts = len(self.alerted_ips)
        
        return {
            "monitored_sources": total_sources,
            "monitored_pairs": total_pairs,
            "total_alerts_issued": total_alerts
        }
"""
Détecteur d'attaque SYN Flood
Détecte les tentatives d'inondation SYN en surveillant 
le nombre de paquets SYN sans ACK correspondant
"""

import time
from collections import defaultdict
from typing import Dict, Optional, List
import logging

logger = logging.getLogger(__name__)


class SynFloodDetector:
    """Détecte les attaques SYN Flood"""
    
    def __init__(self, threshold: int = 100, time_window: int = 10):
        """
        Initialiser le détecteur
        
        Args:
            threshold: Nombre de paquets SYN pour déclencher une alerte
            time_window: Fenêtre de temps en secondes pour l'analyse
        """
        self.threshold = threshold
        self.time_window = time_window
        
        # Structure: {(source_ip, dest_ip, dest_port): [timestamps]}
        self.syn_tracking = defaultdict(list)
        
        # Pour éviter les alertes répétées
        self.alerted_targets = {}  # {(dest_ip, dest_port): last_alert_time}
        self.alert_cooldown = 60  # 1 minute entre les alertes pour la même cible
        
        # Statistiques globales
        self.total_syn_packets = 0
        self.total_alerts = 0
    
    def analyze(self, source_ip: str, dest_ip: str, dest_port: int) -> Optional[Dict]:
        """
        Analyser un paquet SYN pour détecter une attaque SYN Flood
        
        Args:
            source_ip: IP source
            dest_ip: IP de destination
            dest_port: Port de destination
            
        Returns:
            Dictionnaire d'alerte si une attaque est détectée, None sinon
        """
        current_time = time.time()
        self.total_syn_packets += 1
        
        # Clé pour suivre cette connexion spécifique
        connection_key = (source_ip, dest_ip, dest_port)
        
        # Ajouter ce timestamp
        self.syn_tracking[connection_key].append(current_time)
        
        # Nettoyer les anciens timestamps (hors de la fenêtre temporelle)
        self.syn_tracking[connection_key] = [
            ts for ts in self.syn_tracking[connection_key]
            if current_time - ts <= self.time_window
        ]
        
        # Compter le nombre total de paquets SYN vers cette cible
        target_key = (dest_ip, dest_port)
        total_syn_to_target = sum(
            len(timestamps) for key, timestamps in self.syn_tracking.items()
            if (key[1], key[2]) == target_key
        )
        
        # Vérifier si le seuil est dépassé
        if total_syn_to_target >= self.threshold:
            # Vérifier si on a déjà alerté récemment pour cette cible
            last_alert_time = self.alerted_targets.get(target_key, 0)
            
            if current_time - last_alert_time > self.alert_cooldown:
                # Générer l'alerte
                self.alerted_targets[target_key] = current_time
                self.total_alerts += 1
                
                # Compter les sources uniques
                unique_sources = set(
                    key[0] for key in self.syn_tracking.keys()
                    if (key[1], key[2]) == target_key
                )
                
                # Déterminer la sévérité
                severity = self._calculate_severity(total_syn_to_target, len(unique_sources))
                
                logger.warning(
                    f"SYN Flood détecté: {dest_ip}:{dest_port} "
                    f"({total_syn_to_target} paquets SYN en {self.time_window}s "
                    f"de {len(unique_sources)} sources)"
                )
                
                return {
                    "alert_type": "syn_flood",
                    "severity": severity,
                    "source_ip": source_ip,  # IP qui a déclenché l'alerte
                    "description": (
                        f"Attaque SYN Flood détectée sur {dest_ip}:{dest_port}. "
                        f"{total_syn_to_target} paquets SYN reçus en {self.time_window} secondes "
                        f"depuis {len(unique_sources)} source(s) différente(s). "
                        f"Seuil d'alerte: {self.threshold} paquets."
                    ),
                    "details": {
                        "target_ip": dest_ip,
                        "target_port": dest_port,
                        "syn_count": total_syn_to_target,
                        "unique_sources": len(unique_sources),
                        "time_window": self.time_window,
                        "threshold": self.threshold
                    }
                }
        
        return None
    
    def _calculate_severity(self, syn_count: int, unique_sources: int) -> str:
        """
        Calculer la sévérité de l'attaque
        
        Args:
            syn_count: Nombre de paquets SYN
            unique_sources: Nombre de sources uniques
            
        Returns:
            Niveau de sévérité: low, medium, high, critical
        """
        # Facteur de multiplication basé sur le seuil
        factor = syn_count / self.threshold
        
        # Une attaque distribuée (DDoS) est plus sévère
        is_distributed = unique_sources > 10
        
        if factor >= 5 or (factor >= 3 and is_distributed):
            return "critical"
        elif factor >= 3 or (factor >= 2 and is_distributed):
            return "high"
        elif factor >= 2:
            return "medium"
        else:
            return "low"
    
    def cleanup_old_entries(self):
        """
        Nettoyer les anciennes entrées pour éviter la surcharge mémoire
        À appeler périodiquement
        """
        current_time = time.time()
        
        # Nettoyer les entrées de tracking
        keys_to_remove = []
        for key, timestamps in self.syn_tracking.items():
            # Filtrer les timestamps récents
            recent_timestamps = [
                ts for ts in timestamps
                if current_time - ts <= self.time_window * 2
            ]
            
            if recent_timestamps:
                self.syn_tracking[key] = recent_timestamps
            else:
                keys_to_remove.append(key)
        
        for key in keys_to_remove:
            del self.syn_tracking[key]
        
        # Nettoyer les alertes anciennes
        targets_to_remove = [
            key for key, timestamp in self.alerted_targets.items()
            if current_time - timestamp > self.alert_cooldown * 2
        ]
        for key in targets_to_remove:
            del self.alerted_targets[key]
    
    def get_statistics(self) -> Dict:
        """
        Obtenir des statistiques sur l'activité détectée
        
        Returns:
            Dictionnaire avec les statistiques
        """
        current_time = time.time()
        
        # Compter les connexions actives
        active_connections = sum(
            1 for timestamps in self.syn_tracking.values()
            if timestamps and current_time - max(timestamps) <= self.time_window
        )
        
        return {
            "total_syn_packets": self.total_syn_packets,
            "total_alerts": self.total_alerts,
            "active_connections": active_connections,
            "monitored_targets": len(set(
                (key[1], key[2]) for key in self.syn_tracking.keys()
            ))
        }
    
    def get_top_targets(self, limit: int = 5) -> List[Dict]:
        """
        Obtenir les cibles les plus attaquées
        
        Args:
            limit: Nombre de cibles à retourner
            
        Returns:
            Liste des cibles avec leur nombre de paquets SYN
        """
        current_time = time.time()
        
        # Compter les paquets SYN par cible
        target_counts = defaultdict(int)
        for key, timestamps in self.syn_tracking.items():
            recent_timestamps = [
                ts for ts in timestamps
                if current_time - ts <= self.time_window
            ]
            if recent_timestamps:
                target_key = (key[1], key[2])  # (dest_ip, dest_port)
                target_counts[target_key] += len(recent_timestamps)
        
        # Trier et limiter
        sorted_targets = sorted(
            target_counts.items(),
            key=lambda x: x[1],
            reverse=True
        )[:limit]
        
        return [
            {
                "ip": target[0],
                "port": target[1],
                "syn_count": count
            }
            for (target, count) in sorted_targets
        ]
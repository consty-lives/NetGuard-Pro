#!/usr/bin/env python3
"""
Simulateur de trafic réseau pour tester NetGuard Pro
Génère différents types d'attaques et de trafic normal

⚠️ À UTILISER UNIQUEMENT DANS UN ENVIRONNEMENT DE TEST
"""

import argparse
import time
import random
from scapy.all import IP, TCP, UDP, ICMP, send, sr1
import logging

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class TrafficSimulator:
    """Simulateur de trafic réseau"""
    
    def __init__(self, target_ip: str, source_ip: str = None):
        """
        Initialiser le simulateur
        
        Args:
            target_ip: IP cible pour les tests
            source_ip: IP source (None = automatique)
        """
        self.target_ip = target_ip
        self.source_ip = source_ip
    
    def simulate_port_scan(self, num_ports: int = 20, delay: float = 0.1):
        """
        Simuler un scan de ports
        
        Args:
            num_ports: Nombre de ports à scanner
            delay: Délai entre chaque paquet (secondes)
        """
        logger.info(f"🔍 Démarrage du scan de {num_ports} ports sur {self.target_ip}")
        
        # Ports communs à scanner
        common_ports = [21, 22, 23, 25, 53, 80, 110, 143, 443, 445, 
                       3306, 3389, 5432, 5900, 8080, 8443, 9000]
        
        # Sélectionner des ports aléatoires si nécessaire
        if num_ports > len(common_ports):
            ports = common_ports + random.sample(range(1024, 65535), 
                                                 num_ports - len(common_ports))
        else:
            ports = random.sample(common_ports, num_ports)
        
        for port in ports:
            try:
                # Créer un paquet SYN
                packet = IP(dst=self.target_ip)
                if self.source_ip:
                    packet.src = self.source_ip
                
                packet = packet / TCP(dport=port, flags='S')
                
                # Envoyer le paquet
                send(packet, verbose=0)
                logger.info(f"  → Port {port}: SYN envoyé")
                
                time.sleep(delay)
            except Exception as e:
                logger.error(f"Erreur lors du scan du port {port}: {e}")
        
        logger.info(f"✅ Scan de ports terminé ({num_ports} ports)")
    
    def simulate_syn_flood(self, port: int = 80, num_packets: int = 200, 
                          duration: int = 10, randomize_source: bool = True):
        """
        Simuler une attaque SYN Flood
        
        Args:
            port: Port cible
            num_packets: Nombre de paquets à envoyer
            duration: Durée de l'attaque (secondes)
            randomize_source: Utiliser des IPs sources aléatoires (spoofing)
        """
        logger.info(f"💥 Démarrage SYN Flood sur {self.target_ip}:{port}")
        logger.info(f"   {num_packets} paquets sur {duration} secondes")
        
        delay = duration / num_packets
        
        for i in range(num_packets):
            try:
                # Créer le paquet
                packet = IP(dst=self.target_ip)
                
                # Source IP aléatoire si demandé (IP spoofing)
                if randomize_source:
                    packet.src = f"192.168.{random.randint(1, 255)}.{random.randint(1, 255)}"
                elif self.source_ip:
                    packet.src = self.source_ip
                
                # Créer un paquet SYN avec un port source aléatoire
                packet = packet / TCP(
                    sport=random.randint(1024, 65535),
                    dport=port,
                    flags='S',
                    seq=random.randint(0, 2**32 - 1)
                )
                
                # Envoyer le paquet
                send(packet, verbose=0)
                
                if (i + 1) % 50 == 0:
                    logger.info(f"  → {i + 1}/{num_packets} paquets SYN envoyés")
                
                time.sleep(delay)
            except Exception as e:
                logger.error(f"Erreur lors de l'envoi du paquet {i}: {e}")
        
        logger.info(f"✅ SYN Flood terminé ({num_packets} paquets)")
    
    def simulate_icmp_flood(self, num_packets: int = 100, duration: int = 10):
        """
        Simuler une attaque ICMP Flood (Ping Flood)
        
        Args:
            num_packets: Nombre de paquets ICMP
            duration: Durée de l'attaque (secondes)
        """
        logger.info(f"💥 Démarrage ICMP Flood sur {self.target_ip}")
        logger.info(f"   {num_packets} paquets sur {duration} secondes")
        
        delay = duration / num_packets
        
        for i in range(num_packets):
            try:
                # Créer un paquet ICMP Echo Request
                packet = IP(dst=self.target_ip)
                if self.source_ip:
                    packet.src = self.source_ip
                
                packet = packet / ICMP(type=8, code=0)  # Echo Request
                
                # Envoyer le paquet
                send(packet, verbose=0)
                
                if (i + 1) % 20 == 0:
                    logger.info(f"  → {i + 1}/{num_packets} paquets ICMP envoyés")
                
                time.sleep(delay)
            except Exception as e:
                logger.error(f"Erreur lors de l'envoi du paquet {i}: {e}")
        
        logger.info(f"✅ ICMP Flood terminé ({num_packets} paquets)")
    
    def simulate_udp_flood(self, port: int = 53, num_packets: int = 150, 
                          duration: int = 10):
        """
        Simuler une attaque UDP Flood
        
        Args:
            port: Port cible
            num_packets: Nombre de paquets UDP
            duration: Durée de l'attaque (secondes)
        """
        logger.info(f"💥 Démarrage UDP Flood sur {self.target_ip}:{port}")
        logger.info(f"   {num_packets} paquets sur {duration} secondes")
        
        delay = duration / num_packets
        
        for i in range(num_packets):
            try:
                # Créer un paquet UDP avec des données aléatoires
                packet = IP(dst=self.target_ip)
                if self.source_ip:
                    packet.src = self.source_ip
                
                packet = packet / UDP(
                    sport=random.randint(1024, 65535),
                    dport=port
                ) / ("X" * random.randint(100, 1000))
                
                # Envoyer le paquet
                send(packet, verbose=0)
                
                if (i + 1) % 30 == 0:
                    logger.info(f"  → {i + 1}/{num_packets} paquets UDP envoyés")
                
                time.sleep(delay)
            except Exception as e:
                logger.error(f"Erreur lors de l'envoi du paquet {i}: {e}")
        
        logger.info(f"✅ UDP Flood terminé ({num_packets} paquets)")
    
    def simulate_normal_traffic(self, duration: int = 30):
        """
        Simuler du trafic normal (non malveillant)
        
        Args:
            duration: Durée de la simulation (secondes)
        """
        logger.info(f"✨ Simulation de trafic normal pendant {duration} secondes")
        
        start_time = time.time()
        packet_count = 0
        
        while time.time() - start_time < duration:
            try:
                # Alterner entre différents types de paquets normaux
                packet_type = random.choice(['http', 'https', 'dns', 'ping'])
                
                if packet_type == 'http':
                    packet = IP(dst=self.target_ip) / TCP(dport=80, flags='S')
                elif packet_type == 'https':
                    packet = IP(dst=self.target_ip) / TCP(dport=443, flags='S')
                elif packet_type == 'dns':
                    packet = IP(dst=self.target_ip) / UDP(dport=53)
                else:  # ping
                    packet = IP(dst=self.target_ip) / ICMP()
                
                if self.source_ip:
                    packet[IP].src = self.source_ip
                
                send(packet, verbose=0)
                packet_count += 1
                
                # Délai aléatoire entre les paquets (trafic normal)
                time.sleep(random.uniform(0.5, 2.0))
            except Exception as e:
                logger.error(f"Erreur lors de l'envoi du trafic normal: {e}")
        
        logger.info(f"✅ Trafic normal terminé ({packet_count} paquets)")


def main():
    """Fonction principale"""
    parser = argparse.ArgumentParser(
        description="Simulateur de trafic réseau pour NetGuard Pro",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    
    parser.add_argument(
        '--target',
        required=True,
        help='Adresse IP cible (ex: 192.168.1.100)'
    )
    
    parser.add_argument(
        '--source',
        help='Adresse IP source (optionnel)'
    )
    
    parser.add_argument(
        '--attack',
        choices=['port-scan', 'syn-flood', 'icmp-flood', 'udp-flood', 'normal', 'all'],
        default='all',
        help='Type d\'attaque à simuler (défaut: all)'
    )
    
    args = parser.parse_args()
    
    # Vérifier les privilèges
    import os
    if os.geteuid() != 0:
        logger.error("❌ Ce script doit être exécuté avec les privilèges root!")
        logger.error("   Utilisez: sudo python traffic_simulator.py ...")
        return
    
    logger.info("=" * 60)
    logger.info("⚠️  SIMULATEUR DE TRAFIC RÉSEAU - ENVIRONNEMENT DE TEST UNIQUEMENT")
    logger.info("=" * 60)
    logger.info(f"Cible: {args.target}")
    logger.info(f"Source: {args.source or 'automatique'}")
    logger.info(f"Type: {args.attack}")
    logger.info("=" * 60)
    
    time.sleep(2)  # Pause pour laisser le temps de lire
    
    simulator = TrafficSimulator(args.target, args.source)
    
    if args.attack == 'port-scan' or args.attack == 'all':
        simulator.simulate_port_scan(num_ports=15, delay=0.2)
        time.sleep(5)
    
    if args.attack == 'syn-flood' or args.attack == 'all':
        simulator.simulate_syn_flood(port=80, num_packets=150, duration=10)
        time.sleep(5)
    
    if args.attack == 'icmp-flood' or args.attack == 'all':
        simulator.simulate_icmp_flood(num_packets=100, duration=10)
        time.sleep(5)
    
    if args.attack == 'udp-flood' or args.attack == 'all':
        simulator.simulate_udp_flood(port=53, num_packets=100, duration=10)
        time.sleep(5)
    
    if args.attack == 'normal' or args.attack == 'all':
        simulator.simulate_normal_traffic(duration=20)
    
    logger.info("=" * 60)
    logger.info("✅ Simulation terminée")
    logger.info("=" * 60)


if __name__ == "__main__":
    main()
#!/usr/bin/env python3
"""
Script de démarrage pour le serveur de collecte NetGuard Pro
Peut être exécuté de manière indépendante ou via FastAPI
"""

import argparse
import sys
import signal
import logging
import time
from datetime import datetime

# Importer le serveur amélioré avec intégration DB
from socket_service import EnhancedCollectorServer

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('collector.log'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)

# Variable globale pour le serveur
server_instance = None


def signal_handler(signum, frame):
    """Gérer les signaux d'interruption"""
    logger.info(f"Signal {signum} reçu, arrêt du serveur...")
    if server_instance:
        server_instance.stop()
    sys.exit(0)


def display_banner():
    """Afficher la bannière de démarrage"""
    banner = """
    ╔═══════════════════════════════════════════════════════════╗
    ║                                                           ║
    ║         NetGuard Pro - Serveur de Collecte Socket        ║
    ║                                                           ║
    ║      Réception et traitement des données des agents       ║
    ║                                                           ║
    ╚═══════════════════════════════════════════════════════════╝
    """
    print(banner)


def display_status_loop(server: EnhancedCollectorServer, interval: int = 30):
    """
    Afficher périodiquement le statut du serveur
    
    Args:
        server: Instance du serveur
        interval: Intervalle en secondes
    """
    try:
        while server.base_server.running:
            time.sleep(interval)
            
            # Récupérer les statistiques
            stats = server.get_statistics()
            connections = server.get_active_connections()
            
            logger.info("=" * 70)
            logger.info("STATUT DU SERVEUR")
            logger.info("=" * 70)
            logger.info(f"Uptime: {stats.get('uptime_seconds', 0):.0f}s")
            logger.info(f"Connexions actives: {stats.get('active_connections', 0)}")
            logger.info(f"Total connexions: {stats.get('total_connections', 0)}")
            logger.info(f"Messages reçus: {stats.get('total_messages', 0)}")
            logger.info(f"Données reçues: {stats.get('total_bytes', 0) / 1024 / 1024:.2f} MB")
            logger.info(f"Messages/s: {stats.get('messages_per_second', 0):.2f}")
            logger.info(f"File d'attente: {stats.get('queue_size', 0)} messages")
            
            if connections:
                logger.info("")
                logger.info("Agents connectés:")
                for conn in connections:
                    logger.info(
                        f"  - Agent {conn.get('agent_id', 'N/A')} @ {conn.get('address')} "
                        f"({conn.get('packets_received', 0)} paquets)"
                    )
            
            logger.info("=" * 70)
            
    except KeyboardInterrupt:
        pass


def main():
    """Fonction principale"""
    global server_instance
    
    # Afficher la bannière
    display_banner()
    
    # Parser les arguments
    parser = argparse.ArgumentParser(
        description="Serveur de collecte NetGuard Pro",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Exemples:
  # Démarrer le serveur sur toutes les interfaces
  python start_collector.py
  
  # Démarrer sur un port spécifique
  python start_collector.py --port 9001
  
  # Limiter le nombre de connexions
  python start_collector.py --max-connections 20
  
  # Mode debug avec logs détaillés
  python start_collector.py --debug
  
  # Désactiver l'affichage périodique du statut
  python start_collector.py --no-status-display

Notes:
  - Le serveur enregistre automatiquement les données dans la base de données
  - Les logs sont enregistrés dans collector.log
  - Utilisez Ctrl+C pour arrêter proprement le serveur
        """
    )
    
    parser.add_argument(
        '--host',
        default='0.0.0.0',
        help='Adresse d\'écoute (défaut: 0.0.0.0 = toutes les interfaces)'
    )
    
    parser.add_argument(
        '--port',
        type=int,
        default=9000,
        help='Port d\'écoute (défaut: 9000)'
    )
    
    parser.add_argument(
        '--max-connections',
        type=int,
        default=10,
        help='Nombre maximum de connexions simultanées (défaut: 10)'
    )
    
    parser.add_argument(
        '--timeout',
        type=int,
        default=300,
        help='Timeout d\'inactivité en secondes (défaut: 300)'
    )
    
    parser.add_argument(
        '--buffer-size',
        type=int,
        default=4096,
        help='Taille du buffer de réception (défaut: 4096)'
    )
    
    parser.add_argument(
        '--status-interval',
        type=int,
        default=30,
        help='Intervalle d\'affichage du statut en secondes (défaut: 30)'
    )
    
    parser.add_argument(
        '--no-status-display',
        action='store_true',
        help='Désactiver l\'affichage périodique du statut'
    )
    
    parser.add_argument(
        '--debug',
        action='store_true',
        help='Activer le mode debug (logs détaillés)'
    )
    
    args = parser.parse_args()
    
    # Configurer le niveau de log
    if args.debug:
        logging.getLogger().setLevel(logging.DEBUG)
        logger.debug("Mode debug activé")
    
    # Afficher la configuration
    logger.info("=" * 70)
    logger.info("CONFIGURATION DU SERVEUR")
    logger.info("=" * 70)
    logger.info(f"Hôte: {args.host}")
    logger.info(f"Port: {args.port}")
    logger.info(f"Max connexions: {args.max_connections}")
    logger.info(f"Timeout: {args.timeout}s")
    logger.info(f"Buffer: {args.buffer_size} bytes")
    logger.info(f"Démarrage: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info("=" * 70)
    
    try:
        # Créer le serveur
        server_instance = EnhancedCollectorServer(
            host=args.host,
            port=args.port,
            max_connections=args.max_connections,
            buffer_size=args.buffer_size,
            timeout=args.timeout
        )
        
        # Configurer les gestionnaires de signaux
        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)
        
        logger.info("🚀 Démarrage du serveur de collecte...")
        logger.info("   Appuyez sur Ctrl+C pour arrêter")
        logger.info("")
        
        # Démarrer l'affichage du statut si activé
        if not args.no_status_display:
            import threading
            status_thread = threading.Thread(
                target=display_status_loop,
                args=(server_instance, args.status_interval),
                daemon=True
            )
            status_thread.start()
        
        # Démarrer le serveur (bloquant)
        server_instance.start()
        
    except KeyboardInterrupt:
        logger.info("\nInterruption par l'utilisateur")
    except Exception as e:
        logger.error(f"Erreur fatale: {e}", exc_info=True)
        sys.exit(1)
    finally:
        if server_instance:
            server_instance.stop()
        logger.info("Serveur arrêté. Au revoir!")


if __name__ == "__main__":
    main()
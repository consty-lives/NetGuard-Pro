#!/usr/bin/env python3
"""
Script de démarrage pour l'agent de supervision NetGuard Pro

Usage:
    python start_agent.py --name agent-001 --ip 192.168.1.100 [--interface eth0]
    
Options:
    --name        : Nom unique de l'agent (requis)
    --ip          : Adresse IP de l'agent (requis)
    --interface   : Interface réseau à surveiller (optionnel, défaut: toutes)
    --server-host : Hôte du serveur socket (défaut: localhost)
    --server-port : Port du serveur socket (défaut: 9000)
    --api-url     : URL de l'API FastAPI (défaut: http://localhost:8000)
"""

import argparse
import sys
import logging
import signal
from agent import SupervisionAgent

# Configuration du logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('agent.log'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)

# Variable globale pour l'agent (pour le signal handler)
agent_instance = None


def signal_handler(signum, frame):
    """Gérer les signaux d'interruption (Ctrl+C)"""
    logger.info(f"Signal {signum} reçu, arrêt de l'agent...")
    if agent_instance:
        agent_instance.stop()
    sys.exit(0)


def parse_arguments():
    """Parser les arguments de ligne de commande"""
    parser = argparse.ArgumentParser(
        description="Agent de supervision NetGuard Pro",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Exemples:
  # Démarrer un agent basique
  python start_agent.py --name agent-001 --ip 192.168.1.100
  
  # Surveiller une interface spécifique
  python start_agent.py --name agent-002 --ip 192.168.1.101 --interface eth0
  
  # Connexion à un serveur distant
  python start_agent.py --name agent-003 --ip 192.168.1.102 \\
      --server-host 192.168.1.50 --api-url http://192.168.1.50:8000

Notes:
  - L'agent doit être exécuté avec les privilèges root/administrateur pour la capture de paquets
  - Sous Linux: sudo python start_agent.py ...
  - Sous Windows: exécuter en tant qu'administrateur
        """
    )
    
    # Arguments requis
    parser.add_argument(
        '--name',
        required=True,
        help='Nom unique de l\'agent (ex: agent-001)'
    )
    
    parser.add_argument(
        '--ip',
        required=True,
        help='Adresse IP de l\'agent (ex: 192.168.1.100)'
    )
    
    # Arguments optionnels
    parser.add_argument(
        '--interface',
        default=None,
        help='Interface réseau à surveiller (ex: eth0, wlan0). Par défaut: toutes les interfaces'
    )
    
    parser.add_argument(
        '--server-host',
        default='localhost',
        help='Hôte du serveur socket (défaut: localhost)'
    )
    
    parser.add_argument(
        '--server-port',
        type=int,
        default=9000,
        help='Port du serveur socket (défaut: 9000)'
    )
    
    parser.add_argument(
        '--api-url',
        default='http://localhost:8000',
        help='URL de l\'API FastAPI (défaut: http://localhost:8000)'
    )
    
    parser.add_argument(
        '--debug',
        action='store_true',
        help='Activer le mode debug (logs détaillés)'
    )
    
    return parser.parse_args()


def check_privileges():
    """Vérifier si l'agent a les privilèges nécessaires"""
    import os
    
    if os.name == 'posix':  # Linux/Mac
        if os.geteuid() != 0:
            logger.error("❌ L'agent doit être exécuté avec les privilèges root!")
            logger.error("   Utilisez: sudo python start_agent.py ...")
            return False
    elif os.name == 'nt':  # Windows
        import ctypes
        if not ctypes.windll.shell32.IsUserAnAdmin():
            logger.error("❌ L'agent doit être exécuté en tant qu'administrateur!")
            logger.error("   Cliquez droit -> Exécuter en tant qu'administrateur")
            return False
    
    return True


def display_banner():
    """Afficher la bannière de démarrage"""
    banner = """
    ╔═══════════════════════════════════════════════════════════╗
    ║                                                           ║
    ║              NetGuard Pro - Agent de Supervision          ║
    ║                                                           ║
    ║         Détection d'intrusions et analyse de trafic       ║
    ║                                                           ║
    ╚═══════════════════════════════════════════════════════════╝
    """
    print(banner)


def main():
    """Fonction principale"""
    global agent_instance
    
    # Afficher la bannière
    display_banner()
    
    # Parser les arguments
    args = parse_arguments()
    
    # Configurer le niveau de log
    if args.debug:
        logging.getLogger().setLevel(logging.DEBUG)
        logger.debug("Mode debug activé")
    
    # Vérifier les privilèges
    if not check_privileges():
        sys.exit(1)
    
    logger.info("=" * 60)
    logger.info("Configuration de l'agent:")
    logger.info(f"  Nom: {args.name}")
    logger.info(f"  IP: {args.ip}")
    logger.info(f"  Interface: {args.interface or 'toutes'}")
    logger.info(f"  Serveur socket: {args.server_host}:{args.server_port}")
    logger.info(f"  API URL: {args.api_url}")
    logger.info("=" * 60)
    
    try:
        # Créer l'agent
        agent_instance = SupervisionAgent(
            agent_name=args.name,
            agent_ip=args.ip,
            server_host=args.server_host,
            server_port=args.server_port,
            api_url=args.api_url,
            interface=args.interface
        )
        
        # Configurer le gestionnaire de signaux
        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)
        
        logger.info("🚀 Démarrage de l'agent...")
        logger.info("   Appuyez sur Ctrl+C pour arrêter")
        logger.info("")
        
        # Démarrer la capture
        agent_instance.start_capture()
        
    except KeyboardInterrupt:
        logger.info("Interruption par l'utilisateur")
    except Exception as e:
        logger.error(f"Erreur fatale: {e}", exc_info=True)
        sys.exit(1)
    finally:
        if agent_instance:
            agent_instance.stop()
        logger.info("Agent arrêté. Au revoir!")


if __name__ == "__main__":
    main()
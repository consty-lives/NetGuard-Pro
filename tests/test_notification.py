#!/usr/bin/env python3
"""
Script de test pour le système de notifications SMTP
"""

import argparse
import sys
import logging
from pathlib import Path

# Ajouter le répertoire parent au path
sys.path.insert(0, str(Path(__file__).parent.parent))

from services.notifier import EmailNotifier, EmailConfig

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def test_connection(config: EmailConfig) -> bool:
    """
    Tester la connexion SMTP
    
    Args:
        config: Configuration email
        
    Returns:
        True si la connexion réussit
    """
    import smtplib
    
    logger.info("Test de connexion SMTP...")
    logger.info(f"  Serveur: {config.smtp_host}:{config.smtp_port}")
    logger.info(f"  TLS: {'Oui' if config.use_tls else 'Non'}")
    logger.info(f"  SSL: {'Oui' if config.use_ssl else 'Non'}")
    
    try:
        if config.use_ssl:
            server = smtplib.SMTP_SSL(config.smtp_host, config.smtp_port, timeout=10)
        else:
            server = smtplib.SMTP(config.smtp_host, config.smtp_port, timeout=10)
            if config.use_tls:
                server.starttls()
        
        server.login(config.username, config.password)
        server.quit()
        
        logger.info("✅ Connexion SMTP réussie!")
        return True
        
    except Exception as e:
        logger.error(f"❌ Échec de la connexion SMTP: {e}")
        return False


def test_simple_email(notifier: EmailNotifier, recipient: str) -> bool:
    """
    Tester l'envoi d'un email simple
    
    Args:
        notifier: Instance du notifier
        recipient: Destinataire
        
    Returns:
        True si l'envoi réussit
    """
    logger.info("Test d'envoi d'email simple...")
    
    success = notifier.send_test_email(to_emails=[recipient])
    
    if success:
        logger.info(f"✅ Email de test envoyé à {recipient}")
    else:
        logger.error(f"❌ Échec de l'envoi à {recipient}")
    
    return success


def test_alert_email(notifier: EmailNotifier, recipient: str, severity: str = "high") -> bool:
    """
    Tester l'envoi d'une alerte
    
    Args:
        notifier: Instance du notifier
        recipient: Destinataire
        severity: Sévérité de l'alerte
        
    Returns:
        True si l'envoi réussit
    """
    logger.info(f"Test d'envoi d'alerte ({severity})...")
    
    alert = {
        "alert_type": "port_scan",
        "severity": severity,
        "description": "Ceci est une alerte de test. Un scan de ports a été détecté depuis l'IP 192.168.1.200 ciblant le serveur web principal.",
        "source_ip": "192.168.1.200",
        "agent_id": 1,
        "details": {
            "target_ip": "10.0.0.50",
            "unique_ports": 25,
            "total_attempts": 150,
            "time_window": 60
        }
    }
    
    success = notifier.send_alert_email(alert, to_emails=[recipient])
    
    if success:
        logger.info(f"✅ Alerte de test envoyée à {recipient}")
    else:
        logger.error(f"❌ Échec de l'envoi de l'alerte à {recipient}")
    
    return success


def test_multiple_alerts(notifier: EmailNotifier, recipient: str) -> bool:
    """
    Tester l'envoi de plusieurs types d'alertes
    
    Args:
        notifier: Instance du notifier
        recipient: Destinataire
        
    Returns:
        True si tous les envois réussissent
    """
    logger.info("Test d'envoi de plusieurs alertes...")
    
    alerts = [
        {
            "alert_type": "port_scan",
            "severity": "high",
            "description": "Scan de ports détecté depuis 192.168.1.200",
            "source_ip": "192.168.1.200",
            "agent_id": 1,
            "details": {"unique_ports": 25}
        },
        {
            "alert_type": "syn_flood",
            "severity": "critical",
            "description": "Attaque SYN Flood en cours sur le port 80",
            "source_ip": "203.0.113.45",
            "agent_id": 2,
            "details": {"syn_count": 5000, "unique_sources": 50}
        },
        {
            "alert_type": "abnormal_traffic",
            "severity": "medium",
            "description": "Trafic anormal détecté - volume inhabituel",
            "source_ip": "10.0.0.100",
            "agent_id": 1,
            "details": {"bandwidth": "500 Mbps", "normal_avg": "50 Mbps"}
        }
    ]
    
    success_count = 0
    for alert in alerts:
        if notifier.send_alert_email(alert, to_emails=[recipient]):
            success_count += 1
            logger.info(f"  ✅ Alerte {alert['alert_type']} envoyée")
        else:
            logger.error(f"  ❌ Échec {alert['alert_type']}")
    
    logger.info(f"Résultat: {success_count}/{len(alerts)} alertes envoyées")
    return success_count == len(alerts)


def interactive_config() -> EmailConfig:
    """
    Configuration interactive du serveur SMTP
    
    Returns:
        Configuration email
    """
    print("\n" + "="*60)
    print("CONFIGURATION SMTP INTERACTIVE")
    print("="*60)
    
    # Choix du provider
    print("\nChoisissez votre fournisseur d'email:")
    print("  1. Gmail")
    print("  2. Outlook")
    print("  3. Autre (configuration personnalisée)")
    
    choice = input("\nVotre choix (1-3): ").strip()
    
    if choice == "1":
        email = input("Adresse Gmail: ").strip()
        password = input("Mot de passe d'application: ").strip()
        return EmailConfig.from_gmail(email, password)
    
    elif choice == "2":
        email = input("Adresse Outlook: ").strip()
        password = input("Mot de passe: ").strip()
        return EmailConfig.from_outlook(email, password)
    
    else:
        smtp_host = input("Hôte SMTP: ").strip()
        smtp_port = int(input("Port SMTP (587): ").strip() or "587")
        username = input("Nom d'utilisateur: ").strip()
        password = input("Mot de passe: ").strip()
        from_email = input("Email expéditeur: ").strip()
        use_tls = input("Utiliser TLS? (O/n): ").strip().lower() != 'n'
        
        return EmailConfig(
            smtp_host=smtp_host,
            smtp_port=smtp_port,
            username=username,
            password=password,
            from_email=from_email,
            use_tls=use_tls
        )


def main():
    """Fonction principale"""
    parser = argparse.ArgumentParser(
        description="Test du système de notifications NetGuard Pro",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Exemples:
  # Configuration interactive
  python test_notifications.py --interactive --recipient votre@email.com
  
  # Configuration Gmail
  python test_notifications.py --gmail votre@gmail.com --password "mot_de_passe_app" --recipient test@example.com
  
  # Test complet
  python test_notifications.py --gmail votre@gmail.com --password "pass" --recipient test@example.com --all-tests

Notes:
  - Pour Gmail, utilisez un mot de passe d'application (pas votre mot de passe normal)
  - Activez l'accès SMTP dans les paramètres de votre compte email
        """
    )
    
    # Mode de configuration
    parser.add_argument('--interactive', action='store_true', help='Configuration interactive')
    parser.add_argument('--gmail', help='Adresse Gmail')
    parser.add_argument('--outlook', help='Adresse Outlook')
    parser.add_argument('--password', help='Mot de passe')
    parser.add_argument('--recipient', required=True, help='Email destinataire pour les tests')
    
    # Types de tests
    parser.add_argument('--test-connection', action='store_true', help='Tester la connexion SMTP')
    parser.add_argument('--test-email', action='store_true', help='Envoyer un email de test')
    parser.add_argument('--test-alert', action='store_true', help='Envoyer une alerte de test')
    parser.add_argument('--test-multiple', action='store_true', help='Envoyer plusieurs alertes')
    parser.add_argument('--all-tests', action='store_true', help='Exécuter tous les tests')
    
    args = parser.parse_args()
    
    # Configuration
    if args.interactive:
        config = interactive_config()
    elif args.gmail:
        if not args.password:
            logger.error("--password requis avec --gmail")
            sys.exit(1)
        config = EmailConfig.from_gmail(args.gmail, args.password)
    elif args.outlook:
        if not args.password:
            logger.error("--password requis avec --outlook")
            sys.exit(1)
        config = EmailConfig.from_outlook(args.outlook, args.password)
    else:
        logger.error("Utilisez --interactive, --gmail ou --outlook pour configurer")
        sys.exit(1)
    
    logger.info("="*60)
    logger.info("TEST DU SYSTÈME DE NOTIFICATIONS")
    logger.info("="*60)
    logger.info(f"Serveur: {config.smtp_host}:{config.smtp_port}")
    logger.info(f"Destinataire: {args.recipient}")
    logger.info("="*60)
    
    # Créer le notifier
    notifier = EmailNotifier(
        config=config,
        default_recipients=[args.recipient],
        async_mode=False  # Mode synchrone pour les tests
    )
    
    # Exécuter les tests
    results = {}
    
    if args.all_tests or args.test_connection:
        results['connection'] = test_connection(config)
        print()
    
    if args.all_tests or args.test_email:
        results['email'] = test_simple_email(notifier, args.recipient)
        print()
    
    if args.all_tests or args.test_alert:
        results['alert'] = test_alert_email(notifier, args.recipient)
        print()
    
    if args.all_tests or args.test_multiple:
        results['multiple'] = test_multiple_alerts(notifier, args.recipient)
        print()
    
    # Si aucun test spécifié, faire le test de base
    if not any([args.all_tests, args.test_connection, args.test_email, 
                args.test_alert, args.test_multiple]):
        results['connection'] = test_connection(config)
        if results['connection']:
            results['email'] = test_simple_email(notifier, args.recipient)
    
    # Résumé
    logger.info("="*60)
    logger.info("RÉSUMÉ DES TESTS")
    logger.info("="*60)
    for test_name, result in results.items():
        status = "✅ RÉUSSI" if result else "❌ ÉCHOUÉ"
        logger.info(f"{test_name.upper():<15}: {status}")
    logger.info("="*60)
    
    success_rate = sum(results.values()) / len(results) * 100 if results else 0
    logger.info(f"Taux de réussite: {success_rate:.0f}%")
    
    if success_rate == 100:
        logger.info("🎉 Tous les tests sont passés!")
        sys.exit(0)
    else:
        logger.warning("⚠️  Certains tests ont échoué")
        sys.exit(1)


if __name__ == "__main__":
    main()
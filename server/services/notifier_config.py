"""
Configuration et singleton pour le service de notifications
"""

import os
import logging
from typing import Optional, List
from server.services.notifier import EmailNotifier, EmailConfig

logger = logging.getLogger(__name__)

# Instance globale du notifier (singleton)
_notifier_instance: Optional[EmailNotifier] = None


def get_notifier_instance() -> Optional[EmailNotifier]:
    """
    Obtenir l'instance du notifier (singleton)
    
    Returns:
        Instance du notifier ou None si non configuré
    """
    global _notifier_instance
    
    if _notifier_instance is None:
        logger.warning("Notifier non initialisé. Appelez initialize_notifier() d'abord.")
        # Essayer d'initialiser avec les variables d'environnement
        try:
            initialize_notifier_from_env()
        except Exception as e:
            logger.error(f"Impossible d'initialiser le notifier: {e}")
            return None
    
    return _notifier_instance


def initialize_notifier(
    smtp_host: str,
    smtp_port: int,
    username: str,
    password: str,
    from_email: str,
    default_recipients: List[str],
    from_name: str = "NetGuard Pro",
    use_tls: bool = True,
    use_ssl: bool = False
) -> EmailNotifier:
    """
    Initialiser le notifier avec une configuration personnalisée
    
    Args:
        smtp_host: Hôte SMTP
        smtp_port: Port SMTP
        username: Nom d'utilisateur SMTP
        password: Mot de passe SMTP
        from_email: Email expéditeur
        default_recipients: Liste des destinataires par défaut
        from_name: Nom de l'expéditeur
        use_tls: Utiliser TLS
        use_ssl: Utiliser SSL
        
    Returns:
        Instance du notifier
    """
    global _notifier_instance
    
    config = EmailConfig(
        smtp_host=smtp_host,
        smtp_port=smtp_port,
        username=username,
        password=password,
        from_email=from_email,
        from_name=from_name,
        use_tls=use_tls,
        use_ssl=use_ssl
    )
    
    _notifier_instance = EmailNotifier(
        config=config,
        default_recipients=default_recipients,
        async_mode=True
    )
    
    logger.info(f"Notifier initialisé avec {len(default_recipients)} destinataire(s) par défaut")
    return _notifier_instance


def initialize_notifier_from_env() -> Optional[EmailNotifier]:
    """
    Initialiser le notifier depuis les variables d'environnement
    
    Variables d'environnement requises:
        - SMTP_HOST: Hôte SMTP (ex: smtp.gmail.com)
        - SMTP_PORT: Port SMTP (ex: 587)
        - SMTP_USERNAME: Nom d'utilisateur SMTP
        - SMTP_PASSWORD: Mot de passe SMTP
        - SMTP_FROM_EMAIL: Email expéditeur
        - SMTP_RECIPIENTS: Destinataires séparés par des virgules
        
    Variables optionnelles:
        - SMTP_FROM_NAME: Nom de l'expéditeur (défaut: NetGuard Pro)
        - SMTP_USE_TLS: Utiliser TLS (défaut: true)
        - SMTP_USE_SSL: Utiliser SSL (défaut: false)
        
    Returns:
        Instance du notifier ou None si la configuration est incomplète
    """
    global _notifier_instance
    
    # Vérifier les variables requises
    required_vars = [
        'SMTP_HOST',
        'SMTP_PORT',
        'SMTP_USERNAME',
        'SMTP_PASSWORD',
        'SMTP_FROM_EMAIL',
        'SMTP_RECIPIENTS'
    ]
    
    missing_vars = [var for var in required_vars if not os.getenv(var)]
    
    if missing_vars:
        logger.warning(
            f"Configuration SMTP incomplète. Variables manquantes: {', '.join(missing_vars)}"
        )
        return None
    
    # Récupérer les valeurs
    smtp_host = os.getenv('SMTP_HOST')
    smtp_port = int(os.getenv('SMTP_PORT'))
    username = os.getenv('SMTP_USERNAME')
    password = os.getenv('SMTP_PASSWORD')
    from_email = os.getenv('SMTP_FROM_EMAIL')
    recipients_str = os.getenv('SMTP_RECIPIENTS')
    
    # Variables optionnelles
    from_name = os.getenv('SMTP_FROM_NAME', 'NetGuard Pro')
    use_tls = os.getenv('SMTP_USE_TLS', 'true').lower() == 'true'
    use_ssl = os.getenv('SMTP_USE_SSL', 'false').lower() == 'true'
    
    # Parser les destinataires
    recipients = [email.strip() for email in recipients_str.split(',')]
    
    return initialize_notifier(
        smtp_host=smtp_host,
        smtp_port=smtp_port,
        username=username,
        password=password,
        from_email=from_email,
        default_recipients=recipients,
        from_name=from_name,
        use_tls=use_tls,
        use_ssl=use_ssl
    )


def initialize_notifier_for_gmail(
    email: str,
    app_password: str,
    default_recipients: List[str]
) -> EmailNotifier:
    """
    Initialiser le notifier pour Gmail (configuration pré-définie)
    
    Args:
        email: Adresse Gmail
        app_password: Mot de passe d'application Gmail
        default_recipients: Liste des destinataires
        
    Returns:
        Instance du notifier
    """
    return initialize_notifier(
        smtp_host="smtp.gmail.com",
        smtp_port=587,
        username=email,
        password=app_password,
        from_email=email,
        default_recipients=default_recipients,
        use_tls=True
    )


def initialize_notifier_for_outlook(
    email: str,
    password: str,
    default_recipients: List[str]
) -> EmailNotifier:
    """
    Initialiser le notifier pour Outlook (configuration pré-définie)
    
    Args:
        email: Adresse Outlook
        password: Mot de passe Outlook
        default_recipients: Liste des destinataires
        
    Returns:
        Instance du notifier
    """
    return initialize_notifier(
        smtp_host="smtp-mail.outlook.com",
        smtp_port=587,
        username=email,
        password=password,
        from_email=email,
        default_recipients=default_recipients,
        use_tls=True
    )


def shutdown_notifier():
    """Arrêter le notifier et libérer les ressources"""
    global _notifier_instance
    
    if _notifier_instance:
        _notifier_instance.stop_worker()
        _notifier_instance = None
        logger.info("Notifier arrêté")
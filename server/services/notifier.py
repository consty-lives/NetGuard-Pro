"""
Service de notifications par email pour NetGuard Pro
Envoi d'alertes de sécurité par SMTP
"""

import smtplib
import logging
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders
from datetime import datetime
from typing import List, Dict, Optional
from pathlib import Path
import threading
from queue import Queue, Empty
import time

from jinja2 import Environment, FileSystemLoader, select_autoescape

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class EmailConfig:
    """Configuration du serveur SMTP"""
    
    def __init__(
        self,
        smtp_host: str,
        smtp_port: int,
        username: str,
        password: str,
        from_email: str,
        from_name: str = "NetGuard Pro",
        use_tls: bool = True,
        use_ssl: bool = False
    ):
        """
        Initialiser la configuration SMTP
        
        Args:
            smtp_host: Hôte du serveur SMTP (ex: smtp.gmail.com)
            smtp_port: Port SMTP (587 pour TLS, 465 pour SSL, 25 pour non sécurisé)
            username: Nom d'utilisateur SMTP
            password: Mot de passe SMTP
            from_email: Adresse email d'envoi
            from_name: Nom de l'expéditeur
            use_tls: Utiliser STARTTLS
            use_ssl: Utiliser SSL/TLS
        """
        self.smtp_host = smtp_host
        self.smtp_port = smtp_port
        self.username = username
        self.password = password
        self.from_email = from_email
        self.from_name = from_name
        self.use_tls = use_tls
        self.use_ssl = use_ssl
    
    @classmethod
    def from_gmail(cls, email: str, password: str) -> 'EmailConfig':
        """
        Configuration pré-configurée pour Gmail
        
        Args:
            email: Adresse Gmail
            password: Mot de passe d'application Gmail
        """
        return cls(
            smtp_host="smtp.gmail.com",
            smtp_port=587,
            username=email,
            password=password,
            from_email=email,
            from_name="NetGuard Pro",
            use_tls=True
        )
    
    @classmethod
    def from_outlook(cls, email: str, password: str) -> 'EmailConfig':
        """Configuration pré-configurée pour Outlook"""
        return cls(
            smtp_host="smtp-mail.outlook.com",
            smtp_port=587,
            username=email,
            password=password,
            from_email=email,
            from_name="NetGuard Pro",
            use_tls=True
        )


class EmailNotifier:
    """Service de notification par email"""
    
    def __init__(
        self,
        config: EmailConfig,
        default_recipients: List[str] = None,
        template_dir: str = "templates/email",
        async_mode: bool = True,
        rate_limit: int = 10  # emails par minute
    ):
        """
        Initialiser le notifier
        
        Args:
            config: Configuration SMTP
            default_recipients: Liste d'emails par défaut
            template_dir: Répertoire des templates Jinja2
            async_mode: Envoi asynchrone (recommandé)
            rate_limit: Limite d'emails par minute
        """
        self.config = config
        self.default_recipients = default_recipients or []
        self.async_mode = async_mode
        self.rate_limit = rate_limit
        
        # Initialiser Jinja2 pour les templates
        try:
            self.jinja_env = Environment(
                loader=FileSystemLoader(template_dir),
                autoescape=select_autoescape(['html', 'xml'])
            )
        except Exception as e:
            logger.warning(f"Impossible de charger les templates Jinja2: {e}")
            self.jinja_env = None
        
        # File d'attente pour l'envoi asynchrone
        self.email_queue = Queue()
        self.worker_thread = None
        self.running = False
        
        # Statistiques
        self.stats = {
            "total_sent": 0,
            "total_failed": 0,
            "last_sent": None,
            "emails_this_minute": 0,
            "last_minute_reset": time.time()
        }
        
        # Démarrer le worker si mode asynchrone
        if self.async_mode:
            self.start_worker()
    
    def start_worker(self):
        """Démarrer le thread worker pour l'envoi asynchrone"""
        if self.worker_thread and self.worker_thread.is_alive():
            logger.warning("Worker déjà démarré")
            return
        
        self.running = True
        self.worker_thread = threading.Thread(target=self._worker, daemon=True)
        self.worker_thread.start()
        logger.info("Worker d'envoi d'emails démarré")
    
    def stop_worker(self):
        """Arrêter le worker"""
        self.running = False
        if self.worker_thread:
            self.worker_thread.join(timeout=5)
        logger.info("Worker d'envoi d'emails arrêté")
    
    def _worker(self):
        """Thread worker pour l'envoi asynchrone"""
        while self.running:
            try:
                # Vérifier la limite de taux
                current_time = time.time()
                if current_time - self.stats["last_minute_reset"] >= 60:
                    self.stats["emails_this_minute"] = 0
                    self.stats["last_minute_reset"] = current_time
                
                if self.stats["emails_this_minute"] >= self.rate_limit:
                    time.sleep(1)
                    continue
                
                # Récupérer un email de la queue
                try:
                    email_data = self.email_queue.get(timeout=1)
                except Empty:
                    continue
                
                # Envoyer l'email
                success = self._send_email_sync(**email_data)
                
                if success:
                    self.stats["total_sent"] += 1
                    self.stats["emails_this_minute"] += 1
                    self.stats["last_sent"] = datetime.utcnow()
                else:
                    self.stats["total_failed"] += 1
                
                self.email_queue.task_done()
                
            except Exception as e:
                logger.error(f"Erreur dans le worker d'emails: {e}")
    
    def _send_email_sync(
        self,
        to_emails: List[str],
        subject: str,
        body_text: str,
        body_html: Optional[str] = None,
        attachments: List[str] = None
    ) -> bool:
        """
        Envoyer un email de manière synchrone
        
        Args:
            to_emails: Liste d'adresses destinataires
            subject: Sujet de l'email
            body_text: Corps en texte brut
            body_html: Corps en HTML (optionnel)
            attachments: Liste de chemins de fichiers à attacher
            
        Returns:
            True si l'envoi réussit
        """
        try:
            # Créer le message
            msg = MIMEMultipart('alternative')
            msg['From'] = f"{self.config.from_name} <{self.config.from_email}>"
            msg['To'] = ", ".join(to_emails)
            msg['Subject'] = subject
            msg['Date'] = datetime.utcnow().strftime("%a, %d %b %Y %H:%M:%S +0000")
            
            # Ajouter le corps texte
            msg.attach(MIMEText(body_text, 'plain', 'utf-8'))
            
            # Ajouter le corps HTML si présent
            if body_html:
                msg.attach(MIMEText(body_html, 'html', 'utf-8'))
            
            # Ajouter les pièces jointes
            if attachments:
                for filepath in attachments:
                    try:
                        with open(filepath, 'rb') as f:
                            part = MIMEBase('application', 'octet-stream')
                            part.set_payload(f.read())
                            encoders.encode_base64(part)
                            part.add_header(
                                'Content-Disposition',
                                f'attachment; filename={Path(filepath).name}'
                            )
                            msg.attach(part)
                    except Exception as e:
                        logger.error(f"Erreur lors de l'ajout de la pièce jointe {filepath}: {e}")
            
            # Connexion au serveur SMTP
            if self.config.use_ssl:
                server = smtplib.SMTP_SSL(self.config.smtp_host, self.config.smtp_port)
            else:
                server = smtplib.SMTP(self.config.smtp_host, self.config.smtp_port)
                if self.config.use_tls:
                    server.starttls()
            
            # Authentification
            server.login(self.config.username, self.config.password)
            
            # Envoi
            server.send_message(msg)
            server.quit()
            
            logger.info(f"Email envoyé avec succès à {', '.join(to_emails)}: {subject}")
            return True
            
        except Exception as e:
            logger.error(f"Erreur lors de l'envoi de l'email: {e}")
            return False
    
    def send_email(
        self,
        to_emails: List[str] = None,
        subject: str = "",
        body_text: str = "",
        body_html: Optional[str] = None,
        attachments: List[str] = None
    ) -> bool:
        """
        Envoyer un email (asynchrone ou synchrone selon la configuration)
        
        Args:
            to_emails: Liste d'adresses (utilise default_recipients si None)
            subject: Sujet de l'email
            body_text: Corps en texte brut
            body_html: Corps en HTML (optionnel)
            attachments: Liste de chemins de fichiers
            
        Returns:
            True si mis en queue (async) ou envoyé (sync)
        """
        recipients = to_emails or self.default_recipients
        if not recipients:
            logger.error("Aucun destinataire spécifié")
            return False
        
        email_data = {
            "to_emails": recipients,
            "subject": subject,
            "body_text": body_text,
            "body_html": body_html,
            "attachments": attachments
        }
        
        if self.async_mode:
            self.email_queue.put(email_data)
            return True
        else:
            return self._send_email_sync(**email_data)
    
    def send_alert_email(
        self,
        alert: Dict,
        to_emails: List[str] = None,
        include_recommendations: bool = True
    ) -> bool:
        """
        Envoyer un email d'alerte de sécurité
        
        Args:
            alert: Dictionnaire contenant les informations de l'alerte
            to_emails: Destinataires (défaut: default_recipients)
            include_recommendations: Inclure des recommandations
            
        Returns:
            True si l'email est envoyé/mis en queue
        """
        # Déterminer le niveau de priorité
        severity = alert.get('severity', 'medium')
        priority_prefix = {
            'critical': '🚨 [CRITIQUE]',
            'high': '⚠️  [HAUTE]',
            'medium': '⚡ [MOYENNE]',
            'low': 'ℹ️  [BASSE]'
        }.get(severity, '')
        
        subject = f"{priority_prefix} NetGuard Pro - {alert.get('alert_type', 'Alerte')}"
        
        # Corps texte brut
        body_text = self._generate_alert_text(alert, include_recommendations)
        
        # Corps HTML si templates disponibles
        body_html = None
        if self.jinja_env:
            try:
                template = self.jinja_env.get_template('alert_email.html')
                body_html = template.render(
                    alert=alert,
                    include_recommendations=include_recommendations,
                    timestamp=datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")
                )
            except Exception as e:
                logger.warning(f"Impossible de générer le HTML: {e}")
        
        return self.send_email(
            to_emails=to_emails,
            subject=subject,
            body_text=body_text,
            body_html=body_html
        )
    
    def _generate_alert_text(self, alert: Dict, include_recommendations: bool) -> str:
        """
        Générer le corps texte d'une alerte
        
        Args:
            alert: Dictionnaire d'alerte
            include_recommendations: Inclure les recommandations
            
        Returns:
            Corps de l'email en texte brut
        """
        severity_emoji = {
            'critical': '🚨',
            'high': '⚠️',
            'medium': '⚡',
            'low': 'ℹ️'
        }
        
        text = f"""
═══════════════════════════════════════════════════════════
    {severity_emoji.get(alert.get('severity', 'medium'), '')} ALERTE DE SÉCURITÉ - NETGUARD PRO
═══════════════════════════════════════════════════════════

TYPE D'ALERTE : {alert.get('alert_type', 'Inconnu').upper()}
SÉVÉRITÉ      : {alert.get('severity', 'medium').upper()}
DATE/HEURE    : {datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")}
AGENT ID      : {alert.get('agent_id', 'N/A')}

───────────────────────────────────────────────────────────
DESCRIPTION
───────────────────────────────────────────────────────────
{alert.get('description', 'Aucune description disponible')}

───────────────────────────────────────────────────────────
DÉTAILS
───────────────────────────────────────────────────────────
IP Source     : {alert.get('source_ip', 'N/A')}
"""
        
        # Ajouter les détails supplémentaires
        details = alert.get('details', {})
        if details:
            for key, value in details.items():
                text += f"{key.replace('_', ' ').title():<14}: {value}\n"
        
        # Recommandations
        if include_recommendations:
            recommendations = self._get_recommendations(alert.get('alert_type'))
            if recommendations:
                text += f"""
───────────────────────────────────────────────────────────
RECOMMANDATIONS
───────────────────────────────────────────────────────────
{recommendations}
"""
        
        text += """
═══════════════════════════════════════════════════════════
Ce message est généré automatiquement par NetGuard Pro.
Pour plus de détails, consultez le dashboard web.
═══════════════════════════════════════════════════════════
"""
        
        return text
    
    def _get_recommendations(self, alert_type: str) -> str:
        """
        Obtenir des recommandations selon le type d'alerte
        
        Args:
            alert_type: Type d'alerte
            
        Returns:
            Texte avec les recommandations
        """
        recommendations = {
            'port_scan': """
1. Bloquer l'IP source avec un firewall
2. Vérifier les logs pour d'autres activités suspectes
3. Renforcer les règles de pare-feu
4. Considérer l'utilisation d'un système IDS/IPS
5. Notifier l'équipe de sécurité
""",
            'syn_flood': """
1. Activer la protection SYN cookies sur le serveur
2. Augmenter la taille de la file d'attente TCP
3. Utiliser un service anti-DDoS (CloudFlare, AWS Shield)
4. Bloquer l'IP source si possible
5. Contacter votre fournisseur d'accès si l'attaque persiste
""",
            'abnormal_traffic': """
1. Analyser le trafic anormal en détail
2. Vérifier si un système est compromis
3. Examiner les processus suspects
4. Mettre à jour les règles de détection
5. Documenter l'incident pour analyse future
"""
        }
        
        return recommendations.get(alert_type, """
1. Vérifier les logs système pour plus d'informations
2. Analyser l'activité réseau récente
3. Consulter l'équipe de sécurité si nécessaire
4. Documenter l'incident
""")
    
    def send_test_email(self, to_emails: List[str] = None) -> bool:
        """
        Envoyer un email de test
        
        Args:
            to_emails: Destinataires du test
            
        Returns:
            True si l'envoi réussit
        """
        subject = "Test NetGuard Pro - Configuration SMTP"
        body_text = f"""
Ceci est un email de test de NetGuard Pro.

Si vous recevez ce message, votre configuration SMTP est correcte.

Détails de la configuration:
- Serveur SMTP: {self.config.smtp_host}:{self.config.smtp_port}
- Expéditeur: {self.config.from_email}
- TLS: {'Oui' if self.config.use_tls else 'Non'}
- SSL: {'Oui' if self.config.use_ssl else 'Non'}

Date/Heure: {datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")}

---
NetGuard Pro - Système de détection d'intrusions
"""
        
        body_html = f"""
<!DOCTYPE html>
<html>
<head>
    <style>
        body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
        .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
        .header {{ background: #4CAF50; color: white; padding: 20px; text-align: center; }}
        .content {{ padding: 20px; background: #f9f9f9; }}
        .footer {{ padding: 20px; text-align: center; color: #666; font-size: 12px; }}
        .success {{ color: #4CAF50; font-weight: bold; }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>✅ Test NetGuard Pro</h1>
        </div>
        <div class="content">
            <p class="success">Configuration SMTP validée avec succès !</p>
            <p>Si vous recevez ce message, votre configuration est correcte.</p>
            <h3>Détails de la configuration:</h3>
            <ul>
                <li><strong>Serveur SMTP:</strong> {self.config.smtp_host}:{self.config.smtp_port}</li>
                <li><strong>Expéditeur:</strong> {self.config.from_email}</li>
                <li><strong>TLS:</strong> {'Oui' if self.config.use_tls else 'Non'}</li>
                <li><strong>SSL:</strong> {'Oui' if self.config.use_ssl else 'Non'}</li>
            </ul>
            <p><strong>Date/Heure:</strong> {datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")}</p>
        </div>
        <div class="footer">
            NetGuard Pro - Système de détection d'intrusions
        </div>
    </div>
</body>
</html>
"""
        
        return self.send_email(
            to_emails=to_emails,
            subject=subject,
            body_text=body_text,
            body_html=body_html
        )
    
    def get_statistics(self) -> Dict:
        """
        Obtenir les statistiques d'envoi
        
        Returns:
            Dictionnaire avec les statistiques
        """
        return {
            **self.stats,
            "queue_size": self.email_queue.qsize() if self.async_mode else 0,
            "worker_running": self.running if self.async_mode else None
        }
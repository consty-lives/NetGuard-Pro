# Guide du Système de Notifications - NetGuard Pro

## Vue d'ensemble

Le système de notifications envoie automatiquement des alertes par email lorsque des menaces de sécurité sont détectées. Il utilise le protocole SMTP et supporte Gmail, Outlook et tout serveur SMTP personnalisé.

## 🎯 Fonctionnalités

- ✅ Envoi automatique d'alertes par email
- ✅ Templates HTML professionnels
- ✅ Envoi asynchrone (file d'attente)
- ✅ Rate limiting (limitation du débit)
- ✅ Support multi-destinataires
- ✅ Configuration flexible (Gmail, Outlook, personnalisé)
- ✅ Niveaux de sévérité configurables
- ✅ Recommandations de sécurité incluses

## 📧 Configuration

### Option 1 : Gmail (Recommandé pour les tests)

#### Étape 1 : Créer un mot de passe d'application

1. Allez sur [https://myaccount.google.com/security](https://myaccount.google.com/security)
2. Activez la **validation en 2 étapes** si ce n'est pas déjà fait
3. Recherchez **"Mots de passe des applications"**
4. Créez un nouveau mot de passe pour "NetGuard Pro"
5. Copiez le mot de passe généré (16 caractères)

#### Étape 2 : Configuration

**Fichier `.env` :**
```bash
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USERNAME=votre-email@gmail.com
SMTP_PASSWORD=xxxx xxxx xxxx xxxx  # Mot de passe d'application
SMTP_FROM_EMAIL=votre-email@gmail.com
SMTP_FROM_NAME=NetGuard Pro
SMTP_RECIPIENTS=admin@example.com,security@example.com
SMTP_USE_TLS=true
SMTP_USE_SSL=false
```

**Ou via API :**
```bash
curl -X POST http://localhost:8000/api/notifications/configure/gmail \
  -H "Content-Type: application/json" \
  -d '{
    "email": "votre@gmail.com",
    "app_password": "xxxx xxxx xxxx xxxx",
    "default_recipients": ["admin@example.com"]
  }'
```

### Option 2 : Outlook

**Fichier `.env` :**
```bash
SMTP_HOST=smtp-mail.outlook.com
SMTP_PORT=587
SMTP_USERNAME=votre-email@outlook.com
SMTP_PASSWORD=votre_mot_de_passe
SMTP_FROM_EMAIL=votre-email@outlook.com
SMTP_RECIPIENTS=admin@example.com
SMTP_USE_TLS=true
```

**Ou via API :**
```bash
curl -X POST http://localhost:8000/api/notifications/configure/outlook \
  -H "Content-Type: application/json" \
  -d '{
    "email": "votre@outlook.com",
    "password": "votre_mot_de_passe",
    "default_recipients": ["admin@example.com"]
  }'
```

### Option 3 : Serveur SMTP personnalisé

**Via API :**
```bash
curl -X POST http://localhost:8000/api/notifications/configure \
  -H "Content-Type: application/json" \
  -d '{
    "smtp_host": "smtp.example.com",
    "smtp_port": 587,
    "username": "user@example.com",
    "password": "password",
    "from_email": "noreply@example.com",
    "default_recipients": ["admin@example.com"],
    "use_tls": true
  }'
```

## 🧪 Tests

### Test rapide avec le script

```bash
# Test avec Gmail
python tests/test_notifications.py \
  --gmail votre@gmail.com \
  --password "xxxx xxxx xxxx xxxx" \
  --recipient test@example.com \
  --all-tests

# Configuration interactive
python tests/test_notifications.py --interactive --recipient test@example.com
```

### Test via API

```bash
# Envoyer un email de test
curl -X POST http://localhost:8000/api/notifications/test \
  -H "Content-Type: application/json" \
  -d '{
    "recipients": ["test@example.com"]
  }'

# Envoyer une alerte de test
curl -X POST http://localhost:8000/api/notifications/send-alert \
  -H "Content-Type: application/json" \
  -d '{
    "alert_type": "port_scan",
    "severity": "high",
    "description": "Test d'\''alerte",
    "source_ip": "192.168.1.100",
    "agent_id": 1,
    "recipients": ["test@example.com"]
  }'
```

## 📊 Monitoring

### Vérifier le statut

```bash
curl http://localhost:8000/api/notifications/status
```

**Réponse :**
```json
{
  "configured": true,
  "smtp_host": "smtp.gmail.com",
  "smtp_port": 587,
  "from_email": "votre@gmail.com",
  "default_recipients": ["admin@example.com"],
  "statistics": {
    "total_sent": 15,
    "total_failed": 0,
    "emails_this_minute": 3,
    "queue_size": 0
  }
}
```

### Statistiques détaillées

```bash
curl http://localhost:8000/api/notifications/statistics
```

## ⚙️ Niveaux de sévérité

Le système envoie des notifications automatiquement selon la sévérité :

| Niveau | Emoji | Envoi auto | Couleur |
|--------|-------|------------|---------|
| **Critical** | 🚨 | Oui | Rouge |
| **High** | ⚠️ | Oui | Orange |
| **Medium** | ⚡ | Non* | Jaune |
| **Low** | ℹ️ | Non* | Bleu |

*Configurable via `ALERT_EMAIL_SEVERITIES`

## 📝 Format des emails

### Email d'alerte

Les emails d'alerte incluent :

1. **En-tête coloré** selon la sévérité
2. **Badge de sévérité**
3. **Description détaillée** de l'alerte
4. **Informations techniques** :
   - Agent ID
   - IP source
   - Date/heure
   - Détails supplémentaires
5. **Recommandations de sécurité** contextuelles
6. **Bouton d'action** vers le dashboard

### Email de test

Email simple pour vérifier la configuration SMTP.

## 🔧 Configuration avancée

### Rate Limiting

Par défaut, le système limite l'envoi à **10 emails par minute** pour éviter le blocage par les serveurs SMTP.

```python
notifier = EmailNotifier(
    config=config,
    rate_limit=10  # emails par minute
)
```

### Mode asynchrone

Le mode asynchrone (activé par défaut) utilise une file d'attente :

```python
notifier = EmailNotifier(
    config=config,
    async_mode=True  # Recommandé
)
```

**Avantages :**
- Ne bloque pas la capture de paquets
- Gestion automatique des erreurs
- Retry sur échec

### Templates personnalisés

Modifiez le template HTML dans `templates/email/alert_email.html` pour personnaliser l'apparence des emails.

## 🚨 Résolution de problèmes

### Problème : "Authentication failed"

**Gmail :**
- Vérifiez que vous utilisez un **mot de passe d'application**, pas votre mot de passe normal
- Vérifiez que la validation en 2 étapes est activée
- Vérifiez que l'accès SMTP n'est pas bloqué

**Outlook :**
- Vérifiez les paramètres de sécurité de votre compte
- Autorisez l'accès aux "applications moins sécurisées"

### Problème : "Connection refused"

- Vérifiez l'adresse et le port SMTP
- Vérifiez votre firewall
- Testez avec `telnet smtp.gmail.com 587`

### Problème : Emails non reçus

- Vérifiez les **spams/indésirables**
- Vérifiez l'adresse email destinataire
- Consultez les logs : `tail -f netguard.log`

### Problème : Rate limit dépassé

```
WARNING - Rate limit atteint (10 emails/minute)
```

**Solutions :**
- Augmenter `rate_limit` dans la configuration
- Attendre 1 minute
- Filtrer les alertes par sévérité

## 📚 Exemples de code

### Envoi manuel d'une alerte

```python
from services.notifier_config import get_notifier_instance

notifier = get_notifier_instance()

alert = {
    "alert_type": "syn_flood",
    "severity": "critical",
    "description": "Attaque SYN Flood détectée",
    "source_ip": "203.0.113.45",
    "agent_id": 2,
    "details": {
        "syn_count": 5000,
        "target_port": 80
    }
}

notifier.send_alert_email(alert, to_emails=["admin@example.com"])
```

### Configuration programmatique

```python
from services.notifier_config import initialize_notifier_for_gmail

notifier = initialize_notifier_for_gmail(
    email="votre@gmail.com",
    app_password="xxxx xxxx xxxx xxxx",
    default_recipients=["admin@example.com", "security@example.com"]
)

# Tester
notifier.send_test_email()
```

## 🔐 Sécurité

### Bonnes pratiques

1. **Ne JAMAIS commiter** les mots de passe dans Git
2. Utilisez des **mots de passe d'application** (Gmail)
3. Limitez les **destinataires autorisés**
4. Surveillez les **logs d'envoi**
5. Activez le **rate limiting**
6. Utilisez **TLS/SSL** pour le chiffrement

### Fichier .env

Ajoutez `.env` au `.gitignore` :

```bash
echo ".env" >> .gitignore
```

## 📈 Métriques

Le système collecte automatiquement :

- Nombre total d'emails envoyés
- Nombre d'échecs
- Taux d'envoi par minute
- Taille de la file d'attente
- Dernier envoi réussi

Consultez : `GET /api/notifications/statistics`

## 🎨 Personnalisation

### Modifier le template

Éditez `templates/email/alert_email.html` :

```html
<div class="header {{ alert.severity }}">
    <h1>Votre Titre Personnalisé</h1>
</div>
```

### Ajouter des destinataires dynamiques

```python
# Selon le type d'alerte
recipients = {
    "port_scan": ["network-team@example.com"],
    "syn_flood": ["ddos-team@example.com"],
    "default": ["admin@example.com"]
}

alert_type = alert.get("alert_type")
to_emails = recipients.get(alert_type, recipients["default"])

notifier.send_alert_email(alert, to_emails=to_emails)
```

## 📞 Support

Pour toute question sur les notifications :

1. Consultez les logs : `tail -f netguard.log`
2. Vérifiez la configuration : `GET /api/notifications/status`
3. Testez la connexion : `python tests/test_notifications.py`
4. Consultez la documentation de votre fournisseur SMTP
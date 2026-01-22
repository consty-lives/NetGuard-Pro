# Guide de Déploiement Complet - NetGuard Pro

## 📋 Vue d'ensemble

Ce guide vous accompagne dans le déploiement complet de NetGuard Pro, du serveur central aux agents de supervision.

## 🏗️ Architecture de déploiement

```
┌─────────────────────────────────────────────────────────┐
│                    Serveur Central                      │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐ │
│  │   FastAPI    │  │    Socket    │  │     SMTP     │ │
│  │  (Port 8000) │  │  (Port 9000) │  │   Notifier   │ │
│  └──────────────┘  └──────────────┘  └──────────────┘ │
│           │                │                            │
│           └────────┬───────┘                            │
│                    │                                    │
│           ┌────────▼────────┐                          │
│           │   Base SQLite   │                          │
│           └─────────────────┘                          │
└─────────────────────────────────────────────────────────┘
                         ▲
                         │
        ┌────────────────┼────────────────┐
        │                │                │
   ┌────▼─────┐    ┌────▼─────┐    ┌────▼─────┐
   │ Agent 1  │    │ Agent 2  │    │ Agent 3  │
   │ (Scapy)  │    │ (Scapy)  │    │ (Scapy)  │
   └──────────┘    └──────────┘    └──────────┘
```

## 🚀 Déploiement du Serveur Central

### Étape 1 : Préparation de l'environnement

```bash
# 1. Cloner ou copier le projet
cd /opt
git clone <votre-repo> netguard-pro
cd netguard-pro

# 2. Créer l'environnement virtuel
python3 -m venv venv
source venv/bin/activate  # Linux/Mac
# ou
venv\Scripts\activate  # Windows

# 3. Installer les dépendances
pip install -r requirements.txt
```

### Étape 2 : Configuration

```bash
# 1. Copier l'exemple de configuration
cp .env.example .env

# 2. Éditer la configuration
nano .env
```

**Configuration minimale :**

```bash
# Base de données
DATABASE_URL=sqlite:///./netguard.db

# Serveur Socket
SOCKET_HOST=0.0.0.0
SOCKET_PORT=9000

# API FastAPI
API_HOST=0.0.0.0
API_PORT=8000

# SMTP (Gmail)
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USERNAME=votre@gmail.com
SMTP_PASSWORD=mot_de_passe_app
SMTP_FROM_EMAIL=votre@gmail.com
SMTP_RECIPIENTS=admin@example.com
SMTP_USE_TLS=true
```

### Étape 3 : Initialisation de la base de données

```bash
# La base de données sera créée automatiquement au premier démarrage
# Ou créer manuellement :
python -c "from server.database import engine; from server.models import Base; Base.metadata.create_all(bind=engine)"
```

### Étape 4 : Test du serveur

```bash
# Démarrer le serveur en mode développement
uvicorn server.main:app --host 0.0.0.0 --port 8000 --reload

# Tester
curl http://localhost:8000/api/health
```

### Étape 5 : Déploiement en production

#### Option A : Systemd (Linux)

Créer `/etc/systemd/system/netguard.service` :

```ini
[Unit]
Description=NetGuard Pro Server
After=network.target

[Service]
Type=simple
User=netguard
Group=netguard
WorkingDirectory=/opt/netguard-pro
Environment="PATH=/opt/netguard-pro/venv/bin"
ExecStart=/opt/netguard-pro/venv/bin/uvicorn server.main:app --host 0.0.0.0 --port 8000 --workers 4
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

```bash
# Activer et démarrer
sudo systemctl daemon-reload
sudo systemctl enable netguard
sudo systemctl start netguard
sudo systemctl status netguard
```

#### Option B : Gunicorn (Production)

```bash
# Installer Gunicorn
pip install gunicorn

# Démarrer avec Gunicorn
gunicorn server.main:app \
    --workers 4 \
    --worker-class uvicorn.workers.UvicornWorker \
    --bind 0.0.0.0:8000 \
    --access-logfile /var/log/netguard/access.log \
    --error-logfile /var/log/netguard/error.log \
    --daemon
```

#### Option C : Docker (Recommandé)

Créer `Dockerfile` :

```dockerfile
FROM python:3.10-slim

WORKDIR /app

# Installer les dépendances système
RUN apt-get update && apt-get install -y \
    gcc \
    libpcap-dev \
    && rm -rf /var/lib/apt/lists/*

# Copier les fichiers
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Exposer les ports
EXPOSE 8000 9000

# Démarrer le serveur
CMD ["uvicorn", "server.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

Créer `docker-compose.yml` :

```yaml
version: '3.8'

services:
  netguard-server:
    build: .
    ports:
      - "8000:8000"
      - "9000:9000"
    volumes:
      - ./data:/app/data
      - ./logs:/app/logs
    environment:
      - DATABASE_URL=sqlite:///./data/netguard.db
      - SMTP_HOST=${SMTP_HOST}
      - SMTP_PORT=${SMTP_PORT}
      - SMTP_USERNAME=${SMTP_USERNAME}
      - SMTP_PASSWORD=${SMTP_PASSWORD}
      - SMTP_RECIPIENTS=${SMTP_RECIPIENTS}
    restart: unless-stopped
```

```bash
# Démarrer avec Docker
docker-compose up -d

# Voir les logs
docker-compose logs -f
```

### Étape 6 : Configuration du pare-feu

```bash
# UFW (Ubuntu/Debian)
sudo ufw allow 8000/tcp  # API HTTP
sudo ufw allow 9000/tcp  # Socket serveur
sudo ufw reload

# Firewalld (CentOS/RHEL)
sudo firewall-cmd --permanent --add-port=8000/tcp
sudo firewall-cmd --permanent --add-port=9000/tcp
sudo firewall-cmd --reload
```

### Étape 7 : Reverse Proxy (Nginx)

Créer `/etc/nginx/sites-available/netguard` :

```nginx
server {
    listen 80;
    server_name netguard.example.com;

    # Rediriger vers HTTPS
    return 301 https://$server_name$request_uri;
}

server {
    listen 443 ssl http2;
    server_name netguard.example.com;

    ssl_certificate /etc/letsencrypt/live/netguard.example.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/netguard.example.com/privkey.pem;

    # Proxy vers FastAPI
    location / {
        proxy_pass http://localhost:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    # WebSocket (si activé)
    location /ws {
        proxy_pass http://localhost:8000;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
    }
}
```

```bash
# Activer le site
sudo ln -s /etc/nginx/sites-available/netguard /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl reload nginx
```

## 🤖 Déploiement des Agents

### Étape 1 : Installation sur les serveurs à surveiller

```bash
# 1. Copier les fichiers de l'agent
scp -r agent/ user@server:/opt/netguard-agent/

# 2. Se connecter au serveur
ssh user@server

# 3. Installer les dépendances
cd /opt/netguard-agent
python3 -m venv venv
source venv/bin/activate
pip install scapy requests
```

### Étape 2 : Configuration de l'agent

```bash
# Créer un script de configuration
cat > /opt/netguard-agent/config.env << EOF
AGENT_NAME=agent-web-server-01
AGENT_IP=$(hostname -I | awk '{print $1}')
SERVER_HOST=netguard.example.com
SERVER_PORT=9000
API_URL=https://netguard.example.com
INTERFACE=eth0
EOF
```

### Étape 3 : Test de l'agent

```bash
# Test manuel (nécessite root)
sudo python agent/start_agent.py \
    --name agent-web-server-01 \
    --ip $(hostname -I | awk '{print $1}') \
    --server-host netguard.example.com \
    --interface eth0
```

### Étape 4 : Service systemd pour l'agent

Créer `/etc/systemd/system/netguard-agent.service` :

```ini
[Unit]
Description=NetGuard Pro Agent
After=network.target

[Service]
Type=simple
User=root
WorkingDirectory=/opt/netguard-agent
Environment="PATH=/opt/netguard-agent/venv/bin"
EnvironmentFile=/opt/netguard-agent/config.env
ExecStart=/opt/netguard-agent/venv/bin/python agent/start_agent.py \
    --name ${AGENT_NAME} \
    --ip ${AGENT_IP} \
    --server-host ${SERVER_HOST} \
    --server-port ${SERVER_PORT} \
    --api-url ${API_URL} \
    --interface ${INTERFACE}
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

```bash
# Activer et démarrer
sudo systemctl daemon-reload
sudo systemctl enable netguard-agent
sudo systemctl start netguard-agent
sudo systemctl status netguard-agent
```

### Étape 5 : Déploiement automatisé avec Ansible

Créer `deploy-agent.yml` :

```yaml
---
- name: Deploy NetGuard Agent
  hosts: monitored_servers
  become: yes
  
  vars:
    netguard_server: "netguard.example.com"
    agent_version: "1.0.0"
  
  tasks:
    - name: Install dependencies
      apt:
        name:
          - python3
          - python3-pip
          - python3-venv
          - libpcap-dev
        state: present
    
    - name: Create agent directory
      file:
        path: /opt/netguard-agent
        state: directory
        mode: '0755'
    
    - name: Copy agent files
      copy:
        src: agent/
        dest: /opt/netguard-agent/
        mode: '0755'
    
    - name: Create virtual environment
      command: python3 -m venv /opt/netguard-agent/venv
      args:
        creates: /opt/netguard-agent/venv
    
    - name: Install Python dependencies
      pip:
        name:
          - scapy
          - requests
        virtualenv: /opt/netguard-agent/venv
    
    - name: Configure agent
      template:
        src: config.env.j2
        dest: /opt/netguard-agent/config.env
    
    - name: Install systemd service
      template:
        src: netguard-agent.service.j2
        dest: /etc/systemd/system/netguard-agent.service
    
    - name: Start and enable agent
      systemd:
        name: netguard-agent
        state: started
        enabled: yes
        daemon_reload: yes
```

```bash
# Déployer sur tous les serveurs
ansible-playbook -i inventory.ini deploy-agent.yml
```

## 🔒 Sécurité

### 1. HTTPS obligatoire

```bash
# Installer Certbot
sudo apt install certbot python3-certbot-nginx

# Obtenir un certificat
sudo certbot --nginx -d netguard.example.com
```

### 2. Authentification (à ajouter)

Pour la production, ajoutez une authentification JWT.

### 3. Restriction d'accès

```nginx
# Dans Nginx, limiter l'accès par IP
location / {
    allow 10.0.0.0/8;
    allow 192.168.0.0/16;
    deny all;
    
    proxy_pass http://localhost:8000;
}
```

### 4. Rate Limiting

```python
# Dans FastAPI
from slowapi import Limiter
from slowapi.util import get_remote_address

limiter = Limiter(key_func=get_remote_address)
app.state.limiter = limiter

@app.get("/api/alerts")
@limiter.limit("60/minute")
async def get_alerts():
    # ...
```

## 📊 Monitoring

### Logs

```bash
# Logs du serveur
tail -f /var/log/netguard/server.log

# Logs des agents
tail -f /opt/netguard-agent/agent.log

# Logs systemd
journalctl -u netguard -f
journalctl -u netguard-agent -f
```

### Métriques

Ajouter Prometheus pour le monitoring :

```python
# Installer prometheus-fastapi-instrumentator
pip install prometheus-fastapi-instrumentator

# Dans server/main.py
from prometheus_fastapi_instrumentator import Instrumentator

Instrumentator().instrument(app).expose(app)
```

## 🔄 Maintenance

### Sauvegarde

```bash
# Sauvegarder la base de données
cp netguard.db netguard.db.backup.$(date +%Y%m%d)

# Sauvegarde automatique quotidienne
cat > /etc/cron.daily/netguard-backup << 'EOF'
#!/bin/bash
cp /opt/netguard-pro/netguard.db /backup/netguard.db.$(date +%Y%m%d)
find /backup -name "netguard.db.*" -mtime +7 -delete
EOF

chmod +x /etc/cron.daily/netguard-backup
```

### Mise à jour

```bash
# 1. Arrêter les services
sudo systemctl stop netguard
sudo systemctl stop netguard-agent

# 2. Sauvegarder
cp netguard.db netguard.db.backup

# 3. Mettre à jour le code
git pull
pip install -r requirements.txt

# 4. Redémarrer
sudo systemctl start netguard
sudo systemctl start netguard-agent
```

## ✅ Checklist de déploiement

### Serveur Central
- [ ] Environnement virtuel créé
- [ ] Dépendances installées
- [ ] Configuration .env complétée
- [ ] Base de données initialisée
- [ ] Serveur FastAPI démarré
- [ ] Serveur Socket démarré
- [ ] SMTP configuré et testé
- [ ] Pare-feu configuré
- [ ] HTTPS activé (production)
- [ ] Service systemd créé
- [ ] Nginx configuré (production)
- [ ] Sauvegardes automatiques activées

### Agents
- [ ] Dépendances installées
- [ ] Agent testé manuellement
- [ ] Configuration validée
- [ ] Service systemd créé
- [ ] Agent enregistré dans le serveur
- [ ] Heartbeat fonctionnel
- [ ] Capture de paquets active
- [ ] Alertes remontées correctement

### Dashboard
- [ ] Accessible via navigateur
- [ ] Statistiques affichées
- [ ] Graphiques fonctionnels
- [ ] Alertes listées
- [ ] Trafic visible
- [ ] Configuration SMTP possible

## 🆘 Dépannage

Voir les guides spécifiques :
- [Dashboard Guide](./dashboard_guide.md)
- [Socket Server Guide](./socket_server_guide.md)
- [Notifications Guide](./notifications_guide.md)

## 📞 Support

En cas de problème, vérifiez dans l'ordre :
1. Logs du serveur
2. État des services (systemctl status)
3. Connexions réseau (netstat -tlnp)
4. Dashboard système (http://localhost:8000)
5. Santé de l'API (http://localhost:8000/api/system/health)
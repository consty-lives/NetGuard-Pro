# Guide du Serveur Socket Concurrent - NetGuard Pro

## Vue d'ensemble

Le serveur socket concurrent est le composant central de NetGuard Pro qui gère les connexions en temps réel avec tous les agents de supervision. Il utilise le protocole TCP et le multithreading Python pour supporter jusqu'à 10 agents simultanés par défaut (configurable).

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│                  Serveur Socket (TCP)                   │
├─────────────────────────────────────────────────────────┤
│                                                         │
│  ┌─────────────┐    ┌──────────────┐   ┌────────────┐ │
│  │   Thread    │    │   Thread     │   │   Thread   │ │
│  │ Acceptation │───▶│  Traitement  │──▶│ Monitoring │ │
│  └─────────────┘    └──────────────┘   └────────────┘ │
│         │                   │                  │        │
│         ▼                   ▼                  ▼        │
│  ┌─────────────────────────────────────────────────┐   │
│  │         File d'attente de messages            │   │
│  └─────────────────────────────────────────────────┘   │
│                          │                              │
└──────────────────────────┼──────────────────────────────┘
                           ▼
              ┌────────────────────────┐
              │  Service Base de       │
              │  Données (Async)       │
              └────────────────────────┘
                           │
                           ▼
              ┌────────────────────────┐
              │   SQLite/PostgreSQL    │
              └────────────────────────┘
```

## Fonctionnalités principales

### 1. Gestion des connexions concurrentes
- **Support de multiples agents** : Jusqu'à 10 connexions simultanées (configurable)
- **Thread par client** : Chaque agent a son propre thread de communication
- **Heartbeat monitoring** : Détection automatique des agents inactifs
- **Reconnexion automatique** : Support des déconnexions/reconnexions

### 2. Protocole de communication
- **Format** : JSON délimité par `\n` (newline)
- **Types de messages** :
  - `traffic` : Données de trafic réseau
  - `statistics` : Statistiques de capture
  - `alert` : Alertes de sécurité
  - `heartbeat` : Signal de vie

### 3. Traitement asynchrone
- **File d'attente** : Messages mis en queue pour traitement
- **Batch processing** : Optimisation de l'insertion en base de données
- **Non-bloquant** : La capture ne bloque jamais l'envoi

### 4. Monitoring et statistiques
- **Métriques en temps réel** : Connexions, messages, débit
- **Logs détaillés** : Traçabilité complète
- **Endpoints API** : Monitoring via REST

## Installation et démarrage

### Démarrage standalone

```bash
# Démarrage basique
python services/start_collector.py

# Avec options personnalisées
python services/start_collector.py \
    --host 0.0.0.0 \
    --port 9000 \
    --max-connections 20 \
    --timeout 300

# Mode debug
python services/start_collector.py --debug
```

### Intégration avec FastAPI

Le serveur socket démarre automatiquement avec FastAPI :

```bash
# Le serveur socket démarre avec l'API
uvicorn server.main:app --host 0.0.0.0 --port 8000
```

## Format des messages

### Message de trafic
```json
{
  "message_type": "traffic",
  "agent_id": 1,
  "timestamp": "2024-01-18T10:30:00.000Z",
  "source_ip": "192.168.1.100",
  "dest_ip": "10.0.0.50",
  "source_port": 54321,
  "dest_port": 80,
  "protocol": "TCP",
  "packet_size": 1024,
  "flags": "S"
}
```

### Message de statistiques
```json
{
  "message_type": "statistics",
  "agent_id": 1,
  "timestamp": "2024-01-18T10:30:00.000Z",
  "total_packets": 15420,
  "tcp_packets": 12000,
  "udp_packets": 2500,
  "icmp_packets": 920,
  "total_bytes": 18500000
}
```

### Message d'alerte
```json
{
  "message_type": "alert",
  "agent_id": 1,
  "alert_type": "port_scan",
  "severity": "high",
  "description": "Port scan détecté...",
  "source_ip": "192.168.1.200",
  "details": {
    "target_ip": "10.0.0.50",
    "unique_ports": 25
  }
}
```

### Message de heartbeat
```json
{
  "message_type": "heartbeat",
  "agent_id": 1,
  "timestamp": "2024-01-18T10:30:00.000Z"
}
```

## Endpoints API de monitoring

### Obtenir le statut
```http
GET /api/socket/status
```

**Réponse:**
```json
{
  "status": "running",
  "statistics": {
    "total_connections": 15,
    "active_connections": 5,
    "total_messages": 125420,
    "total_bytes": 45000000,
    "uptime_seconds": 3600,
    "messages_per_second": 34.8
  },
  "active_connections": 5,
  "connections": [...]
}
```

### Lister les connexions actives
```http
GET /api/socket/connections
```

**Réponse:**
```json
{
  "total": 5,
  "connections": [
    {
      "address": ["192.168.1.100", 54321],
      "agent_id": 1,
      "packets_received": 15420,
      "bytes_received": 18500000,
      "last_activity": "2024-01-18T10:30:00Z"
    }
  ]
}
```

### Diffuser un message
```http
POST /api/socket/broadcast
Content-Type: application/json

{
  "type": "command",
  "action": "increase_capture_rate"
}
```

## Tests

### Test de connexion unique
```bash
python tests/test_socket.py --test single
```

### Test de connexions multiples
```bash
python tests/test_socket.py --test multiple --agents 10 --duration 60
```

### Test de stress
```bash
python tests/test_socket.py --test stress --connections 50
```

### Test complet
```bash
python tests/test_socket.py --test all
```

## Configuration avancée

### Paramètres du serveur

| Paramètre | Défaut | Description |
|-----------|--------|-------------|
| `host` | 0.0.0.0 | Adresse d'écoute |
| `port` | 9000 | Port d'écoute |
| `max_connections` | 10 | Connexions max simultanées |
| `buffer_size` | 4096 | Taille du buffer (bytes) |
| `timeout` | 300 | Timeout d'inactivité (s) |

### Paramètres de la base de données

| Paramètre | Défaut | Description |
|-----------|--------|-------------|
| `batch_size` | 100 | Taille des batchs d'insertion |
| `flush_interval` | 5 | Intervalle de flush (s) |

## Dépannage

### Problème : "Address already in use"
```bash
# Vérifier si le port est utilisé
netstat -tuln | grep 9000

# Tuer le processus
kill -9 <PID>
```

### Problème : Connexions refusées
- Vérifier que le serveur est démarré
- Vérifier les règles de firewall
- Vérifier que l'adresse/port est correcte

### Problème : Messages perdus
- Augmenter `buffer_size`
- Augmenter `batch_size`
- Vérifier les logs pour les erreurs DB

## Bonnes pratiques

1. **Monitoring régulier** : Surveillez les métriques
2. **Logs rotatifs** : Configurez la rotation des logs
3. **Backup de la DB** : Sauvegardez régulièrement
4. **Capacité** : Dimensionnez selon le nombre d'agents
5. **Sécurité** : Limitez l'accès au port socket

## Performance

### Métriques typiques
- **Débit** : ~1000-5000 messages/seconde
- **Latence** : <10ms par message
- **Mémoire** : ~50-100MB pour 10 agents
- **CPU** : <5% en charge normale

### Optimisations
- Batch processing pour la DB
- Thread pool pour le traitement
- Compression optionnelle des messages
- Cache pour les requêtes fréquentes

## Sécurité

### Recommandations
- Utiliser TLS/SSL pour les connexions (TODO)
- Authentifier les agents (TODO)
- Limiter les connexions par IP
- Monitorer les tentatives de connexion
- Valider tous les messages entrants

## Évolutions futures

- [ ] Support TLS/SSL
- [ ] Authentification par token
- [ ] Compression des messages
- [ ] Support WebSocket
- [ ] Clustering multi-serveurs
- [ ] Load balancing
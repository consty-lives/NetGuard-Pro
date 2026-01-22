# Guide du Dashboard Web - NetGuard Pro

## Vue d'ensemble

Le dashboard web est l'interface principale de NetGuard Pro. Il offre une vue en temps réel de l'état du système, des agents, des alertes et du trafic réseau.

## 🎨 Accès au Dashboard

### Démarrage du serveur

```bash
# Démarrer le serveur FastAPI
uvicorn server.main:app --host 0.0.0.0 --port 8000

# Ou avec reload pour le développement
uvicorn server.main:app --reload
```

### Accès à l'interface

Ouvrez votre navigateur et accédez à :
```
http://localhost:8000
```

## 📊 Sections du Dashboard

### 1. Dashboard (Page d'accueil)

**Vue d'ensemble du système avec :**

#### Cartes de statistiques
- **Agents actifs** : Nombre d'agents connectés et actifs
- **Alertes non résolues** : Alertes nécessitant une attention
- **Paquets (24h)** : Volume de trafic capturé
- **Connexions socket** : Connexions actives au serveur

#### Graphiques
- **Alertes récentes** : Timeline des alertes sur 24h
- **Trafic par protocole** : Distribution TCP/UDP/ICMP

#### Tableau des alertes récentes
Affiche les 5 dernières alertes avec :
- Badge de sévérité (Critical, High, Medium, Low)
- Type d'alerte
- Timestamp
- Agent source
- IP source
- Description

#### Actualisation automatique
- Données rafraîchies toutes les 5 secondes
- Bouton manuel d'actualisation disponible

### 2. Agents de Supervision

**Gestion des agents déployés**

#### Tableau des agents
- ID unique
- Nom de l'agent
- Adresse IP
- Statut (Actif/Inactif)
- Dernier heartbeat
- Actions (voir détails)

#### Fonctionnalités
- ✅ Vue de tous les agents
- ✅ Statut en temps réel
- ✅ Bouton pour enregistrer un nouvel agent
- ⏳ Détails de l'agent (à venir)

### 3. Alertes de Sécurité

**Gestion des alertes**

#### Filtres disponibles
- **Sévérité** : Critical, High, Medium, Low
- **État** : Non résolues, Toutes, Résolues

#### Informations par alerte
- Badge de sévérité avec code couleur
- Type d'alerte formaté
- Timestamp précis
- Agent source
- IP source impliquée
- Description détaillée
- Bouton "Résoudre" (si non résolue)

#### Code couleur des sévérités
- 🚨 **Critical** : Rouge (bordure gauche rouge)
- ⚠️ **High** : Orange (bordure gauche orange)
- ⚡ **Medium** : Jaune (bordure gauche jaune)
- ℹ️ **Low** : Bleu (bordure gauche bleue)

### 4. Analyse du Trafic

**Visualisation du trafic réseau**

#### Tableau de trafic
Colonnes :
- Timestamp
- Agent
- IP Source
- IP Destination
- Protocole (badge coloré)
- Port Destination
- Taille du paquet

#### Fonctionnalités
- 🔍 Recherche par IP ou port
- 🎯 Filtre par protocole (TCP, UDP, ICMP)
- 📥 Export des données (à venir)
- 📄 Pagination (100 entrées par page)

### 5. Paramètres

**Configuration du système**

#### Notifications Email
Configuration SMTP :
- Serveur SMTP (ex: smtp.gmail.com)
- Port (587, 465, etc.)
- Email expéditeur
- Mot de passe d'application
- Liste des destinataires
- Bouton "Enregistrer"
- Bouton "Envoyer un test"

#### Seuils de Détection
- **Port Scan** : Nombre de ports (défaut: 10)
- **SYN Flood** : Nombre de paquets (défaut: 100)
- **Fenêtre temporelle** : Secondes (défaut: 60)

#### Informations Système
- Version de NetGuard Pro
- Statut du serveur socket
- Statut de la base de données
- Uptime du système
- Bouton "Vérifier l'état"

## 🎯 Fonctionnalités Principales

### Navigation
- **Sidebar persistante** avec icônes
- **Navigation fluide** entre sections
- **Badge de notification** sur les alertes
- **Indicateur de statut** en temps réel

### Responsive Design
- ✅ Desktop (1920px+)
- ✅ Laptop (1024px+)
- ✅ Tablet (768px+)
- ✅ Mobile (adaptatif)

### Thème
- Design moderne avec dégradés
- Couleurs cohérentes
- Animations subtiles
- Cards avec ombres douces
- Effets hover interactifs

### Notifications Toast
Système de notifications en haut à droite :
- ✅ **Success** : Bordure verte
- ❌ **Error** : Bordure rouge
- ℹ️ **Info** : Bordure bleue
- Disparition automatique après 3s

## 🔧 Utilisation

### Consulter les alertes

1. Cliquer sur "Alertes" dans la sidebar
2. Utiliser les filtres pour affiner
3. Cliquer sur "Résoudre" pour marquer une alerte comme résolue

### Surveiller les agents

1. Aller dans "Agents"
2. Vérifier le statut (Actif/Inactif)
3. Consulter le dernier heartbeat
4. Cliquer sur l'icône œil pour les détails

### Analyser le trafic

1. Accéder à "Analyse du trafic"
2. Utiliser la barre de recherche pour filtrer
3. Sélectionner un protocole spécifique
4. Exporter les données si nécessaire

### Configurer les notifications

1. Aller dans "Paramètres"
2. Remplir la configuration SMTP
3. Cliquer sur "Enregistrer"
4. Tester avec "Envoyer un test"

## 🎨 Personnalisation

### Modifier les couleurs

Éditez les variables CSS dans `dashboard.css` :

```css
:root {
    --primary-color: #3b82f6;
    --secondary-color: #8b5cf6;
    --success-color: #10b981;
    --warning-color: #f59e0b;
    --danger-color: #ef4444;
    /* ... */
}
```

### Ajouter une section

1. Créer la section HTML dans `dashboard.html`
2. Ajouter un lien dans la sidebar
3. Créer la fonction de chargement dans `dashboard.js`
4. Ajouter le style dans `dashboard.css`

### Modifier l'intervalle de rafraîchissement

Dans `dashboard.js` :

```javascript
const REFRESH_INTERVAL = 5000; // Changer la valeur (en ms)
```

## 📱 Raccourcis Clavier (à venir)

| Touche | Action |
|--------|--------|
| `D` | Dashboard |
| `A` | Agents |
| `L` | Alertes (aLerts) |
| `T` | Trafic |
| `S` | Paramètres (Settings) |
| `R` | Actualiser |

## 🐛 Dépannage

### Dashboard ne charge pas

```bash
# Vérifier que le serveur est démarré
curl http://localhost:8000/api/health

# Vérifier les logs
tail -f netguard.log
```

### Données ne s'affichent pas

1. Vérifier la console du navigateur (F12)
2. Vérifier que l'API répond : `curl http://localhost:8000/api/agents`
3. Vérifier que des agents sont enregistrés

### Graphiques vides

- S'assurer que Chart.js est chargé
- Vérifier la console pour les erreurs JavaScript
- Vérifier qu'il y a des données dans la base

### Erreur CORS

Ajouter dans `server/main.py` :

```python
from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
```

## 🚀 Optimisations

### Performance

1. **Mise en cache** : Les données sont mises en cache côté client
2. **Pagination** : Le trafic est paginé (100 par page)
3. **Lazy loading** : Les sections chargent uniquement quand affichées
4. **Debouncing** : Les recherches sont optimisées

### Sécurité

- ⚠️ **Pas d'authentification** dans cette version
- ⚠️ **Pas de gestion des rôles**
- ✅ Validation des données côté serveur
- ✅ Échappement HTML automatique

**Pour la production, ajoutez :**
- Authentification JWT
- HTTPS obligatoire
- Rate limiting
- Audit logging

## 📊 Métriques et Analytics

Le dashboard collecte automatiquement :
- Nombre de pages vues
- Temps passé par section
- Actions utilisateur
- Erreurs JavaScript

*Note : Analytics désactivées par défaut*

## 🔮 Améliorations Futures

### Fonctionnalités prévues
- [ ] Authentification utilisateur
- [ ] Thème sombre/clair
- [ ] Export PDF des rapports
- [ ] Graphiques avancés (Grafana-like)
- [ ] WebSocket pour temps réel
- [ ] Recherche globale
- [ ] Favoris/bookmarks
- [ ] Multi-langue
- [ ] Mobile app

### Intégrations
- [ ] Slack notifications
- [ ] Discord webhooks
- [ ] PagerDuty
- [ ] Jira tickets automatiques

## 📞 Support

Pour toute question sur le dashboard :

1. Consultez les logs : `tail -f netguard.log`
2. Vérifiez l'API : `/api/system/health`
3. Consultez la console du navigateur (F12)
4. Testez avec curl les endpoints API

## 🎓 Bonnes Pratiques

1. **Actualiser régulièrement** pour avoir les dernières données
2. **Résoudre les alertes** dès qu'elles sont traitées
3. **Surveiller les agents** pour détecter les déconnexions
4. **Exporter les données** régulièrement pour archivage
5. **Configurer les notifications** dès le déploiement

## 📚 Références

- [Chart.js Documentation](https://www.chartjs.org/docs/latest/)
- [Font Awesome Icons](https://fontawesome.com/icons)
- [FastAPI Documentation](https://fastapi.tiangolo.com/)
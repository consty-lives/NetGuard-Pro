// Configuration
const API_BASE_URL = '/api';
const REFRESH_INTERVAL = 5000; // 5 secondes

// Variables globales
let alertsChart = null;
let protocolChart = null;
let refreshTimer = null;

// Initialisation
document.addEventListener('DOMContentLoaded', () => {
    console.log('Dashboard NetGuard Pro initialisé');
    initCharts();
    loadDashboardData();
    startAutoRefresh();
});

// Navigation entre sections
function showSection(sectionName) {
    // Cacher toutes les sections
    document.querySelectorAll('.content-section').forEach(section => {
        section.classList.remove('active');
    });
    
    // Retirer l'état actif de tous les liens
    document.querySelectorAll('.nav-item').forEach(item => {
        item.classList.remove('active');
    });
    
    // Afficher la section demandée
    const section = document.getElementById(`${sectionName}-section`);
    if (section) {
        section.classList.add('active');
    }
    
    // Activer le lien de navigation
    const navItem = document.querySelector(`[onclick="showSection('${sectionName}')"]`);
    if (navItem) {
        navItem.classList.add('active');
    }
    
    // Mettre à jour le titre
    const titles = {
        'dashboard': 'Dashboard',
        'agents': 'Agents de supervision',
        'alerts': 'Alertes de sécurité',
        'traffic': 'Analyse du trafic',
        'settings': 'Paramètres'
    };
    
    document.getElementById('page-title').textContent = titles[sectionName] || 'Dashboard';
    
    // Charger les données de la section
    switch(sectionName) {
        case 'agents':
            loadAgents();
            break;
        case 'alerts':
            loadAlerts();
            break;
        case 'traffic':
            loadTraffic();
            break;
        case 'settings':
            loadSettings();
            break;
    }
}

// Initialisation des graphiques
function initCharts() {
    // Graphique des alertes
    const alertsCtx = document.getElementById('alerts-chart');
    if (alertsCtx) {
        alertsChart = new Chart(alertsCtx, {
            type: 'line',
            data: {
                labels: [],
                datasets: [{
                    label: 'Alertes',
                    data: [],
                    borderColor: '#ef4444',
                    backgroundColor: 'rgba(239, 68, 68, 0.1)',
                    tension: 0.4
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        display: false
                    }
                },
                scales: {
                    y: {
                        beginAtZero: true
                    }
                }
            }
        });
    }
    
    // Graphique des protocoles
    const protocolCtx = document.getElementById('protocol-chart');
    if (protocolCtx) {
        protocolChart = new Chart(protocolCtx, {
            type: 'doughnut',
            data: {
                labels: ['TCP', 'UDP', 'ICMP'],
                datasets: [{
                    data: [0, 0, 0],
                    backgroundColor: ['#3b82f6', '#10b981', '#f59e0b']
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        position: 'bottom'
                    }
                }
            }
        });
    }
}

// Charger les données du dashboard
async function loadDashboardData() {
    try {
        // Charger les statistiques
        await Promise.all([
            loadStats(),
            loadRecentAlerts(),
            loadChartData()
        ]);
    } catch (error) {
        console.error('Erreur lors du chargement du dashboard:', error);
        showNotification('Erreur de chargement des données', 'error');
    }
}

// Charger les statistiques
async function loadStats() {
    try {
        // Agents actifs
        const agentsRes = await fetch(`${API_BASE_URL}/agents`);
        const agentsData = await agentsRes.json();
        document.getElementById('stat-agents').textContent = agentsData.total || 0;
        
        // Alertes non résolues
        const alertsRes = await fetch(`${API_BASE_URL}/alerts?resolved=false`);
        const alertsData = await alertsRes.json();
        const unresolvedCount = alertsData.total || 0;
        document.getElementById('stat-alerts').textContent = unresolvedCount;
        document.getElementById('unresolved-count').textContent = unresolvedCount;
        
        // Trafic récent
        const trafficRes = await fetch(`${API_BASE_URL}/traffic/recent?limit=100`);
        const trafficData = await trafficRes.json();
        document.getElementById('stat-traffic').textContent = formatNumber(trafficData.total || 0);
        
        // Connexions socket
        const socketRes = await fetch(`${API_BASE_URL}/socket/connections`);
        const socketData = await socketRes.json();
        document.getElementById('stat-connections').textContent = socketData.total || 0;
        
    } catch (error) {
        console.error('Erreur lors du chargement des stats:', error);
    }
}

// Charger les alertes récentes pour le dashboard
async function loadRecentAlerts() {
    try {
        const response = await fetch(`${API_BASE_URL}/alerts?resolved=false&limit=5`);
        const data = await response.json();
        
        const container = document.getElementById('recent-alerts-container');
        
        if (!data.alerts || data.alerts.length === 0) {
            container.innerHTML = '<p class="loading">Aucune alerte récente</p>';
            return;
        }
        
        container.innerHTML = data.alerts.map(alert => `
            <div class="alert-card ${alert.severity}">
                <div class="alert-header">
                    <div class="alert-title">
                        <span class="severity-badge severity-${alert.severity}">${alert.severity}</span>
                        <h4>${formatAlertType(alert.type)}</h4>
                    </div>
                </div>
                <div class="alert-meta">
                    <span><i class="fas fa-clock"></i> ${formatDate(alert.timestamp)}</span>
                    <span><i class="fas fa-robot"></i> Agent ${alert.agent_id}</span>
                    <span><i class="fas fa-network-wired"></i> ${alert.source_ip}</span>
                </div>
                <div class="alert-description">
                    ${alert.description}
                </div>
            </div>
        `).join('');
        
    } catch (error) {
        console.error('Erreur lors du chargement des alertes récentes:', error);
    }
}

// Charger les données des graphiques
async function loadChartData() {
    try {
        // Données pour le graphique des alertes (dernières 24h)
        const alertsRes = await fetch(`${API_BASE_URL}/alerts`);
        const alertsData = await alertsRes.json();
        
        // Simuler des données par heure (à améliorer avec de vraies données)
        const hours = Array.from({length: 24}, (_, i) => `${i}h`);
        const alertCounts = Array(24).fill(0);
        
        if (alertsChart) {
            alertsChart.data.labels = hours;
            alertsChart.data.datasets[0].data = alertCounts;
            alertsChart.update();
        }
        
        // Données pour le graphique des protocoles
        const trafficRes = await fetch(`${API_BASE_URL}/traffic/recent?limit=1000`);
        const trafficData = await trafficRes.json();
        
        let tcpCount = 0, udpCount = 0, icmpCount = 0;
        
        if (trafficData.traffic) {
            trafficData.traffic.forEach(packet => {
                if (packet.protocol === 'TCP') tcpCount++;
                else if (packet.protocol === 'UDP') udpCount++;
                else if (packet.protocol === 'ICMP') icmpCount++;
            });
        }
        
        if (protocolChart) {
            protocolChart.data.datasets[0].data = [tcpCount, udpCount, icmpCount];
            protocolChart.update();
        }
        
    } catch (error) {
        console.error('Erreur lors du chargement des graphiques:', error);
    }
}

// Charger les agents
async function loadAgents() {
    try {
        const response = await fetch(`${API_BASE_URL}/agents`);
        const data = await response.json();
        
        const tbody = document.getElementById('agents-table-body');
        
        if (!data.agents || data.agents.length === 0) {
            tbody.innerHTML = '<tr><td colspan="6" class="loading">Aucun agent enregistré</td></tr>';
            return;
        }
        
        tbody.innerHTML = data.agents.map(agent => `
            <tr>
                <td>${agent.id}</td>
                <td><strong>${agent.name}</strong></td>
                <td><code>${agent.ip_address}</code></td>
                <td>
                    <span class="status-badge status-${agent.status}">
                        ${agent.status === 'active' ? 'Actif' : 'Inactif'}
                    </span>
                </td>
                <td>${agent.last_heartbeat ? formatDate(agent.last_heartbeat) : 'Jamais'}</td>
                <td>
                    <button class="btn-icon" onclick="viewAgentDetails(${agent.id})" title="Détails">
                        <i class="fas fa-eye"></i>
                    </button>
                </td>
            </tr>
        `).join('');
        
    } catch (error) {
        console.error('Erreur lors du chargement des agents:', error);
        showNotification('Erreur de chargement des agents', 'error');
    }
}

// Charger les alertes
async function loadAlerts() {
    try {
        const resolvedFilter = document.getElementById('resolved-filter')?.value || 'false';
        const severityFilter = document.getElementById('severity-filter')?.value || '';
        
        let url = `${API_BASE_URL}/alerts?resolved=${resolvedFilter}`;
        if (severityFilter) {
            url += `&severity=${severityFilter}`;
        }
        
        const response = await fetch(url);
        const data = await response.json();
        
        const container = document.getElementById('alerts-container');
        
        if (!data.alerts || data.alerts.length === 0) {
            container.innerHTML = '<p class="loading">Aucune alerte trouvée</p>';
            return;
        }
        
        container.innerHTML = data.alerts.map(alert => `
            <div class="alert-card ${alert.severity}">
                <div class="alert-header">
                    <div class="alert-title">
                        <span class="severity-badge severity-${alert.severity}">${alert.severity}</span>
                        <h4>${formatAlertType(alert.type)}</h4>
                    </div>
                    <div class="alert-actions">
                        ${!alert.resolved ? `
                            <button class="btn-secondary" onclick="resolveAlert(${alert.id})">
                                <i class="fas fa-check"></i> Résoudre
                            </button>
                        ` : ''}
                    </div>
                </div>
                <div class="alert-meta">
                    <span><i class="fas fa-clock"></i> ${formatDate(alert.timestamp)}</span>
                    <span><i class="fas fa-robot"></i> Agent ${alert.agent_id}</span>
                    <span><i class="fas fa-network-wired"></i> ${alert.source_ip}</span>
                </div>
                <div class="alert-description">
                    ${alert.description}
                </div>
            </div>
        `).join('');
        
    } catch (error) {
        console.error('Erreur lors du chargement des alertes:', error);
        showNotification('Erreur de chargement des alertes', 'error');
    }
}

// Charger le trafic
async function loadTraffic() {
    try {
        const response = await fetch(`${API_BASE_URL}/traffic/recent?limit=100`);
        const data = await response.json();
        
        const tbody = document.getElementById('traffic-table-body');
        
        if (!data.traffic || data.traffic.length === 0) {
            tbody.innerHTML = '<tr><td colspan="7" class="loading">Aucun trafic enregistré</td></tr>';
            return;
        }
        
        tbody.innerHTML = data.traffic.map(packet => `
            <tr>
                <td>${formatDate(packet.timestamp)}</td>
                <td>Agent ${packet.agent_id}</td>
                <td><code>${packet.source_ip}</code></td>
                <td><code>${packet.dest_ip}</code></td>
                <td><span class="severity-badge severity-low">${packet.protocol}</span></td>
                <td>${packet.dest_port || '-'}</td>
                <td>${formatBytes(packet.packet_size || 0)}</td>
            </tr>
        `).join('');
        
    } catch (error) {
        console.error('Erreur lors du chargement du trafic:', error);
        showNotification('Erreur de chargement du trafic', 'error');
    }
}

// Charger les paramètres
async function loadSettings() {
    try {
        // Charger le statut des notifications
        const notifRes = await fetch(`${API_BASE_URL}/notifications/status`);
        const notifData = await notifRes.json();
        
        if (notifData.configured) {
            document.getElementById('smtp-host').value = notifData.smtp_host || '';
            document.getElementById('smtp-port').value = notifData.smtp_port || '';
            document.getElementById('smtp-email').value = notifData.from_email || '';
            document.getElementById('smtp-recipients').value = notifData.default_recipients?.join(', ') || '';
        }
        
        // Charger l'état du système
        await checkSystemHealth();
        
    } catch (error) {
        console.error('Erreur lors du chargement des paramètres:', error);
    }
}

// Sauvegarder les paramètres de notification
async function saveNotificationSettings() {
    try {
        const email = document.getElementById('smtp-email').value;
        const password = document.getElementById('smtp-password').value;
        const recipients = document.getElementById('smtp-recipients').value
            .split(',')
            .map(e => e.trim())
            .filter(e => e);
        
        if (!email || !password || recipients.length === 0) {
            showNotification('Veuillez remplir tous les champs', 'error');
            return;
        }
        
        const response = await fetch(`${API_BASE_URL}/notifications/configure/gmail`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                email,
                app_password: password,
                default_recipients: recipients
            })
        });
        
        if (response.ok) {
            showNotification('Configuration enregistrée avec succès', 'success');
        } else {
            throw new Error('Erreur de configuration');
        }
        
    } catch (error) {
        console.error('Erreur lors de l\'enregistrement:', error);
        showNotification('Erreur lors de l\'enregistrement', 'error');
    }
}

// Tester les notifications
async function testNotifications() {
    try {
        showNotification('Envoi de l\'email de test...', 'info');
        
        const response = await fetch(`${API_BASE_URL}/notifications/test`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({})
        });
        
        if (response.ok) {
            showNotification('Email de test envoyé ! Vérifiez votre boîte de réception.', 'success');
        } else {
            throw new Error('Erreur d\'envoi');
        }
        
    } catch (error) {
        console.error('Erreur lors du test:', error);
        showNotification('Erreur lors de l\'envoi du test', 'error');
    }
}

// Vérifier l'état du système
async function checkSystemHealth() {
    try {
        const response = await fetch(`${API_BASE_URL}/system/health`);
        const data = await response.json();
        
        document.getElementById('socket-status').textContent = 
            data.components?.socket_server || 'Inconnu';
        document.getElementById('db-status').textContent = 
            data.components?.database || 'Inconnu';
        
        // Mettre à jour l'indicateur de statut
        const statusDot = document.getElementById('system-status');
        const statusText = document.getElementById('status-text');
        
        if (data.status === 'healthy') {
            statusDot.style.background = '#10b981';
            statusText.textContent = 'Système actif';
        } else {
            statusDot.style.background = '#ef4444';
            statusText.textContent = 'Système dégradé';
        }
        
    } catch (error) {
        console.error('Erreur lors de la vérification:', error);
    }
}

// Actualiser les données
function refreshData() {
    const currentSection = document.querySelector('.content-section.active');
    if (currentSection) {
        const sectionId = currentSection.id.replace('-section', '');
        
        if (sectionId === 'dashboard') {
            loadDashboardData();
        } else {
            showSection(sectionId);
        }
    }
    
    showNotification('Données actualisées', 'success');
}

// Démarrer le rafraîchissement automatique
function startAutoRefresh() {
    if (refreshTimer) {
        clearInterval(refreshTimer);
    }
    
    refreshTimer = setInterval(() => {
        const currentSection = document.querySelector('.content-section.active');
        if (currentSection?.id === 'dashboard-section') {
            loadStats();
        }
    }, REFRESH_INTERVAL);
}

// Utilitaires de formatage
function formatDate(dateString) {
    if (!dateString) return '-';
    const date = new Date(dateString);
    return date.toLocaleString('fr-FR');
}

function formatNumber(num) {
    return new Intl.NumberFormat('fr-FR').format(num);
}

function formatBytes(bytes) {
    if (bytes === 0) return '0 B';
    const k = 1024;
    const sizes = ['B', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return Math.round((bytes / Math.pow(k, i)) * 100) / 100 + ' ' + sizes[i];
}

function formatAlertType(type) {
    const types = {
        'port_scan': 'Scan de ports',
        'syn_flood': 'Attaque SYN Flood',
        'abnormal_traffic': 'Trafic anormal'
    };
    return types[type] || type;
}

// Notifications toast
function showNotification(message, type = 'info') {
    // Créer l'élément de notification
    const notification = document.createElement('div');
    notification.className = `notification notification-${type}`;
    notification.innerHTML = `
        <i class="fas fa-${type === 'success' ? 'check-circle' : type === 'error' ? 'exclamation-circle' : 'info-circle'}"></i>
        <span>${message}</span>
    `;
    
    // Ajouter les styles si nécessaire
    if (!document.getElementById('notification-styles')) {
        const style = document.createElement('style');
        style.id = 'notification-styles';
        style.textContent = `
            .notification {
                position: fixed;
                top: 80px;
                right: 20px;
                padding: 1rem 1.5rem;
                background: white;
                border-radius: 8px;
                box-shadow: 0 4px 12px rgba(0,0,0,0.15);
                display: flex;
                align-items: center;
                gap: 0.75rem;
                z-index: 10000;
                animation: slideIn 0.3s ease;
            }
            @keyframes slideIn {
                from { transform: translateX(400px); opacity: 0; }
                to { transform: translateX(0); opacity: 1; }
            }
            .notification-success { border-left: 4px solid #10b981; }
            .notification-error { border-left: 4px solid #ef4444; }
            .notification-info { border-left: 4px solid #3b82f6; }
        `;
        document.head.appendChild(style);
    }
    
    document.body.appendChild(notification);
    
    // Supprimer après 3 secondes
    setTimeout(() => {
        notification.remove();
    }, 3000);
}

// Fonctions placeholder pour les boutons
function toggleNotifications() {
    showNotification('Fonction en développement', 'info');
}

function openRegisterAgentModal() {
    showNotification('Modal d\'enregistrement d\'agent', 'info');
}

function viewAgentDetails(id) {
    showNotification(`Détails de l'agent ${id}`, 'info');
}

function resolveAlert(id) {
    showNotification(`Alerte ${id} résolue`, 'success');
    setTimeout(() => loadAlerts(), 1000);
}

function filterAlerts() {
    loadAlerts();
}

function filterTraffic() {
    loadTraffic();
}

function exportTraffic() {
    showNotification('Export en cours...', 'info');
}

function saveDetectionSettings() {
    showNotification('Seuils de détection enregistrés', 'success');
}
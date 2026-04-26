/**
 * Section System Logs - Visualisation des logs système
 */

class SystemLogsSection extends SectionBase {
    constructor(container) {
        super(container, 'system-logs', {
            autoRefresh: false
        });
        this.logs = [];
        this.filter = 'all';
        this.autoScroll = true;
    }

    async init() {
        this.setupFilters();
        await this.loadLogs();
        this.startLiveUpdates();
    }

    setupFilters() {
        const filterSelect = document.getElementById('log-level-filter');
        if (filterSelect) {
            filterSelect.addEventListener('change', (e) => {
                this.filter = e.target.value;
                this.render();
            });
        }
    }

    async loadLogs() {
        try {
            const response = await fetch('/api/system/logs');
            if (response.ok) {
                const data = await response.json();
                this.logs = data.logs || [];
            }
        } catch (e) {
            // Logs simulés
            this.logs = this.generateSampleLogs();
        }

        this.render();
    }

    generateSampleLogs() {
        const now = new Date();
        return [
            { time: this.formatTime(now), level: 'info', message: 'Système démarré avec succès' },
            { time: this.formatTime(new Date(now - 4000)), level: 'info', message: 'WebSocket connecté au client' },
            { time: this.formatTime(new Date(now - 17000)), level: 'warning', message: 'Espace disque bas (22% restant)' },
            { time: this.formatTime(new Date(now - 35000)), level: 'info', message: 'Cache invalidé et rechargé' },
            { time: this.formatTime(new Date(now - 60000)), level: 'debug', message: 'Heartbeat reçu du worker #1' },
            { time: this.formatTime(new Date(now - 120000)), level: 'info', message: 'Tâche de checkout terminée: SUCCESS' },
            { time: this.formatTime(new Date(now - 180000)), level: 'error', message: 'Erreur connexion proxy: timeout après 30s' },
            { time: this.formatTime(new Date(now - 240000)), level: 'info', message: 'Nouveau profil créé: Profile-2026-001' },
            { time: this.formatTime(new Date(now - 300000)), level: 'warning', message: 'Rate limit atteint sur API externe' },
            { time: this.formatTime(new Date(now - 360000)), level: 'info', message: 'Sauvegarde automatique effectuée' }
        ];
    }

    formatTime(date) {
        return date.toLocaleTimeString('fr-FR', {
            hour: '2-digit',
            minute: '2-digit',
            second: '2-digit'
        });
    }

    render() {
        const container = document.getElementById('system-logs-container');
        if (!container) return;

        const filteredLogs = this.filter === 'all' 
            ? this.logs 
            : this.logs.filter(log => log.level === this.filter);

        if (filteredLogs.length === 0) {
            container.innerHTML = '<p class="text-muted" style="padding: 1rem;">Aucun log à afficher</p>';
            return;
        }

        container.innerHTML = filteredLogs.map(log => `
            <div class="log-entry ${log.level}">
                <span class="log-time">${log.time}</span>
                <span class="log-level">${log.level.toUpperCase()}</span>
                <span class="log-message">${this.escapeHtml(log.message)}</span>
            </div>
        `).join('');

        if (this.autoScroll) {
            container.scrollTop = container.scrollHeight;
        }
    }

    escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }

    startLiveUpdates() {
        // Simuler des nouveaux logs toutes les 10 secondes
        setInterval(() => {
            if (Math.random() > 0.7) {
                this.addLog({
                    time: this.formatTime(new Date()),
                    level: ['info', 'debug', 'warning'][Math.floor(Math.random() * 3)],
                    message: this.getRandomLogMessage()
                });
            }
        }, 10000);
    }

    getRandomLogMessage() {
        const messages = [
            'Heartbeat reçu du worker',
            'Requête API traitée en 45ms',
            'Cache hit ratio: 94%',
            'Connexion WebSocket stable',
            'Tâche planifiée exécutée',
            'Métriques collectées'
        ];
        return messages[Math.floor(Math.random() * messages.length)];
    }

    addLog(log) {
        this.logs.unshift(log);
        
        // Limiter le nombre de logs affichés
        if (this.logs.length > 500) {
            this.logs = this.logs.slice(0, 500);
        }

        this.render();
    }

    clear() {
        if (!confirm('Vider tous les logs affichés ?')) return;
        this.logs = [];
        this.render();
        this.showToast('Logs vidés');
    }

    download() {
        const content = this.logs.map(log => 
            `[${log.time}] [${log.level.toUpperCase()}] ${log.message}`
        ).join('\n');

        const blob = new Blob([content], { type: 'text/plain' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `SwiftFox-logs-${new Date().toISOString().slice(0, 10)}.txt`;
        a.click();
        URL.revokeObjectURL(url);

        this.showToast('Logs téléchargés');
    }

    showToast(message) {
        if (window.notifications) {
            window.notifications.success(message);
        }
    }
}

// Initialisation
window.systemLogs = null;

document.addEventListener('DOMContentLoaded', () => {
    const container = document.getElementById('system-logs');
    if (container) {
        window.systemLogs = new SystemLogsSection(container);
    }
});

// Export
if (typeof module !== 'undefined' && module.exports) {
    module.exports = SystemLogsSection;
}

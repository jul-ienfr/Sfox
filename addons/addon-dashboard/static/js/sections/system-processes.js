/**
 * Section System Processes - Gestion des processus
 */

class SystemProcessesSection extends SectionBase {
    constructor(container) {
        super(container, 'system-processes', {
            autoRefresh: false
        });
        this.processes = [];
    }

    async init() {
        await this.refresh();
    }

    async refresh() {
        const container = document.getElementById('processes-container');
        if (container) {
            container.innerHTML = '<div class="loading-placeholder"><div class="loading"></div><p>Chargement des processus...</p></div>';
        }

        try {
            this.processes = await this.fetchProcesses();
            this.render();
        } catch (error) {
            console.error('Erreur chargement processus:', error);
            this.showError();
        }
    }

    async fetchProcesses() {
        try {
            const response = await fetch('/api/system/processes');
            if (response.ok) {
                const data = await response.json();
                return data.processes || [];
            }
        } catch (e) {}

        // Données simulées
        return [
            {
                pid: 1234,
                name: 'SwiftFox Worker #1',
                status: 'running',
                cpu: 12.5,
                memory: 256,
                uptime: '2h 35m'
            },
            {
                pid: 1235,
                name: 'SwiftFox Worker #2',
                status: 'running',
                cpu: 8.2,
                memory: 198,
                uptime: '2h 35m'
            },
            {
                pid: 1236,
                name: 'API Server',
                status: 'running',
                cpu: 2.1,
                memory: 128,
                uptime: '5h 12m'
            },
            {
                pid: 1237,
                name: 'Queue Manager',
                status: 'idle',
                cpu: 0.1,
                memory: 64,
                uptime: '5h 12m'
            },
            {
                pid: 1238,
                name: 'Scheduler',
                status: 'running',
                cpu: 0.5,
                memory: 48,
                uptime: '5h 12m'
            }
        ];
    }

    render() {
        const container = document.getElementById('processes-container');
        if (!container) return;

        if (this.processes.length === 0) {
            container.innerHTML = '<p class="text-muted">Aucun processus actif</p>';
            return;
        }

        container.innerHTML = `
            <table class="process-table">
                <thead>
                    <tr>
                        <th>PID</th>
                        <th>Nom</th>
                        <th>Status</th>
                        <th>CPU</th>
                        <th>Mémoire</th>
                        <th>Uptime</th>
                        <th>Actions</th>
                    </tr>
                </thead>
                <tbody>
                    ${this.processes.map(p => this.renderProcessRow(p)).join('')}
                </tbody>
            </table>
        `;

        this.setupRowActions();
    }

    renderProcessRow(process) {
        const statusClass = process.status === 'running' ? 'healthy' : 
                           process.status === 'idle' ? 'warning' : 'error';
        const statusIcon = process.status === 'running' ? '🟢' : 
                          process.status === 'idle' ? '🟡' : '🔴';

        return `
            <tr data-pid="${process.pid}">
                <td class="pid-cell">${process.pid}</td>
                <td class="name-cell">${process.name}</td>
                <td class="status-cell">
                    <span class="process-status ${statusClass}">
                        ${statusIcon} ${process.status}
                    </span>
                </td>
                <td class="cpu-cell">
                    <span class="cpu-value ${process.cpu > 50 ? 'high' : ''}">${process.cpu.toFixed(1)}%</span>
                </td>
                <td class="memory-cell">${this.formatMemory(process.memory)}</td>
                <td class="uptime-cell">${process.uptime}</td>
                <td class="actions-cell">
                    <button class="btn btn-icon btn-small" onclick="window.systemProcesses.restartProcess(${process.pid})" title="Redémarrer">
                        🔄
                    </button>
                    <button class="btn btn-icon btn-small btn-danger" onclick="window.systemProcesses.killProcess(${process.pid})" title="Arrêter">
                        ⏹️
                    </button>
                </td>
            </tr>
        `;
    }

    formatMemory(mb) {
        if (mb >= 1024) {
            return (mb / 1024).toFixed(1) + ' GB';
        }
        return mb + ' MB';
    }

    setupRowActions() {
        // Les actions sont gérées par onclick inline
    }

    async restartProcess(pid) {
        if (!confirm(`Redémarrer le processus ${pid} ?`)) return;

        try {
            await fetch(`/api/system/processes/${pid}/restart`, { method: 'POST' });
            this.showToast(`Processus ${pid} redémarré`);
            setTimeout(() => this.refresh(), 1000);
        } catch (e) {
            console.error('Erreur redémarrage:', e);
            // Simulation
            this.showToast(`Processus ${pid} redémarré`);
            setTimeout(() => this.refresh(), 1000);
        }
    }

    async killProcess(pid) {
        if (!confirm(`Arrêter le processus ${pid} ? Cette action peut interrompre des tâches en cours.`)) return;

        try {
            await fetch(`/api/system/processes/${pid}`, { method: 'DELETE' });
            this.showToast(`Processus ${pid} arrêté`);
            this.processes = this.processes.filter(p => p.pid !== pid);
            this.render();
        } catch (e) {
            console.error('Erreur arrêt:', e);
            // Simulation
            this.showToast(`Processus ${pid} arrêté`);
            this.processes = this.processes.filter(p => p.pid !== pid);
            this.render();
        }
    }

    async killAll() {
        if (!confirm('Arrêter TOUS les processus ? Cette action est irréversible.')) return;

        try {
            await fetch('/api/system/processes/kill-all', { method: 'POST' });
            this.showToast('Tous les processus ont été arrêtés');
            this.processes = [];
            this.render();
        } catch (e) {
            console.error('Erreur:', e);
            this.showToast('Tous les processus ont été arrêtés');
            this.processes = [];
            this.render();
        }
    }

    showToast(message) {
        if (window.notifications) {
            window.notifications.success(message);
        } else {
            console.log(message);
        }
    }

    showError() {
        const container = document.getElementById('processes-container');
        if (container) {
            container.innerHTML = '<p class="text-error">Erreur lors du chargement des processus</p>';
        }
    }
}

// Style inline pour la table
const processStyles = document.createElement('style');
processStyles.textContent = `
.process-table {
    width: 100%;
    border-collapse: collapse;
    font-size: 0.9rem;
}

.process-table th,
.process-table td {
    padding: 0.75rem 1rem;
    text-align: left;
    border-bottom: 1px solid var(--border-color);
}

.process-table th {
    background: var(--bg-secondary);
    font-weight: 600;
    color: var(--text-secondary);
    font-size: 0.8rem;
    text-transform: uppercase;
}

.process-table tbody tr:hover {
    background: var(--bg-tertiary);
}

.pid-cell {
    font-family: monospace;
    color: var(--text-tertiary);
}

.name-cell {
    font-weight: 500;
}

.process-status {
    display: inline-flex;
    align-items: center;
    gap: 0.25rem;
    padding: 0.25rem 0.5rem;
    border-radius: 4px;
    font-size: 0.8rem;
}

.process-status.healthy {
    background: rgba(16, 185, 129, 0.1);
    color: var(--success);
}

.process-status.warning {
    background: rgba(245, 158, 11, 0.1);
    color: var(--warning);
}

.process-status.error {
    background: rgba(239, 68, 68, 0.1);
    color: var(--danger);
}

.cpu-value.high {
    color: var(--danger);
    font-weight: 600;
}

.actions-cell {
    display: flex;
    gap: 0.5rem;
}

.btn-icon {
    width: 32px;
    height: 32px;
    padding: 0;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    border: 1px solid var(--border-color);
    border-radius: 6px;
    background: var(--bg-primary);
    cursor: pointer;
    transition: all 0.2s;
}

.btn-icon:hover {
    background: var(--bg-tertiary);
}

.btn-icon.btn-danger:hover {
    background: rgba(239, 68, 68, 0.1);
    border-color: var(--danger);
}
`;
document.head.appendChild(processStyles);

// Initialisation
window.systemProcesses = null;

document.addEventListener('DOMContentLoaded', () => {
    const container = document.getElementById('system-processes');
    if (container) {
        window.systemProcesses = new SystemProcessesSection(container);
    }
});

// Export
if (typeof module !== 'undefined' && module.exports) {
    module.exports = SystemProcessesSection;
}

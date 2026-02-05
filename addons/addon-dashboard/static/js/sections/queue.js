/**
 * Queue Management Section - Dashboard Integration
 * Gestion de la file d'attente des checkouts
 */

export class QueueSection {
    constructor(container) {
        this.container = container;
        this.queueItems = [];
        this.isProcessing = false;
    }

    async init() {
        await this.render();
        await this.loadQueue();
        this.setupEventListeners();
        this.startAutoRefresh();
    }

    async render() {
        this.container.innerHTML = `
            <div class="queue-section">
                <div class="section-card">
                    <div class="section-header">
                        <h3>📋 File d'attente</h3>
                        <div class="header-actions">
                            <button class="btn-primary" id="add-to-queue">
                                <i class="icon-plus"></i> Ajouter à la file
                            </button>
                            <button class="btn-success" id="process-queue" ${this.isProcessing ? 'disabled' : ''}>
                                <i class="icon-play"></i> Traiter la file
                            </button>
                            <button class="btn-secondary" id="clear-queue">
                                <i class="icon-trash"></i> Vider la file
                            </button>
                        </div>
                    </div>

                    <!-- Queue Stats -->
                    <div class="queue-stats">
                        <div class="stat-card">
                            <div class="stat-icon">📊</div>
                            <div class="stat-content">
                                <div class="stat-label">Total</div>
                                <div class="stat-value" id="queue-total">0</div>
                            </div>
                        </div>
                        <div class="stat-card">
                            <div class="stat-icon">⏳</div>
                            <div class="stat-content">
                                <div class="stat-label">En attente</div>
                                <div class="stat-value" id="queue-pending">0</div>
                            </div>
                        </div>
                        <div class="stat-card">
                            <div class="stat-icon">⚡</div>
                            <div class="stat-content">
                                <div class="stat-label">En cours</div>
                                <div class="stat-value" id="queue-processing">0</div>
                            </div>
                        </div>
                        <div class="stat-card">
                            <div class="stat-icon">✅</div>
                            <div class="stat-content">
                                <div class="stat-label">Complétés</div>
                                <div class="stat-value" id="queue-completed">0</div>
                            </div>
                        </div>
                    </div>

                    <!-- Queue List -->
                    <div id="queue-list" class="queue-list">
                        <div class="loading">Chargement de la file...</div>
                    </div>
                </div>
            </div>
        `;
    }

    async loadQueue() {
        try {
            const response = await fetch('/api/queue/list');
            const data = await response.json();
            this.queueItems = data.items || [];
            this.renderQueue();
            this.updateStats();
        } catch (error) {
            console.error('Erreur chargement file:', error);
            this.showError('Impossible de charger la file d\'attente');
        }
    }

    renderQueue() {
        const list = document.getElementById('queue-list');
        
        if (this.queueItems.length === 0) {
            list.innerHTML = '<div class="empty-state">La file d\'attente est vide</div>';
            return;
        }

        list.innerHTML = this.queueItems.map(item => `
            <div class="queue-item ${item.status}" data-id="${item.id}">
                <div class="item-status">
                    ${this.getStatusIcon(item.status)}
                </div>
                <div class="item-content">
                    <div class="item-header">
                        <span class="item-title">${item.profile || 'Sans profil'}</span>
                        <span class="item-priority priority-${item.priority || 'normal'}">
                            ${item.priority || 'normal'}
                        </span>
                    </div>
                    <div class="item-details">
                        <span class="detail-item">🌐 ${item.url || 'URL non définie'}</span>
                        ${item.config ? `<span class="detail-item">⚙️ ${item.config}</span>` : ''}
                        <span class="detail-item">🕐 ${this.formatDate(item.created_at)}</span>
                    </div>
                    ${item.error ? `<div class="item-error">❌ ${item.error}</div>` : ''}
                    ${item.progress ? `
                        <div class="item-progress">
                            <div class="progress-bar">
                                <div class="progress-fill" style="width: ${item.progress}%"></div>
                            </div>
                            <span class="progress-text">${item.progress}%</span>
                        </div>
                    ` : ''}
                </div>
                <div class="item-actions">
                    ${item.status === 'pending' ? `
                        <button class="btn-icon" data-action="run" title="Exécuter maintenant">
                            <i class="icon-play"></i>
                        </button>
                        <button class="btn-icon" data-action="edit" title="Modifier">
                            <i class="icon-edit"></i>
                        </button>
                    ` : ''}
                    ${item.status === 'processing' ? `
                        <button class="btn-icon" data-action="pause" title="Pause">
                            <i class="icon-pause"></i>
                        </button>
                    ` : ''}
                    ${item.status === 'paused' ? `
                        <button class="btn-icon" data-action="resume" title="Reprendre">
                            <i class="icon-play"></i>
                        </button>
                    ` : ''}
                    <button class="btn-icon" data-action="delete" title="Supprimer">
                        <i class="icon-trash"></i>
                    </button>
                </div>
            </div>
        `).join('');
    }

    getStatusIcon(status) {
        const icons = {
            pending: '⏳',
            processing: '⚡',
            completed: '✅',
            failed: '❌',
            paused: '⏸️'
        };
        return icons[status] || '⏳';
    }

    updateStats() {
        document.getElementById('queue-total').textContent = this.queueItems.length;
        document.getElementById('queue-pending').textContent = 
            this.queueItems.filter(i => i.status === 'pending').length;
        document.getElementById('queue-processing').textContent = 
            this.queueItems.filter(i => i.status === 'processing').length;
        document.getElementById('queue-completed').textContent = 
            this.queueItems.filter(i => i.status === 'completed').length;
    }

    formatDate(dateStr) {
        if (!dateStr) return 'Date inconnue';
        const date = new Date(dateStr);
        return date.toLocaleString('fr-FR');
    }

    setupEventListeners() {
        // Add to queue
        document.getElementById('add-to-queue')?.addEventListener('click', () => {
            this.showAddModal();
        });

        // Process queue
        document.getElementById('process-queue')?.addEventListener('click', () => {
            this.processQueue();
        });

        // Clear queue
        document.getElementById('clear-queue')?.addEventListener('click', () => {
            if (confirm('Êtes-vous sûr de vouloir vider la file d\'attente ?')) {
                this.clearQueue();
            }
        });

        // Item actions
        this.container.addEventListener('click', (e) => {
            const action = e.target.closest('[data-action]');
            if (action) {
                const item = action.closest('.queue-item');
                const itemId = item?.dataset.id;
                
                switch (action.dataset.action) {
                    case 'run':
                        this.runItem(itemId);
                        break;
                    case 'edit':
                        this.editItem(itemId);
                        break;
                    case 'pause':
                        this.pauseItem(itemId);
                        break;
                    case 'resume':
                        this.resumeItem(itemId);
                        break;
                    case 'delete':
                        this.deleteItem(itemId);
                        break;
                }
            }
        });
    }

    async processQueue() {
        try {
            this.isProcessing = true;
            const response = await fetch('/api/queue/run-next', { method: 'POST' });
            const data = await response.json();
            
            if (data.success) {
                this.showToast('Traitement de la file démarré', 'success');
                await this.loadQueue();
            }
        } catch (error) {
            console.error('Erreur traitement file:', error);
            this.showToast('Erreur lors du traitement', 'error');
        } finally {
            this.isProcessing = false;
        }
    }

    async runItem(id) {
        try {
            await fetch(`/api/queue/run/${id}`, { method: 'POST' });
            await this.loadQueue();
        } catch (error) {
            console.error('Erreur exécution item:', error);
        }
    }

    async pauseItem(id) {
        try {
            await fetch(`/api/queue/pause/${id}`, { method: 'POST' });
            await this.loadQueue();
        } catch (error) {
            console.error('Erreur pause item:', error);
        }
    }

    async resumeItem(id) {
        try {
            await fetch(`/api/queue/resume/${id}`, { method: 'POST' });
            await this.loadQueue();
        } catch (error) {
            console.error('Erreur reprise item:', error);
        }
    }

    async deleteItem(id) {
        if (!confirm('Supprimer cet élément de la file ?')) return;
        
        try {
            await fetch(`/api/queue/remove/${id}`, { method: 'DELETE' });
            await this.loadQueue();
        } catch (error) {
            console.error('Erreur suppression item:', error);
        }
    }

    async clearQueue() {
        try {
            await fetch('/api/queue/clear', { method: 'POST' });
            await this.loadQueue();
        } catch (error) {
            console.error('Erreur vidage file:', error);
        }
    }

    showAddModal() {
        // À implémenter: modal d'ajout à la file
        console.log('Modal ajout à la file à implémenter');
    }

    editItem(id) {
        // À implémenter: édition d'un item
        console.log('Édition item:', id);
    }

    startAutoRefresh() {
        this.refreshInterval = setInterval(() => {
            this.loadQueue();
        }, 5000); // Refresh toutes les 5s
    }

    showError(message) {
        const list = document.getElementById('queue-list');
        if (list) {
            list.innerHTML = `<div class="error-state">${message}</div>`;
        }
    }

    showToast(message, type = 'info') {
        // À implémenter: système de toast
        console.log(`[${type}] ${message}`);
    }

    destroy() {
        if (this.refreshInterval) {
            clearInterval(this.refreshInterval);
        }
    }
}

// Export pour utilisation dans le dashboard
window.QueueSection = QueueSection;

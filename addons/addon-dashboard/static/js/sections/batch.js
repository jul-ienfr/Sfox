/**
 * Batch Mode Section - Dashboard Integration
 * Mode Batch / Bulk pour checkouts multiples
 * 
 * @extends SectionBase
 */

class BatchSection extends SectionBase {
    constructor(container) {
        super(container, 'batch', {
            autoRefresh: true,
            refreshInterval: 10000
        });
        
        this.batchJobs = [];
        this.isProcessing = false;
        this.maxConcurrent = parseInt(localStorage.getItem('batch-max-concurrent') || '5');
        this.delayBetween = parseInt(localStorage.getItem('batch-delay-between') || '2000');
        
        window.batchSection = this;
    }

    async loadData() {
        await this.loadBatchJobs();
    }

    async loadBatchJobs() {
        try {
            const data = await this.apiGet('/api/batch/jobs');
            this.batchJobs = data.jobs || [];
        } catch (error) {
            console.warn('Erreur chargement batch jobs:', error);
            this.batchJobs = [];
        }
    }

    render() {
        const html = `
            <div class="batch-section">
                <!-- Header avec stats -->
                <div class="section-header-bar">
                    <div class="header-stats">
                        <div class="stat-item">
                            <span class="stat-icon">📦</span>
                            <span class="stat-value" id="batch-total">${this.batchJobs.length}</span>
                            <span class="stat-label">Batch Jobs</span>
                        </div>
                        <div class="stat-item">
                            <span class="stat-icon">⚡</span>
                            <span class="stat-value" id="batch-running">${this.batchJobs.filter(j => j.status === 'running').length}</span>
                            <span class="stat-label">En cours</span>
                        </div>
                        <div class="stat-item">
                            <span class="stat-icon">✅</span>
                            <span class="stat-value" id="batch-completed">${this.batchJobs.filter(j => j.status === 'completed').length}</span>
                            <span class="stat-label">Terminés</span>
                        </div>
                    </div>
                    <div class="header-actions">
                        <button class="btn btn-primary" onclick="batchSection.openCreateBatchModal()">
                            ➕ Nouveau Batch
                        </button>
                    </div>
                </div>

                <!-- Configuration rapide -->
                <div class="card mb-2">
                    <div class="card-header">
                        <div class="card-title">⚙️ Configuration Batch</div>
                    </div>
                    <div class="card-body">
                        <div class="form-row">
                            <div class="form-group">
                                <label>Checkouts simultanés max</label>
                                <input type="number" id="batch-max-concurrent" value="${this.maxConcurrent}" 
                                       min="1" max="20" class="form-control" 
                                       onchange="batchSection.updateConfig()">
                            </div>
                            <div class="form-group">
                                <label>Délai entre checkouts (ms)</label>
                                <input type="number" id="batch-delay" value="${this.delayBetween}" 
                                       min="0" step="500" class="form-control"
                                       onchange="batchSection.updateConfig()">
                            </div>
                            <div class="form-group">
                                <label>Mode d'exécution</label>
                                <select class="form-control" id="batch-mode">
                                    <option value="parallel">Parallèle</option>
                                    <option value="sequential">Séquentiel</option>
                                    <option value="smart">Smart (adaptatif)</option>
                                </select>
                            </div>
                        </div>
                    </div>
                </div>

                <!-- Liste des batch jobs -->
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">📋 Batch Jobs</div>
                        <button class="btn btn-sm btn-secondary" onclick="batchSection.refresh()">🔄 Actualiser</button>
                    </div>
                    <div class="card-body">
                        ${this.renderBatchList()}
                    </div>
                </div>
            </div>
        `;

        this.container.innerHTML = html;
    }

    renderBatchList() {
        if (this.batchJobs.length === 0) {
            return `
                <div class="empty-state">
                    <span class="empty-icon">📦</span>
                    <h3>Aucun batch job</h3>
                    <p>Créez un nouveau batch pour lancer plusieurs checkouts simultanément</p>
                </div>
            `;
        }

        return `
            <div class="batch-list">
                ${this.batchJobs.map(job => this.renderBatchItem(job)).join('')}
            </div>
        `;
    }

    renderBatchItem(job) {
        const statusClass = {
            'pending': 'badge-warning',
            'running': 'badge-info pulse',
            'completed': 'badge-success',
            'failed': 'badge-danger',
            'paused': 'badge-secondary'
        }[job.status] || 'badge-secondary';

        const progress = job.total > 0 ? Math.round((job.completed / job.total) * 100) : 0;

        return `
            <div class="batch-item" data-id="${job.id}">
                <div class="batch-info">
                    <div class="batch-name">${job.name || 'Batch #' + job.id}</div>
                    <div class="batch-meta">
                        <span class="badge ${statusClass}">${job.status}</span>
                        <span class="batch-count">${job.completed}/${job.total} checkouts</span>
                    </div>
                </div>
                <div class="batch-progress">
                    <div class="progress-bar">
                        <div class="progress-fill" style="width: ${progress}%"></div>
                    </div>
                    <span class="progress-text">${progress}%</span>
                </div>
                <div class="batch-actions">
                    ${job.status === 'running' ? `
                        <button class="btn btn-sm btn-warning" onclick="batchSection.pauseBatch('${job.id}')">⏸️</button>
                    ` : job.status === 'paused' ? `
                        <button class="btn btn-sm btn-success" onclick="batchSection.resumeBatch('${job.id}')">▶️</button>
                    ` : ''}
                    <button class="btn btn-sm btn-danger" onclick="batchSection.deleteBatch('${job.id}')">🗑️</button>
                </div>
            </div>
        `;
    }

    updateConfig() {
        this.maxConcurrent = parseInt(document.getElementById('batch-max-concurrent')?.value || '5');
        this.delayBetween = parseInt(document.getElementById('batch-delay')?.value || '2000');
        localStorage.setItem('batch-max-concurrent', this.maxConcurrent.toString());
        localStorage.setItem('batch-delay-between', this.delayBetween.toString());
    }

    openCreateBatchModal() {
        // Créer une modale simple pour créer un nouveau batch
        const modal = document.createElement('div');
        modal.className = 'modal';
        modal.innerHTML = `
            <div class="modal-backdrop" onclick="this.parentElement.remove()"></div>
            <div class="modal-content">
                <div class="modal-header">
                    <h3>Nouveau Batch</h3>
                    <button class="modal-close" onclick="this.closest('.modal').remove()">×</button>
                </div>
                <div class="modal-body">
                    <div class="form-group">
                        <label>Nom du batch</label>
                        <input type="text" id="batch-name" class="form-control" placeholder="Ex: Test multi-sites">
                    </div>
                    <div class="form-group">
                        <label>URLs (une par ligne)</label>
                        <textarea id="batch-urls" class="form-control" rows="8" placeholder="https://site1.com/product\nhttps://site2.com/product"></textarea>
                    </div>
                </div>
                <div class="modal-footer">
                    <button class="btn btn-secondary" onclick="this.closest('.modal').remove()">Annuler</button>
                    <button class="btn btn-primary" onclick="batchSection.doCreateBatch()">Créer</button>
                </div>
            </div>
        `;
        document.body.appendChild(modal);
        modal.classList.remove('hidden');
    }

    async doCreateBatch() {
        const name = document.getElementById('batch-name')?.value.trim();
        const urls = document.getElementById('batch-urls')?.value.trim().split('\n').filter(u => u.trim());
        
        if (!name || urls.length === 0) {
            this.showToast('Nom et URLs requis', 'warning');
            return;
        }
        
        try {
            await this.apiPost('/api/batch/create', { name, urls });
            this.showToast(`Batch "${name}" créé avec ${urls.length} URL(s)`, 'success');
            document.querySelector('.modal')?.remove();
            await this.refresh();
        } catch (error) {
            this.showToast('Erreur: ' + error.message, 'error');
        }
    }

    async pauseBatch(id) {
        try {
            await this.apiPost(`/api/batch/${id}/pause`);
            await this.refresh();
            this.showToast('Batch mis en pause', 'success');
        } catch (error) {
            this.showToast('Erreur: ' + error.message, 'error');
        }
    }

    async resumeBatch(id) {
        try {
            await this.apiPost(`/api/batch/${id}/resume`);
            await this.refresh();
            this.showToast('Batch repris', 'success');
        } catch (error) {
            this.showToast('Erreur: ' + error.message, 'error');
        }
    }

    async refresh() {
        await this.loadData();
        this.render();
    }

    async deleteBatch(id) {
        if (!confirm('Supprimer ce batch job ?')) return;
        try {
            await this.apiDelete(`/api/batch/${id}`);
            await this.refresh();
            this.showToast('Batch supprimé', 'success');
        } catch (error) {
            this.showToast('Erreur: ' + error.message, 'error');
        }
    }
}

// Auto-register
if (typeof SectionBase !== 'undefined') {
    SectionBase.register('batch', BatchSection);
}

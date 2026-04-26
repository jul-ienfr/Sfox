/**
 * Backup Section - Sauvegarde de configurations
 */

class BackupSection extends SectionBase {
    constructor(container) {
        super(container, 'backup');
        this.backups = [];
    }

    async loadData() {
        // Simuler des backups
        this.backups = [
            { id: 1, name: 'Backup automatique', date: new Date().toISOString(), size: '45 KB', type: 'auto' },
            { id: 2, name: 'Backup manuel', date: new Date(Date.now() - 86400000).toISOString(), size: '42 KB', type: 'manual' }
        ];
    }

    renderContent() {
        return `
            <div class="backup-section">
                <div class="section-card">
                    <div class="section-header">
                        <h3>💾 Sauvegarde</h3>
                        <div class="header-actions">
                            <button class="btn-primary" id="create-backup">➕ Créer un backup</button>
                        </div>
                    </div>
                    <div class="backup-list">
                        ${this.backups.map(b => `
                            <div class="backup-item">
                                <span class="backup-icon">${b.type === 'auto' ? '🤖' : '👤'}</span>
                                <div class="backup-info">
                                    <div class="backup-name">${b.name}</div>
                                    <div class="backup-meta">${new Date(b.date).toLocaleString()} - ${b.size}</div>
                                </div>
                                <div class="backup-actions">
                                    <button class="btn-sm btn-secondary">📥 Restaurer</button>
                                    <button class="btn-sm btn-secondary">📤 Télécharger</button>
                                    <button class="btn-sm btn-danger">🗑️</button>
                                </div>
                            </div>
                        `).join('')}
                    </div>
                    <div class="backup-settings">
                        <h4>⚙️ Paramètres de sauvegarde automatique</h4>
                        <label class="checkbox-item">
                            <input type="checkbox" id="auto-backup" checked>
                            <span>Sauvegarde automatique quotidienne</span>
                        </label>
                        <label class="checkbox-item">
                            <input type="checkbox" id="backup-before-changes" checked>
                            <span>Sauvegarder avant chaque modification</span>
                        </label>
                    </div>
                </div>
            </div>
        `;
    }

    setupEventListeners() {
        document.getElementById('create-backup')?.addEventListener('click', () => {
            this.showToast('Backup créé avec succès', 'success');
        });
    }
}

SectionBase.register('backup', BackupSection);
window.BackupSection = BackupSection;

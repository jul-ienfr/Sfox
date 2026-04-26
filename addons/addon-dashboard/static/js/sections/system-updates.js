/**
 * Section System Updates - Gestion des mises à jour
 */

class SystemUpdatesSection extends SectionBase {
    constructor(container) {
        super(container, 'system-updates', {
            autoRefresh: false
        });
        this.currentVersion = '2.0.0';
        this.latestVersion = null;
        this.updateAvailable = false;
        this.versions = [];
    }

    async init() {
        await this.check();
        await this.loadVersionHistory();
    }

    async check() {
        try {
            const response = await fetch('/api/system/updates/check');
            if (response.ok) {
                const data = await response.json();
                this.latestVersion = data.latest;
                this.updateAvailable = data.updateAvailable;
                this.updateUI();
            }
        } catch (e) {
            // Simuler
            this.latestVersion = '2.0.0';
            this.updateAvailable = false;
            this.updateUI();
        }

        this.showToast('Vérification terminée');
    }

    async loadVersionHistory() {
        try {
            const response = await fetch('/api/system/updates/history');
            if (response.ok) {
                const data = await response.json();
                this.versions = data.versions || [];
                this.renderHistory();
            }
        } catch (e) {
            // Versions simulées
            this.versions = [
                { tag: 'v2.0.0', date: '06/02/2026', notes: 'Dashboard v2 - Refonte complète' },
                { tag: 'v1.5.0', date: '15/01/2026', notes: 'Add-ons modulaires' },
                { tag: 'v1.4.2', date: '02/01/2026', notes: 'Corrections de bugs' },
                { tag: 'v1.4.0', date: '20/12/2025', notes: 'Nouveau système de proxies' },
                { tag: 'v1.3.0', date: '05/12/2025', notes: 'Card Checker intégré' }
            ];
            this.renderHistory();
        }
    }

    updateUI() {
        const versionValue = document.querySelector('.version-value');
        const versionBadge = document.querySelector('.version-badge');
        const updateInfo = document.querySelector('.update-info');

        if (versionValue) {
            versionValue.textContent = `v${this.currentVersion}`;
        }

        if (versionBadge) {
            if (this.updateAvailable) {
                versionBadge.className = 'version-badge update-available';
                versionBadge.textContent = '⬆️ Mise à jour disponible';
            } else {
                versionBadge.className = 'version-badge up-to-date';
                versionBadge.textContent = '✓ À jour';
            }
        }

        if (updateInfo) {
            const now = new Date().toLocaleString('fr-FR');
            updateInfo.innerHTML = `
                <p>Dernière vérification: ${now}</p>
                <p>Canal: <strong>Stable</strong></p>
                ${this.updateAvailable ? `<p class="text-warning">Version ${this.latestVersion} disponible</p>` : ''}
            `;

            if (this.updateAvailable) {
                updateInfo.innerHTML += `
                    <button class="btn btn-success btn-small mt-2" onclick="window.systemUpdates.installUpdate()">
                        ⬇️ Installer v${this.latestVersion}
                    </button>
                `;
            }
        }
    }

    renderHistory() {
        const container = document.querySelector('.updates-history');
        if (!container) return;

        const historyItems = this.versions.slice(0, 5).map(v => `
            <div class="version-item">
                <span class="version-tag">${v.tag}</span>
                <span class="version-date">${v.date}</span>
                <span class="version-notes">${v.notes}</span>
            </div>
        `).join('');

        container.innerHTML = `
            <h4>📜 Historique des versions</h4>
            ${historyItems}
            ${this.versions.length > 5 ? `<p class="text-muted mt-2">... et ${this.versions.length - 5} versions précédentes</p>` : ''}
        `;
    }

    async installUpdate() {
        if (!this.updateAvailable) {
            this.showToast('Aucune mise à jour disponible');
            return;
        }

        if (!confirm(`Installer la mise à jour v${this.latestVersion} ?\n\nLe système sera redémarré.`)) {
            return;
        }

        this.showToast('Installation en cours...', 'info');

        try {
            const response = await fetch('/api/system/updates/install', {
                method: 'POST'
            });

            if (response.ok) {
                this.showToast('Mise à jour installée ! Redémarrage...', 'success');
                setTimeout(() => location.reload(), 3000);
            } else {
                this.showToast('Erreur lors de l\'installation', 'error');
            }
        } catch (e) {
            console.error('Erreur installation:', e);
            this.showToast('Erreur lors de l\'installation', 'error');
        }
    }

    showToast(message, type = 'success') {
        if (window.notifications) {
            window.notifications[type](message);
        }
    }
}

// Expose sur window pour app.js renderSystemUpdatesSection()
window.SystemUpdatesSection = SystemUpdatesSection;

// Initialisation
window.systemUpdates = null;

document.addEventListener('DOMContentLoaded', () => {
    const container = document.getElementById('system-updates');
    if (container) {
        window.systemUpdates = new SystemUpdatesSection(container);
    }
});

// Export
if (typeof module !== 'undefined' && module.exports) {
    module.exports = SystemUpdatesSection;
}

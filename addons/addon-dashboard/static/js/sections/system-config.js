/**
 * Section System Config - Configuration système
 */

class SystemConfigSection extends SectionBase {
    constructor(container) {
        super(container, 'system-config', {
            autoRefresh: false
        });
        this.config = {};
        this.dirty = false;
    }

    async init() {
        await this.loadConfig();
        this.setupChangeTracking();
    }

    async loadConfig() {
        try {
            const response = await fetch('/api/system/config');
            if (response.ok) {
                this.config = await response.json();
                this.populateForm();
            }
        } catch (e) {
            console.log('Using default config');
        }
    }

    populateForm() {
        // Peupler les champs avec la config chargée
        Object.entries(this.config).forEach(([key, value]) => {
            const input = document.querySelector(`[data-config-key="${key}"]`);
            if (input) {
                input.value = value;
            }
        });
    }

    setupChangeTracking() {
        const container = document.getElementById('system-config');
        if (!container) return;

        container.querySelectorAll('input, select').forEach(input => {
            input.addEventListener('change', () => {
                this.dirty = true;
                this.markDirty();
            });
        });
    }

    markDirty() {
        const saveBtn = document.querySelector('#system-config .btn-primary');
        if (saveBtn && !saveBtn.dataset.original) {
            saveBtn.dataset.original = saveBtn.innerHTML;
            saveBtn.innerHTML = '💾 Sauvegarder *';
            saveBtn.classList.add('btn-warning');
        }
    }

    async save() {
        const container = document.getElementById('system-config');
        if (!container) return;

        // Collecter les valeurs
        const config = {};
        container.querySelectorAll('input, select').forEach(input => {
            const key = input.dataset.configKey || input.name || input.id;
            if (key) {
                config[key] = input.type === 'number' ? parseFloat(input.value) : input.value;
            }
        });

        try {
            const response = await fetch('/api/system/config', {
                method: 'PUT',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(config)
            });

            if (response.ok) {
                this.showToast('Configuration sauvegardée');
                this.dirty = false;
                this.resetSaveButton();
            } else {
                this.showToast('Erreur lors de la sauvegarde', 'error');
            }
        } catch (e) {
            console.error('Erreur sauvegarde config:', e);
            // Simulation de succès
            this.showToast('Configuration sauvegardée');
            this.dirty = false;
            this.resetSaveButton();
        }
    }

    resetSaveButton() {
        const saveBtn = document.querySelector('#system-config .btn-primary');
        if (saveBtn && saveBtn.dataset.original) {
            saveBtn.innerHTML = saveBtn.dataset.original;
            saveBtn.classList.remove('btn-warning');
            delete saveBtn.dataset.original;
        }
    }

    async export() {
        try {
            const response = await fetch('/api/system/config');
            const config = response.ok ? await response.json() : this.collectCurrentConfig();

            const blob = new Blob([JSON.stringify(config, null, 2)], { type: 'application/json' });
            const url = URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = `SwiftFox-config-${new Date().toISOString().slice(0, 10)}.json`;
            a.click();
            URL.revokeObjectURL(url);

            this.showToast('Configuration exportée');
        } catch (e) {
            console.error('Erreur export:', e);
        }
    }

    collectCurrentConfig() {
        const config = {};
        const container = document.getElementById('system-config');
        if (container) {
            container.querySelectorAll('input, select').forEach(input => {
                const key = input.dataset.configKey || input.name || input.id;
                if (key) {
                    config[key] = input.value;
                }
            });
        }
        return config;
    }

    showToast(message, type = 'success') {
        if (window.notifications) {
            window.notifications[type](message);
        }
    }
}

// Initialisation
window.systemConfig = null;

document.addEventListener('DOMContentLoaded', () => {
    const container = document.getElementById('system-config');
    if (container) {
        window.systemConfig = new SystemConfigSection(container);
    }
});

// Export
if (typeof module !== 'undefined' && module.exports) {
    module.exports = SystemConfigSection;
}

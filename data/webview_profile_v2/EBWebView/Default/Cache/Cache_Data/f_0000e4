/**
 * Fingerprint Analysis Section - Analyse du fingerprint browser
 * Permet d'analyser et vérifier l'empreinte du navigateur
 * @extends SectionBase
 */

class FingerprintAnalysisSection extends SectionBase {
    constructor(container) {
        super(container, 'fingerprint-analysis', {
            autoRefresh: false
        });
        this.fingerprint = null;
        this.comparisonResults = null;
        this.knownFingerprints = [];
    }

    async loadData() {
        try {
            const response = await this.apiGet('/api/fingerprint/current');
            this.fingerprint = response.fingerprint || null;
            
            const known = await this.apiGet('/api/fingerprint/known');
            this.knownFingerprints = known.fingerprints || [];
        } catch (e) {
            this.fingerprint = null;
        }
    }

    renderContent() {
        return `
            <div class="fingerprint-analysis-container" style="display: grid; gap: 1.5rem;">
                <!-- Analyse Rapide -->
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">🔐 Analyse de Fingerprint</div>
                        <button class="btn btn-primary" onclick="window.fingerprintAnalysisSection.analyze()">
                            🔄 Analyser
                        </button>
                    </div>
                    <div class="card-body">
                        ${this.fingerprint ? this.renderFingerprintOverview() : this.renderEmptyState()}
                    </div>
                </div>

                <!-- Score de Confidentialité -->
                ${this.fingerprint ? this.renderPrivacyScore() : ''}

                <!-- Détails du Fingerprint -->
                ${this.fingerprint ? this.renderFingerprintDetails() : ''}

                <!-- Comparaison avec les bases connues -->
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">🔍 Tests de Détection</div>
                    </div>
                    <div class="card-body">
                        <p style="color: var(--text-secondary); margin-bottom: 1rem;">
                            Testez votre fingerprint contre les principaux services de détection de bots.
                        </p>
                        <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 1rem;">
                            ${this.renderDetectionTests()}
                        </div>
                    </div>
                </div>

                <!-- Historique des Fingerprints -->
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">📜 Fingerprints Enregistrés</div>
                        <span class="card-badge">${this.knownFingerprints.length}</span>
                    </div>
                    <div class="card-body">
                        ${this.renderKnownFingerprints()}
                    </div>
                </div>
            </div>
        `;
    }

    renderEmptyState() {
        return `
            <div style="text-align: center; padding: 2rem; color: var(--text-tertiary);">
                <div style="font-size: 3rem; margin-bottom: 1rem;">🔐</div>
                <p>Cliquez sur "Analyser" pour capturer le fingerprint actuel</p>
            </div>
        `;
    }

    renderFingerprintOverview() {
        const fp = this.fingerprint;
        return `
            <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 1rem;">
                <div class="fp-stat" style="padding: 1rem; background: var(--bg-tertiary); border-radius: 8px;">
                    <div style="display: flex; align-items: center; gap: 0.5rem; margin-bottom: 0.5rem;">
                        <span style="font-size: 1.5rem;">🌐</span>
                        <span style="font-weight: 500;">User Agent</span>
                    </div>
                    <code style="font-size: 0.75rem; word-break: break-all; color: var(--text-secondary);">
                        ${this.escapeHtml((fp.userAgent || '').substring(0, 60))}...
                    </code>
                </div>
                <div class="fp-stat" style="padding: 1rem; background: var(--bg-tertiary); border-radius: 8px;">
                    <div style="display: flex; align-items: center; gap: 0.5rem; margin-bottom: 0.5rem;">
                        <span style="font-size: 1.5rem;">🖥️</span>
                        <span style="font-weight: 500;">Écran</span>
                    </div>
                    <span style="font-size: 1.2rem; font-weight: bold;">${fp.screen?.width || '?'}×${fp.screen?.height || '?'}</span>
                    <span style="color: var(--text-tertiary);"> @ ${fp.screen?.colorDepth || '?'}bit</span>
                </div>
                <div class="fp-stat" style="padding: 1rem; background: var(--bg-tertiary); border-radius: 8px;">
                    <div style="display: flex; align-items: center; gap: 0.5rem; margin-bottom: 0.5rem;">
                        <span style="font-size: 1.5rem;">🗣️</span>
                        <span style="font-weight: 500;">Langue</span>
                    </div>
                    <span style="font-size: 1.2rem; font-weight: bold;">${fp.language || '?'}</span>
                </div>
                <div class="fp-stat" style="padding: 1rem; background: var(--bg-tertiary); border-radius: 8px;">
                    <div style="display: flex; align-items: center; gap: 0.5rem; margin-bottom: 0.5rem;">
                        <span style="font-size: 1.5rem;">🕐</span>
                        <span style="font-weight: 500;">Timezone</span>
                    </div>
                    <span style="font-size: 1rem; font-weight: bold;">${fp.timezone || '?'}</span>
                </div>
            </div>
        `;
    }

    renderPrivacyScore() {
        const score = this.calculatePrivacyScore();
        const color = score >= 80 ? 'var(--success)' : score >= 50 ? 'var(--warning)' : 'var(--danger)';
        
        return `
            <div class="card">
                <div class="card-header">
                    <div class="card-title">🛡️ Score de Confidentialité</div>
                </div>
                <div class="card-body">
                    <div style="display: flex; align-items: center; gap: 2rem;">
                        <div style="position: relative; width: 120px; height: 120px;">
                            <svg viewBox="0 0 36 36" style="width: 100%; height: 100%; transform: rotate(-90deg);">
                                <path d="M18 2.0845 a 15.9155 15.9155 0 0 1 0 31.831 a 15.9155 15.9155 0 0 1 0 -31.831"
                                      fill="none" stroke="var(--bg-tertiary)" stroke-width="3"/>
                                <path d="M18 2.0845 a 15.9155 15.9155 0 0 1 0 31.831 a 15.9155 15.9155 0 0 1 0 -31.831"
                                      fill="none" stroke="${color}" stroke-width="3"
                                      stroke-dasharray="${score}, 100"/>
                            </svg>
                            <div style="position: absolute; inset: 0; display: flex; align-items: center; justify-content: center;">
                                <span style="font-size: 1.5rem; font-weight: bold; color: ${color};">${score}</span>
                            </div>
                        </div>
                        <div style="flex: 1;">
                            <h4 style="margin-bottom: 0.5rem;">${this.getScoreLabel(score)}</h4>
                            <p style="color: var(--text-secondary); margin-bottom: 1rem;">${this.getScoreDescription(score)}</p>
                            ${this.renderIssues()}
                        </div>
                    </div>
                </div>
            </div>
        `;
    }

    calculatePrivacyScore() {
        if (!this.fingerprint) return 0;
        
        let score = 100;
        const fp = this.fingerprint;

        // Pénalités
        if (fp.webgl?.vendor?.includes('Google')) score -= 15;
        if (fp.canvas?.hash === 'default') score -= 10;
        if (fp.audio?.hash === 'default') score -= 10;
        if (!fp.doNotTrack) score -= 5;
        if (fp.plugins?.length === 0) score -= 10;
        if (fp.fonts?.length < 10) score -= 10;
        if (fp.screen?.width === 1920 && fp.screen?.height === 1080) score -= 5;

        return Math.max(0, Math.min(100, score));
    }

    getScoreLabel(score) {
        if (score >= 80) return '✅ Excellent';
        if (score >= 60) return '⚠️ Bon';
        if (score >= 40) return '⚠️ Moyen';
        return '❌ Faible';
    }

    getScoreDescription(score) {
        if (score >= 80) return 'Votre fingerprint est bien camouflé et difficile à tracer.';
        if (score >= 60) return 'Quelques éléments pourraient être améliorés.';
        if (score >= 40) return 'Plusieurs signaux peuvent vous identifier.';
        return 'Votre fingerprint est facilement identifiable. Configuration recommandée.';
    }

    renderIssues() {
        const issues = [];
        const fp = this.fingerprint;

        if (fp?.webgl?.vendor?.includes('Google')) {
            issues.push({ level: 'warning', text: 'WebGL expose le GPU réel' });
        }
        if (fp?.canvas?.hash === 'default') {
            issues.push({ level: 'danger', text: 'Canvas non protégé' });
        }
        if (fp?.audio?.hash === 'default') {
            issues.push({ level: 'warning', text: 'AudioContext non protégé' });
        }
        if (!fp?.doNotTrack) {
            issues.push({ level: 'info', text: 'Do Not Track désactivé' });
        }

        if (issues.length === 0) {
            return '<div style="color: var(--success);">✓ Aucun problème détecté</div>';
        }

        return issues.map(i => `
            <div style="display: flex; align-items: center; gap: 0.5rem; margin-bottom: 0.25rem;">
                <span style="color: var(--${i.level});">●</span>
                <span style="font-size: 0.85rem;">${i.text}</span>
            </div>
        `).join('');
    }

    renderFingerprintDetails() {
        const fp = this.fingerprint;
        const sections = [
            { title: '🌐 Navigator', data: { userAgent: fp.userAgent, platform: fp.platform, language: fp.language, languages: fp.languages, cookiesEnabled: fp.cookiesEnabled, doNotTrack: fp.doNotTrack } },
            { title: '🖥️ Screen', data: fp.screen },
            { title: '🎨 WebGL', data: fp.webgl },
            { title: '🖼️ Canvas', data: fp.canvas },
            { title: '🔊 Audio', data: fp.audio },
            { title: '🔌 Plugins', data: { count: fp.plugins?.length, list: fp.plugins?.slice(0, 5) } },
            { title: '🔤 Fonts', data: { count: fp.fonts?.length, sample: fp.fonts?.slice(0, 10) } }
        ];

        return `
            <div class="card">
                <div class="card-header">
                    <div class="card-title">📋 Détails Complets</div>
                    <button class="btn btn-small btn-secondary" onclick="window.fingerprintAnalysisSection.exportFingerprint()">
                        📥 Exporter
                    </button>
                </div>
                <div class="card-body">
                    <div style="display: grid; gap: 1rem;">
                        ${sections.map(s => `
                            <details style="background: var(--bg-tertiary); border-radius: 8px; padding: 0.75rem;">
                                <summary style="cursor: pointer; font-weight: 500;">${s.title}</summary>
                                <pre style="margin-top: 0.5rem; font-size: 0.8rem; overflow-x: auto;">${JSON.stringify(s.data, null, 2)}</pre>
                            </details>
                        `).join('')}
                    </div>
                </div>
            </div>
        `;
    }

    renderDetectionTests() {
        const tests = [
            { name: 'Cloudflare', icon: '☁️', endpoint: '/api/fingerprint/test/cloudflare' },
            { name: 'PerimeterX', icon: '🛡️', endpoint: '/api/fingerprint/test/perimeterx' },
            { name: 'DataDome', icon: '🔒', endpoint: '/api/fingerprint/test/datadome' },
            { name: 'Akamai', icon: '⚡', endpoint: '/api/fingerprint/test/akamai' },
            { name: 'reCAPTCHA', icon: '🤖', endpoint: '/api/fingerprint/test/recaptcha' },
            { name: 'CreepJS', icon: '👻', endpoint: '/api/fingerprint/test/creepjs' }
        ];

        return tests.map(t => `
            <div class="detection-test" style="padding: 1rem; background: var(--bg-tertiary); border-radius: 8px; text-align: center;">
                <div style="font-size: 2rem; margin-bottom: 0.5rem;">${t.icon}</div>
                <div style="font-weight: 500; margin-bottom: 0.5rem;">${t.name}</div>
                <button class="btn btn-small btn-secondary" onclick="window.fingerprintAnalysisSection.runTest('${t.endpoint}', this)">
                    Tester
                </button>
            </div>
        `).join('');
    }

    renderKnownFingerprints() {
        if (this.knownFingerprints.length === 0) {
            return '<div style="color: var(--text-tertiary); text-align: center;">Aucun fingerprint enregistré</div>';
        }

        return `
            <div style="display: flex; flex-direction: column; gap: 0.5rem;">
                ${this.knownFingerprints.map((fp, i) => `
                    <div style="display: flex; align-items: center; gap: 1rem; padding: 0.75rem; background: var(--bg-tertiary); border-radius: 8px;">
                        <span style="font-size: 1.5rem;">🔐</span>
                        <div style="flex: 1;">
                            <div style="font-weight: 500;">${this.escapeHtml(fp.name || `Fingerprint ${i + 1}`)}</div>
                            <div style="font-size: 0.8rem; color: var(--text-tertiary);">
                                ${new Date(fp.timestamp).toLocaleString()} • ${fp.userAgent?.substring(0, 40)}...
                            </div>
                        </div>
                        <button class="btn btn-small btn-secondary" onclick="window.fingerprintAnalysisSection.compareWith(${i})">
                            🔍 Comparer
                        </button>
                        <button class="btn btn-small btn-danger" onclick="window.fingerprintAnalysisSection.deleteFingerprint(${i})">
                            🗑️
                        </button>
                    </div>
                `).join('')}
            </div>
        `;
    }

    afterRender() {
        window.fingerprintAnalysisSection = this;
    }

    async analyze() {
        try {
            this.showNotification('info', 'Analyse en cours...');
            const response = await this.apiPost('/api/fingerprint/analyze');
            this.fingerprint = response.fingerprint;
            this.refresh();
            this.showNotification('success', 'Fingerprint analysé');
        } catch (e) {
            this.showNotification('error', e.message);
        }
    }

    async runTest(endpoint, button) {
        const originalText = button.textContent;
        button.textContent = '...';
        button.disabled = true;

        try {
            const response = await this.apiPost(endpoint);
            const parent = button.parentElement;
            
            if (response.detected) {
                parent.style.borderColor = 'var(--danger)';
                button.textContent = '❌ Détecté';
                button.className = 'btn btn-small btn-danger';
            } else {
                parent.style.borderColor = 'var(--success)';
                button.textContent = '✅ Passé';
                button.className = 'btn btn-small btn-success';
            }
        } catch (e) {
            button.textContent = '⚠️ Erreur';
            button.className = 'btn btn-small btn-warning';
        }
    }

    async saveFingerprint() {
        if (!this.fingerprint) return;

        const name = prompt('Nom pour ce fingerprint:');
        if (!name) return;

        try {
            await this.apiPost('/api/fingerprint/save', {
                name,
                fingerprint: this.fingerprint
            });
            await this.loadData();
            this.refresh();
            this.showNotification('success', 'Fingerprint sauvegardé');
        } catch (e) {
            this.showNotification('error', e.message);
        }
    }

    exportFingerprint() {
        if (!this.fingerprint) return;

        const blob = new Blob([JSON.stringify(this.fingerprint, null, 2)], { type: 'application/json' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `fingerprint-${new Date().toISOString().slice(0, 10)}.json`;
        a.click();
        URL.revokeObjectURL(url);
    }

    compareWith(index) {
        const other = this.knownFingerprints[index];
        if (!other || !this.fingerprint) return;

        // Simple comparison - could be enhanced
        alert(`Comparaison:\n\nUser Agent: ${this.fingerprint.userAgent === other.userAgent ? '✅ Identique' : '❌ Différent'}\nScreen: ${JSON.stringify(this.fingerprint.screen) === JSON.stringify(other.screen) ? '✅ Identique' : '❌ Différent'}\nWebGL: ${JSON.stringify(this.fingerprint.webgl) === JSON.stringify(other.webgl) ? '✅ Identique' : '❌ Différent'}`);
    }

    deleteFingerprint(index) {
        if (!confirm('Supprimer ce fingerprint ?')) return;
        this.knownFingerprints.splice(index, 1);
        this.refresh();
    }
}

// Auto-register
if (window.SectionRegistry) {
    window.SectionRegistry.register('fingerprint-analysis', FingerprintAnalysisSection);
}

/**
 * Profiler Section - Profiler de performance
 * Analyse les performances des scripts et opérations
 * @extends SectionBase
 */

class ProfilerSection extends SectionBase {
    constructor(container) {
        super(container, 'profiler', {
            autoRefresh: false
        });
        this.profiles = [];
        this.isRecording = false;
        this.currentProfile = null;
    }

    async loadData() {
        try {
            const response = await this.apiGet('/api/profiler/profiles');
            this.profiles = response.profiles || [];
        } catch (e) {
            this.profiles = [];
        }
    }

    renderContent() {
        return `
            <div class="profiler-container" style="display: grid; gap: 1.5rem;">
                <!-- Contrôles -->
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">⚡ Profiler de Performance</div>
                    </div>
                    <div class="card-body">
                        <div style="display: flex; gap: 1rem; align-items: center; flex-wrap: wrap;">
                            <button class="btn ${this.isRecording ? 'btn-danger' : 'btn-primary'}" onclick="window.profilerSection.toggleRecording()">
                                ${this.isRecording ? '⏹️ Arrêter' : '⏺️ Démarrer'} l'enregistrement
                            </button>
                            <button class="btn btn-secondary" onclick="window.profilerSection.takeSnapshot()" ${this.isRecording ? 'disabled' : ''}>
                                📸 Snapshot
                            </button>
                            <button class="btn btn-secondary" onclick="window.profilerSection.clearProfiles()">
                                🗑️ Effacer tout
                            </button>
                            <div style="flex: 1;"></div>
                            <span class="badge ${this.isRecording ? 'badge-danger' : 'badge-secondary'}">
                                ${this.isRecording ? '⏺️ Enregistrement...' : '⏹️ Inactif'}
                            </span>
                        </div>

                        <!-- Options d'enregistrement -->
                        <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 1rem; margin-top: 1rem; padding-top: 1rem; border-top: 1px solid var(--border-color);">
                            <label style="display: flex; align-items: center; gap: 0.5rem; cursor: pointer;">
                                <input type="checkbox" id="profile-cpu" checked>
                                <span>🔥 CPU</span>
                            </label>
                            <label style="display: flex; align-items: center; gap: 0.5rem; cursor: pointer;">
                                <input type="checkbox" id="profile-memory" checked>
                                <span>💾 Mémoire</span>
                            </label>
                            <label style="display: flex; align-items: center; gap: 0.5rem; cursor: pointer;">
                                <input type="checkbox" id="profile-network" checked>
                                <span>🌐 Réseau</span>
                            </label>
                            <label style="display: flex; align-items: center; gap: 0.5rem; cursor: pointer;">
                                <input type="checkbox" id="profile-rendering">
                                <span>🎨 Rendering</span>
                            </label>
                        </div>
                    </div>
                </div>

                <!-- Résumé Temps Réel -->
                <div class="card" id="realtime-stats" style="${this.isRecording ? '' : 'display: none;'}">
                    <div class="card-header">
                        <div class="card-title">📊 Statistiques Temps Réel</div>
                    </div>
                    <div class="card-body">
                        <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 1rem;">
                            <div class="stat-box" style="text-align: center; padding: 1rem; background: var(--bg-tertiary); border-radius: 8px;">
                                <div style="font-size: 2rem; font-weight: bold; color: var(--primary);" id="stat-cpu">0%</div>
                                <div style="color: var(--text-secondary); font-size: 0.8rem;">CPU</div>
                            </div>
                            <div class="stat-box" style="text-align: center; padding: 1rem; background: var(--bg-tertiary); border-radius: 8px;">
                                <div style="font-size: 2rem; font-weight: bold; color: var(--success);" id="stat-memory">0 MB</div>
                                <div style="color: var(--text-secondary); font-size: 0.8rem;">Mémoire</div>
                            </div>
                            <div class="stat-box" style="text-align: center; padding: 1rem; background: var(--bg-tertiary); border-radius: 8px;">
                                <div style="font-size: 2rem; font-weight: bold; color: var(--warning);" id="stat-fps">0</div>
                                <div style="color: var(--text-secondary); font-size: 0.8rem;">FPS</div>
                            </div>
                            <div class="stat-box" style="text-align: center; padding: 1rem; background: var(--bg-tertiary); border-radius: 8px;">
                                <div style="font-size: 2rem; font-weight: bold; color: var(--info);" id="stat-requests">0</div>
                                <div style="color: var(--text-secondary); font-size: 0.8rem;">Requêtes</div>
                            </div>
                        </div>
                    </div>
                </div>

                <!-- Timeline -->
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">📈 Timeline</div>
                    </div>
                    <div class="card-body">
                        <div id="profiler-timeline" style="height: 200px; background: var(--bg-tertiary); border-radius: 8px; display: flex; align-items: center; justify-content: center;">
                            <canvas id="timeline-canvas" style="width: 100%; height: 100%;"></canvas>
                        </div>
                    </div>
                </div>

                <!-- Profils Enregistrés -->
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">📁 Profils Enregistrés</div>
                        <span class="card-badge">${this.profiles.length}</span>
                    </div>
                    <div class="card-body">
                        ${this.renderProfiles()}
                    </div>
                </div>

                <!-- Analyse Détaillée -->
                <div class="card" id="profile-analysis" style="display: none;">
                    <div class="card-header">
                        <div class="card-title">🔍 Analyse Détaillée</div>
                        <button class="btn btn-small btn-secondary" onclick="document.getElementById('profile-analysis').style.display='none'">✕</button>
                    </div>
                    <div class="card-body" id="analysis-content">
                        <!-- Contenu de l'analyse -->
                    </div>
                </div>

                <!-- Hotspots -->
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">🔥 Hotspots (Fonctions les plus lentes)</div>
                    </div>
                    <div class="card-body">
                        <div id="hotspots-list">
                            ${this.renderHotspots()}
                        </div>
                    </div>
                </div>
            </div>
        `;
    }

    renderProfiles() {
        if (this.profiles.length === 0) {
            return '<div style="color: var(--text-tertiary); text-align: center; padding: 2rem;">Aucun profil enregistré. Cliquez sur "Démarrer" pour commencer.</div>';
        }

        return `
            <div style="display: flex; flex-direction: column; gap: 0.5rem;">
                ${this.profiles.map((p, i) => `
                    <div class="profile-item" style="display: flex; align-items: center; gap: 1rem; padding: 0.75rem; background: var(--bg-tertiary); border-radius: 8px;">
                        <span style="font-size: 1.5rem;">📊</span>
                        <div style="flex: 1;">
                            <div style="font-weight: 500;">${this.escapeHtml(p.name || `Profile ${i + 1}`)}</div>
                            <div style="font-size: 0.8rem; color: var(--text-tertiary);">
                                ${new Date(p.timestamp).toLocaleString()} • ${p.duration}ms • ${p.samples || 0} samples
                            </div>
                        </div>
                        <button class="btn btn-small btn-primary" onclick="window.profilerSection.viewProfile(${i})">
                            👁️ Voir
                        </button>
                        <button class="btn btn-small btn-secondary" onclick="window.profilerSection.exportProfile(${i})">
                            📥 Export
                        </button>
                        <button class="btn btn-small btn-danger" onclick="window.profilerSection.deleteProfile(${i})">
                            🗑️
                        </button>
                    </div>
                `).join('')}
            </div>
        `;
    }

    renderHotspots() {
        const hotspots = [
            { fn: 'fetchProductData', time: 245, calls: 12 },
            { fn: 'parseDOM', time: 180, calls: 8 },
            { fn: 'waitForSelector', time: 156, calls: 24 },
            { fn: 'fillForm', time: 89, calls: 6 },
            { fn: 'clickButton', time: 45, calls: 15 }
        ];

        return hotspots.map((h, i) => {
            const barWidth = (h.time / hotspots[0].time) * 100;
            return `
                <div style="margin-bottom: 0.75rem;">
                    <div style="display: flex; justify-content: space-between; margin-bottom: 0.25rem;">
                        <span style="font-family: monospace; font-size: 0.85rem;">${h.fn}()</span>
                        <span style="color: var(--text-tertiary); font-size: 0.8rem;">${h.time}ms (${h.calls} appels)</span>
                    </div>
                    <div style="height: 8px; background: var(--bg-tertiary); border-radius: 4px; overflow: hidden;">
                        <div style="height: 100%; width: ${barWidth}%; background: ${i === 0 ? 'var(--danger)' : i === 1 ? 'var(--warning)' : 'var(--primary)'}; border-radius: 4px;"></div>
                    </div>
                </div>
            `;
        }).join('');
    }

    afterRender() {
        window.profilerSection = this;
        this.initializeChart();
    }

    initializeChart() {
        const canvas = document.getElementById('timeline-canvas');
        if (!canvas || !window.Chart) return;

        const ctx = canvas.getContext('2d');
        this.chart = new Chart(ctx, {
            type: 'line',
            data: {
                labels: [],
                datasets: [
                    {
                        label: 'CPU %',
                        data: [],
                        borderColor: '#ef4444',
                        tension: 0.4,
                        fill: false
                    },
                    {
                        label: 'Memory MB',
                        data: [],
                        borderColor: '#10b981',
                        tension: 0.4,
                        fill: false
                    }
                ]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { position: 'top' }
                },
                scales: {
                    y: { beginAtZero: true }
                }
            }
        });
    }

    async toggleRecording() {
        if (this.isRecording) {
            await this.stopRecording();
        } else {
            await this.startRecording();
        }
    }

    async startRecording() {
        const options = {
            cpu: document.getElementById('profile-cpu')?.checked ?? true,
            memory: document.getElementById('profile-memory')?.checked ?? true,
            network: document.getElementById('profile-network')?.checked ?? true,
            rendering: document.getElementById('profile-rendering')?.checked ?? false
        };

        try {
            await this.apiPost('/api/profiler/start', options);
            this.isRecording = true;
            this.startRealtimeUpdates();
            this.refresh();
        } catch (e) {
            this.showNotification('error', e.message);
        }
    }

    async stopRecording() {
        try {
            const response = await this.apiPost('/api/profiler/stop');
            this.isRecording = false;
            this.stopRealtimeUpdates();
            
            if (response.profile) {
                this.profiles.unshift(response.profile);
            }
            
            this.refresh();
            this.showNotification('success', 'Profil enregistré');
        } catch (e) {
            this.showNotification('error', e.message);
        }
    }

    startRealtimeUpdates() {
        this.realtimeInterval = setInterval(async () => {
            try {
                const stats = await this.apiGet('/api/profiler/realtime');
                
                document.getElementById('stat-cpu').textContent = `${stats.cpu || 0}%`;
                document.getElementById('stat-memory').textContent = `${stats.memory || 0} MB`;
                document.getElementById('stat-fps').textContent = stats.fps || 0;
                document.getElementById('stat-requests').textContent = stats.requests || 0;

                if (this.chart) {
                    const now = new Date().toLocaleTimeString();
                    this.chart.data.labels.push(now);
                    this.chart.data.datasets[0].data.push(stats.cpu || 0);
                    this.chart.data.datasets[1].data.push(stats.memory || 0);
                    
                    if (this.chart.data.labels.length > 30) {
                        this.chart.data.labels.shift();
                        this.chart.data.datasets.forEach(ds => ds.data.shift());
                    }
                    
                    this.chart.update('none');
                }
            } catch (e) {
                console.error('Realtime update error:', e);
            }
        }, 1000);
    }

    stopRealtimeUpdates() {
        if (this.realtimeInterval) {
            clearInterval(this.realtimeInterval);
            this.realtimeInterval = null;
        }
    }

    async takeSnapshot() {
        try {
            const response = await this.apiPost('/api/profiler/snapshot');
            if (response.profile) {
                this.profiles.unshift(response.profile);
                this.refresh();
                this.showNotification('success', 'Snapshot créé');
            }
        } catch (e) {
            this.showNotification('error', e.message);
        }
    }

    viewProfile(index) {
        const profile = this.profiles[index];
        if (!profile) return;

        const analysisCard = document.getElementById('profile-analysis');
        const content = document.getElementById('analysis-content');
        
        if (analysisCard && content) {
            analysisCard.style.display = 'block';
            content.innerHTML = `
                <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 1rem; margin-bottom: 1rem;">
                    <div style="padding: 1rem; background: var(--bg-tertiary); border-radius: 8px;">
                        <div style="font-size: 1.5rem; font-weight: bold; color: var(--primary);">${profile.duration || 0}ms</div>
                        <div style="color: var(--text-secondary);">Durée totale</div>
                    </div>
                    <div style="padding: 1rem; background: var(--bg-tertiary); border-radius: 8px;">
                        <div style="font-size: 1.5rem; font-weight: bold; color: var(--danger);">${profile.peakCpu || 0}%</div>
                        <div style="color: var(--text-secondary);">CPU max</div>
                    </div>
                    <div style="padding: 1rem; background: var(--bg-tertiary); border-radius: 8px;">
                        <div style="font-size: 1.5rem; font-weight: bold; color: var(--success);">${profile.peakMemory || 0} MB</div>
                        <div style="color: var(--text-secondary);">Mémoire max</div>
                    </div>
                </div>
                <pre style="background: var(--bg-tertiary); padding: 1rem; border-radius: 8px; overflow-x: auto; font-size: 0.8rem;">${JSON.stringify(profile, null, 2)}</pre>
            `;
        }
    }

    exportProfile(index) {
        const profile = this.profiles[index];
        if (!profile) return;

        const blob = new Blob([JSON.stringify(profile, null, 2)], { type: 'application/json' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `profile-${new Date().toISOString().slice(0, 10)}.json`;
        a.click();
        URL.revokeObjectURL(url);
    }

    deleteProfile(index) {
        this.profiles.splice(index, 1);
        this.refresh();
    }

    clearProfiles() {
        if (confirm('Supprimer tous les profils ?')) {
            this.profiles = [];
            this.refresh();
        }
    }

    destroy() {
        this.stopRealtimeUpdates();
        if (this.chart) {
            this.chart.destroy();
        }
        super.destroy && super.destroy();
    }
}

// Auto-register
if (window.SectionRegistry) {
    window.SectionRegistry.register('profiler', ProfilerSection);
}

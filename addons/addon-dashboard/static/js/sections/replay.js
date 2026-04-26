/**
 * Replay Section - Replay de sessions enregistrées
 * Permet de rejouer des sessions de navigation pour debug
 * @extends SectionBase
 */

class ReplaySection extends SectionBase {
    constructor(container) {
        super(container, 'replay', {
            autoRefresh: false
        });
        this.recordings = [];
        this.currentRecording = null;
        this.isPlaying = false;
        this.playbackSpeed = 1;
        this.currentStep = 0;
    }

    async loadData() {
        try {
            const response = await this.apiGet('/api/replay/recordings');
            this.recordings = response.recordings || [];
        } catch (e) {
            this.recordings = [];
        }
    }

    renderContent() {
        return `
            <div class="replay-container" style="display: grid; gap: 1.5rem;">
                <!-- Player Controls -->
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">🔄 Replay de Sessions</div>
                        <div style="display: flex; gap: 0.5rem;">
                            <button class="btn btn-small btn-primary" onclick="window.replaySection.importRecording()">
                                📥 Importer
                            </button>
                            <button class="btn btn-small btn-secondary" onclick="window.replaySection.refresh()">
                                🔄 Actualiser
                            </button>
                        </div>
                    </div>
                    <div class="card-body">
                        <!-- Player -->
                        <div id="replay-player" style="background: var(--bg-tertiary); border-radius: 8px; padding: 1.5rem; margin-bottom: 1rem;">
                            ${this.currentRecording ? this.renderPlayer() : this.renderEmptyPlayer()}
                        </div>

                        <!-- Recordings List -->
                        <h4 style="margin: 1rem 0;">📁 Enregistrements disponibles</h4>
                        ${this.renderRecordingsList()}
                    </div>
                </div>

                <!-- Timeline / Steps -->
                ${this.currentRecording ? this.renderTimeline() : ''}

                <!-- Event Details -->
                ${this.currentRecording ? this.renderEventDetails() : ''}
            </div>
        `;
    }

    renderEmptyPlayer() {
        return `
            <div style="text-align: center; padding: 2rem; color: var(--text-tertiary);">
                <div style="font-size: 3rem; margin-bottom: 1rem;">🎬</div>
                <p>Sélectionnez un enregistrement pour le rejouer</p>
            </div>
        `;
    }

    renderPlayer() {
        const r = this.currentRecording;
        return `
            <div style="display: flex; flex-direction: column; gap: 1rem;">
                <!-- Info -->
                <div style="display: flex; justify-content: space-between; align-items: center;">
                    <div>
                        <h3 style="margin: 0;">${this.escapeHtml(r.name)}</h3>
                        <span style="color: var(--text-tertiary); font-size: 0.85rem;">
                            ${new Date(r.timestamp).toLocaleString()} • ${r.steps?.length || 0} étapes • ${this.formatDuration(r.duration)}
                        </span>
                    </div>
                    <span class="badge ${this.isPlaying ? 'badge-success' : 'badge-secondary'}">
                        ${this.isPlaying ? '▶️ En cours' : '⏹️ Arrêté'}
                    </span>
                </div>

                <!-- Progress Bar -->
                <div style="position: relative;">
                    <div style="height: 8px; background: var(--bg-secondary); border-radius: 4px; overflow: hidden;">
                        <div id="replay-progress" style="height: 100%; width: ${(this.currentStep / (r.steps?.length || 1)) * 100}%; background: var(--primary); transition: width 0.3s;"></div>
                    </div>
                    <div style="display: flex; justify-content: space-between; margin-top: 0.25rem; font-size: 0.75rem; color: var(--text-tertiary);">
                        <span>Étape ${this.currentStep + 1} / ${r.steps?.length || 0}</span>
                        <span id="replay-time">0:00 / ${this.formatDuration(r.duration)}</span>
                    </div>
                </div>

                <!-- Controls -->
                <div style="display: flex; align-items: center; justify-content: center; gap: 0.5rem;">
                    <button class="btn btn-secondary" onclick="window.replaySection.goToStart()">⏮️</button>
                    <button class="btn btn-secondary" onclick="window.replaySection.stepBack()">⏪</button>
                    <button class="btn ${this.isPlaying ? 'btn-warning' : 'btn-primary'}" onclick="window.replaySection.togglePlay()" style="width: 80px;">
                        ${this.isPlaying ? '⏸️ Pause' : '▶️ Play'}
                    </button>
                    <button class="btn btn-secondary" onclick="window.replaySection.stepForward()">⏩</button>
                    <button class="btn btn-secondary" onclick="window.replaySection.goToEnd()">⏭️</button>
                    
                    <div style="width: 1px; height: 24px; background: var(--border-color); margin: 0 0.5rem;"></div>
                    
                    <!-- Speed -->
                    <select id="replay-speed" class="form-control" style="width: 80px;" onchange="window.replaySection.setSpeed(this.value)">
                        <option value="0.25" ${this.playbackSpeed === 0.25 ? 'selected' : ''}>0.25x</option>
                        <option value="0.5" ${this.playbackSpeed === 0.5 ? 'selected' : ''}>0.5x</option>
                        <option value="1" ${this.playbackSpeed === 1 ? 'selected' : ''}>1x</option>
                        <option value="2" ${this.playbackSpeed === 2 ? 'selected' : ''}>2x</option>
                        <option value="4" ${this.playbackSpeed === 4 ? 'selected' : ''}>4x</option>
                    </select>
                </div>
            </div>
        `;
    }

    renderRecordingsList() {
        if (this.recordings.length === 0) {
            return '<div style="color: var(--text-tertiary); text-align: center; padding: 1rem;">Aucun enregistrement disponible</div>';
        }

        return `
            <div style="display: grid; gap: 0.5rem; max-height: 300px; overflow-y: auto;">
                ${this.recordings.map((r, i) => `
                    <div class="recording-item ${this.currentRecording?.id === r.id ? 'active' : ''}" 
                         style="display: flex; align-items: center; gap: 1rem; padding: 0.75rem; background: ${this.currentRecording?.id === r.id ? 'var(--primary)' : 'var(--bg-tertiary)'}; color: ${this.currentRecording?.id === r.id ? 'white' : 'inherit'}; border-radius: 8px; cursor: pointer;"
                         onclick="window.replaySection.selectRecording(${i})">
                        <span style="font-size: 1.5rem;">${this.getRecordingIcon(r.type)}</span>
                        <div style="flex: 1;">
                            <div style="font-weight: 500;">${this.escapeHtml(r.name)}</div>
                            <div style="font-size: 0.8rem; opacity: 0.8;">
                                ${new Date(r.timestamp).toLocaleString()} • ${r.steps?.length || 0} étapes
                            </div>
                        </div>
                        <span style="font-size: 0.85rem;">${this.formatDuration(r.duration)}</span>
                        <button class="btn btn-small ${this.currentRecording?.id === r.id ? 'btn-secondary' : 'btn-danger'}" 
                                onclick="event.stopPropagation(); window.replaySection.deleteRecording(${i})">
                            🗑️
                        </button>
                    </div>
                `).join('')}
            </div>
        `;
    }

    renderTimeline() {
        const r = this.currentRecording;
        if (!r?.steps) return '';

        return `
            <div class="card">
                <div class="card-header">
                    <div class="card-title">📍 Timeline des Événements</div>
                </div>
                <div class="card-body" style="max-height: 300px; overflow-y: auto;">
                    <div style="display: flex; flex-direction: column; gap: 0.25rem;">
                        ${r.steps.map((step, i) => `
                            <div class="timeline-step ${i === this.currentStep ? 'active' : ''} ${i < this.currentStep ? 'completed' : ''}"
                                 style="display: flex; align-items: center; gap: 0.75rem; padding: 0.5rem; background: ${i === this.currentStep ? 'rgba(37, 99, 235, 0.1)' : 'transparent'}; border-radius: 6px; cursor: pointer; border-left: 3px solid ${i === this.currentStep ? 'var(--primary)' : i < this.currentStep ? 'var(--success)' : 'var(--border-color)'};"
                                 onclick="window.replaySection.goToStep(${i})">
                                <span style="width: 24px; text-align: center;">${this.getStepIcon(step.type)}</span>
                                <div style="flex: 1;">
                                    <span style="font-weight: 500; font-size: 0.85rem;">${this.getStepLabel(step)}</span>
                                    ${step.selector ? `<code style="margin-left: 0.5rem; font-size: 0.75rem; color: var(--text-tertiary);">${this.escapeHtml(step.selector.substring(0, 30))}</code>` : ''}
                                </div>
                                <span style="font-size: 0.75rem; color: var(--text-tertiary);">${step.timestamp ? new Date(step.timestamp).toLocaleTimeString() : ''}</span>
                            </div>
                        `).join('')}
                    </div>
                </div>
            </div>
        `;
    }

    renderEventDetails() {
        const r = this.currentRecording;
        if (!r?.steps || !r.steps[this.currentStep]) return '';

        const step = r.steps[this.currentStep];
        return `
            <div class="card">
                <div class="card-header">
                    <div class="card-title">🔍 Détails de l'Étape ${this.currentStep + 1}</div>
                </div>
                <div class="card-body">
                    <pre style="background: var(--bg-tertiary); padding: 1rem; border-radius: 8px; overflow-x: auto; font-size: 0.85rem;">${JSON.stringify(step, null, 2)}</pre>
                </div>
            </div>
        `;
    }

    getRecordingIcon(type) {
        const icons = {
            checkout: '🛒',
            login: '🔐',
            form: '📝',
            navigation: '🧭',
            default: '🎬'
        };
        return icons[type] || icons.default;
    }

    getStepIcon(type) {
        const icons = {
            click: '👆',
            type: '⌨️',
            navigate: '🧭',
            wait: '⏳',
            screenshot: '📸',
            scroll: '📜',
            hover: '🖱️',
            select: '📋',
            submit: '✅',
            default: '▪️'
        };
        return icons[type] || icons.default;
    }

    getStepLabel(step) {
        switch (step.type) {
            case 'click': return `Click`;
            case 'type': return `Type: "${(step.text || '').substring(0, 20)}..."`;
            case 'navigate': return `Navigate: ${step.url || ''}`;
            case 'wait': return `Wait ${step.timeout || 0}ms`;
            case 'screenshot': return `Screenshot`;
            case 'scroll': return `Scroll`;
            case 'hover': return `Hover`;
            case 'select': return `Select: ${step.value || ''}`;
            case 'submit': return `Submit form`;
            default: return step.type || 'Unknown';
        }
    }

    formatDuration(ms) {
        if (!ms) return '0:00';
        const seconds = Math.floor(ms / 1000);
        const minutes = Math.floor(seconds / 60);
        const secs = seconds % 60;
        return `${minutes}:${secs.toString().padStart(2, '0')}`;
    }

    afterRender() {
        window.replaySection = this;
    }

    selectRecording(index) {
        this.currentRecording = this.recordings[index];
        this.currentStep = 0;
        this.isPlaying = false;
        this.refresh();
    }

    togglePlay() {
        if (this.isPlaying) {
            this.pause();
        } else {
            this.play();
        }
    }

    async play() {
        if (!this.currentRecording) return;
        
        this.isPlaying = true;
        this.refresh();

        try {
            await this.apiPost('/api/replay/play', {
                id: this.currentRecording.id,
                speed: this.playbackSpeed,
                fromStep: this.currentStep
            });
            
            this.startPlaybackUpdates();
        } catch (e) {
            this.showNotification('error', e.message);
            this.isPlaying = false;
            this.refresh();
        }
    }

    pause() {
        this.isPlaying = false;
        this.stopPlaybackUpdates();
        this.apiPost('/api/replay/pause').catch(() => {});
        this.refresh();
    }

    startPlaybackUpdates() {
        this.playbackInterval = setInterval(async () => {
            try {
                const status = await this.apiGet('/api/replay/status');
                this.currentStep = status.currentStep || 0;
                this.isPlaying = status.isPlaying || false;
                
                const progress = document.getElementById('replay-progress');
                if (progress && this.currentRecording?.steps) {
                    progress.style.width = `${(this.currentStep / this.currentRecording.steps.length) * 100}%`;
                }
                
                if (!this.isPlaying) {
                    this.stopPlaybackUpdates();
                    this.refresh();
                }
            } catch (e) {
                this.stopPlaybackUpdates();
            }
        }, 500);
    }

    stopPlaybackUpdates() {
        if (this.playbackInterval) {
            clearInterval(this.playbackInterval);
            this.playbackInterval = null;
        }
    }

    stepForward() {
        if (!this.currentRecording?.steps) return;
        if (this.currentStep < this.currentRecording.steps.length - 1) {
            this.currentStep++;
            this.refresh();
        }
    }

    stepBack() {
        if (this.currentStep > 0) {
            this.currentStep--;
            this.refresh();
        }
    }

    goToStart() {
        this.currentStep = 0;
        this.refresh();
    }

    goToEnd() {
        if (this.currentRecording?.steps) {
            this.currentStep = this.currentRecording.steps.length - 1;
            this.refresh();
        }
    }

    goToStep(index) {
        this.currentStep = index;
        this.refresh();
    }

    setSpeed(speed) {
        this.playbackSpeed = parseFloat(speed);
    }

    async importRecording() {
        const input = document.createElement('input');
        input.type = 'file';
        input.accept = '.json,.har';
        
        input.onchange = async (e) => {
            const file = e.target.files[0];
            if (!file) return;
            
            try {
                const content = await file.text();
                const recording = JSON.parse(content);
                
                await this.apiPost('/api/replay/import', recording);
                this.showNotification('success', 'Enregistrement importé');
                this.loadData();
                this.refresh();
            } catch (err) {
                this.showNotification('error', `Erreur d'import: ${err.message}`);
            }
        };
        
        input.click();
    }

    deleteRecording(index) {
        if (!confirm('Supprimer cet enregistrement ?')) return;
        
        this.recordings.splice(index, 1);
        if (this.currentRecording && !this.recordings.find(r => r.id === this.currentRecording.id)) {
            this.currentRecording = null;
        }
        this.refresh();
    }

    async refresh() {
        await this.loadData();
        this.render();
    }

    destroy() {
        this.stopPlaybackUpdates();
        super.destroy && super.destroy();
    }
}

// Auto-register
if (window.SectionRegistry) {
    window.SectionRegistry.register('replay', ReplaySection);
}

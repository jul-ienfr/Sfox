/**
 * Section Video - Addon Video Recording
 * Enregistrement vidéo des sessions de checkout
 * 
 * @extends SectionBase
 */

class VideoSection extends SectionBase {
    constructor(container) {
        super(container, 'video', {
            autoRefresh: false
        });
        this.recording = false;
        this.recordings = [];
    }

    async init() {
        await this.render();
        await this.loadRecordings();
        this.setupEventListeners();
    }

    async render() {
        this.container.innerHTML = `
            <div class="card">
                <div class="card-header">
                    <div class="card-title">🎥 Enregistrement Vidéo</div>
                    <span id="recording-status" class="card-badge badge-secondary">● Arrêté</span>
                </div>
                <div class="card-body">
                    <p class="mb-2">Enregistrez vos sessions de checkout en vidéo pour analyse.</p>
                    
                    <div class="form-group">
                        <label>Qualité</label>
                        <select id="video-quality" class="form-control">
                            <option value="720p">720p (HD)</option>
                            <option value="1080p" selected>1080p (Full HD)</option>
                            <option value="1440p">1440p (2K)</option>
                            <option value="2160p">2160p (4K)</option>
                        </select>
                    </div>

                    <div class="form-group">
                        <label>FPS</label>
                        <select id="video-fps" class="form-control">
                            <option value="15">15 FPS</option>
                            <option value="30" selected>30 FPS</option>
                            <option value="60">60 FPS</option>
                        </select>
                    </div>

                    <div class="form-group">
                        <label>
                            <input type="checkbox" id="video-audio" checked>
                            Enregistrer l'audio système
                        </label>
                    </div>

                    <div class="btn-group">
                        <button id="start-recording-btn" class="btn btn-success">
                            ● Démarrer
                        </button>
                        <button id="stop-recording-btn" class="btn btn-danger" disabled>
                            ■ Arrêter
                        </button>
                    </div>
                </div>
            </div>

            <div class="card">
                <div class="card-header">
                    <div class="card-title">📁 Enregistrements</div>
                    <button class="btn btn-secondary btn-sm" id="refresh-recordings">🔄</button>
                </div>
                <div class="card-body">
                    <div id="video-list" class="text-muted">
                        Chargement...
                    </div>
                </div>
            </div>
        `;
    }

    setupEventListeners() {
        this.$('#start-recording-btn')?.addEventListener('click', () => {
            this.startRecording();
        });

        this.$('#stop-recording-btn')?.addEventListener('click', () => {
            this.stopRecording();
        });

        this.$('#refresh-recordings')?.addEventListener('click', () => {
            this.loadRecordings();
        });

        // Delegate events for video actions
        this.delegate('click', '[data-action]', (e, target) => {
            const videoItem = target.closest('[data-video-id]');
            const videoId = videoItem?.dataset.videoId;

            switch (target.dataset.action) {
                case 'play-video':
                    this.playVideo(videoId);
                    break;
                case 'download-video':
                    this.downloadVideo(videoId);
                    break;
                case 'delete-video':
                    this.deleteVideo(videoId);
                    break;
            }
        });
    }

    async loadRecordings() {
        const videoList = this.$('#video-list');
        if (!videoList) return;

        try {
            const data = await this.apiGet('/api/video/recordings');
            this.recordings = data.recordings || [];
            this.renderRecordings();
        } catch (error) {
            console.warn('API non disponible, affichage vide');
            this.recordings = [];
            this.renderRecordings();
        }
    }

    renderRecordings() {
        const videoList = this.$('#video-list');
        if (!videoList) return;

        if (this.recordings.length === 0) {
            videoList.innerHTML = '<div class="empty-state">Aucun enregistrement disponible</div>';
            return;
        }

        videoList.innerHTML = this.recordings.map(video => `
            <div class="video-item" data-video-id="${this.escapeHtml(video.id)}" 
                 style="border: 1px solid var(--border-color); border-radius: var(--border-radius); padding: 1rem; margin-bottom: 0.5rem;">
                <div style="display: flex; justify-content: space-between; align-items: center;">
                    <div>
                        <strong>${this.escapeHtml(video.name)}</strong>
                        <p class="text-muted mb-0" style="font-size: 0.85rem;">
                            Durée: ${this.formatDuration(video.duration)} • 
                            Taille: ${this.formatSize(video.size)} •
                            ${this.formatDate(video.created_at)}
                        </p>
                    </div>
                    <div class="btn-group">
                        <button class="btn btn-small btn-secondary" data-action="play-video">▶ Lire</button>
                        <button class="btn btn-small btn-secondary" data-action="download-video">⬇ Télécharger</button>
                        <button class="btn btn-small btn-danger" data-action="delete-video">🗑️</button>
                    </div>
                </div>
            </div>
        `).join('');
    }

    formatDuration(seconds) {
        if (!seconds) return '--:--';
        const mins = Math.floor(seconds / 60);
        const secs = Math.floor(seconds % 60);
        return `${mins}:${secs.toString().padStart(2, '0')}`;
    }

    formatSize(bytes) {
        if (!bytes) return 'N/A';
        if (bytes < 1024) return bytes + ' B';
        if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
        return (bytes / 1024 / 1024).toFixed(1) + ' MB';
    }

    async startRecording() {
        const quality = this.$('#video-quality')?.value;
        const fps = this.$('#video-fps')?.value;
        const audio = this.$('#video-audio')?.checked;

        try {
            await this.apiPost('/api/video/start', { quality, fps, audio });
            this.recording = true;
            this.updateRecordingUI(true);
            this.showSuccess('Enregistrement démarré');
        } catch (error) {
            console.warn('API non disponible, simulation');
            this.recording = true;
            this.updateRecordingUI(true);
            this.showSuccess('Enregistrement démarré (simulation)');
        }
    }

    async stopRecording() {
        try {
            const data = await this.apiPost('/api/video/stop');
            this.recording = false;
            this.updateRecordingUI(false);
            this.showSuccess('Enregistrement arrêté');
            
            // Add new recording to list
            if (data.recording) {
                this.recordings.unshift(data.recording);
                this.renderRecordings();
            } else {
                await this.loadRecordings();
            }
        } catch (error) {
            console.warn('API non disponible, simulation');
            this.recording = false;
            this.updateRecordingUI(false);
            
            // Simulate adding a recording
            const timestamp = new Date().toISOString().split('T')[0];
            this.recordings.unshift({
                id: 'sim_' + Date.now(),
                name: `checkout_${timestamp}.mp4`,
                duration: Math.floor(Math.random() * 300) + 60,
                size: Math.floor(Math.random() * 50000000) + 10000000,
                created_at: new Date().toISOString()
            });
            this.renderRecordings();
            this.showSuccess('Enregistrement arrêté (simulation)');
        }
    }

    updateRecordingUI(isRecording) {
        const startBtn = this.$('#start-recording-btn');
        const stopBtn = this.$('#stop-recording-btn');
        const status = this.$('#recording-status');

        if (startBtn) startBtn.disabled = isRecording;
        if (stopBtn) stopBtn.disabled = !isRecording;
        if (status) {
            status.textContent = isRecording ? '● En cours' : '● Arrêté';
            status.className = `card-badge ${isRecording ? 'badge-danger' : 'badge-secondary'}`;
        }
    }

    async playVideo(videoId) {
        if (!videoId) return;
        
        try {
            const data = await this.apiGet(`/api/video/recordings/${videoId}/url`);
            if (data.url) {
                window.open(data.url, '_blank');
            }
        } catch (error) {
            this.showInfo('Lecture vidéo non disponible');
        }
    }

    async downloadVideo(videoId) {
        if (!videoId) return;
        
        try {
            const response = await fetch(`/api/video/recordings/${videoId}/download`);
            const blob = await response.blob();
            
            const video = this.recordings.find(v => v.id === videoId);
            const url = window.URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = video?.name || 'recording.mp4';
            a.click();
            window.URL.revokeObjectURL(url);
        } catch (error) {
            this.showToastError('Erreur téléchargement');
        }
    }

    async deleteVideo(videoId) {
        if (!videoId || !confirm('Supprimer cet enregistrement ?')) return;

        try {
            await this.apiDelete(`/api/video/recordings/${videoId}`);
            this.recordings = this.recordings.filter(v => v.id !== videoId);
            this.renderRecordings();
            this.showSuccess('Enregistrement supprimé');
        } catch (error) {
            // Simulation fallback
            this.recordings = this.recordings.filter(v => v.id !== videoId);
            this.renderRecordings();
            this.showSuccess('Enregistrement supprimé');
        }
    }
}

// Export pour utilisation globale
window.VideoSection = VideoSection;

if (typeof module !== 'undefined' && module.exports) {
    module.exports = VideoSection;
}

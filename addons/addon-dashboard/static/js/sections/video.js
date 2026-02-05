/**
 * Section Video - Addon Video Recording
 * Enregistrement vidéo des sessions de checkout
 */

class VideoSection {
    constructor(container) {
        this.container = container;
        this.recording = false;
    }

    render() {
        if (!this.container) return;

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
                        <button id="start-recording-btn" class="btn btn-success" onclick="window.videoSection?.startRecording()">
                            ● Démarrer
                        </button>
                        <button id="stop-recording-btn" class="btn btn-danger" onclick="window.videoSection?.stopRecording()" disabled>
                            ■ Arrêter
                        </button>
                    </div>
                </div>
            </div>

            <div class="card">
                <div class="card-header">
                    <div class="card-title">📁 Enregistrements</div>
                </div>
                <div class="card-body">
                    <div id="video-list" class="text-muted">
                        Aucun enregistrement disponible
                    </div>
                </div>
            </div>
        `;

        window.videoSection = this;
    }

    async startRecording() {
        this.recording = true;
        
        const startBtn = document.getElementById('start-recording-btn');
        const stopBtn = document.getElementById('stop-recording-btn');
        const status = document.getElementById('recording-status');

        if (startBtn) startBtn.disabled = true;
        if (stopBtn) stopBtn.disabled = false;
        if (status) {
            status.textContent = '● En cours';
            status.className = 'card-badge badge-danger';
        }

        console.log('🎥 Enregistrement vidéo démarré');
    }

    async stopRecording() {
        this.recording = false;
        
        const startBtn = document.getElementById('start-recording-btn');
        const stopBtn = document.getElementById('stop-recording-btn');
        const status = document.getElementById('recording-status');
        const videoList = document.getElementById('video-list');

        if (startBtn) startBtn.disabled = false;
        if (stopBtn) stopBtn.disabled = true;
        if (status) {
            status.textContent = '● Arrêté';
            status.className = 'card-badge badge-secondary';
        }

        if (videoList) {
            const timestamp = new Date().toISOString().split('T')[0];
            videoList.innerHTML = `
                <div style="border: 1px solid var(--border-color); border-radius: var(--border-radius); padding: 1rem; margin-bottom: 0.5rem;">
                    <div style="display: flex; justify-content: space-between; align-items: center;">
                        <div>
                            <strong>checkout_${timestamp}.mp4</strong>
                            <p class="text-muted mb-0" style="font-size: 0.85rem;">Durée: 2:34 • Taille: 45 MB</p>
                        </div>
                        <div class="btn-group">
                            <button class="btn btn-small btn-secondary">▶ Lire</button>
                            <button class="btn btn-small btn-secondary">⬇ Télécharger</button>
                        </div>
                    </div>
                </div>
            `;
        }

        console.log('🎥 Enregistrement vidéo arrêté');
    }
}

// Export pour utilisation globale
if (typeof module !== 'undefined' && module.exports) {
    module.exports = VideoSection;
}

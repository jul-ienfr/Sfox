/**
 * Screenshots Diff Section - Comparaison de screenshots
 * Permet de comparer visuellement des captures d'écran
 * @extends SectionBase
 */

class ScreenshotsDiffSection extends SectionBase {
    constructor(container) {
        super(container, 'screenshots-diff', {
            autoRefresh: false
        });
        this.screenshots = [];
        this.leftImage = null;
        this.rightImage = null;
        this.diffMode = 'slider'; // slider, side-by-side, overlay, difference
    }

    async loadData() {
        try {
            const response = await this.apiGet('/api/screenshots/list');
            this.screenshots = response.screenshots || [];
        } catch (e) {
            this.screenshots = [];
        }
    }

    renderContent() {
        return `
            <div class="screenshots-diff-container" style="display: grid; gap: 1.5rem;">
                <!-- Toolbar -->
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">🖼️ Comparaison de Screenshots</div>
                    </div>
                    <div class="card-body">
                        <div style="display: grid; grid-template-columns: 1fr auto 1fr; gap: 1rem; align-items: end;">
                            <!-- Left Image Select -->
                            <div class="form-group" style="margin-bottom: 0;">
                                <label>Image de gauche (référence)</label>
                                <select id="left-image-select" class="form-control" onchange="window.screenshotsDiffSection.selectLeft(this.value)">
                                    <option value="">-- Sélectionner --</option>
                                    ${this.screenshots.map(s => `<option value="${s.id}" ${this.leftImage?.id === s.id ? 'selected' : ''}>${this.escapeHtml(s.name)}</option>`).join('')}
                                </select>
                            </div>

                            <!-- VS -->
                            <div style="font-size: 1.5rem; font-weight: bold; color: var(--text-tertiary); padding-bottom: 0.5rem;">VS</div>

                            <!-- Right Image Select -->
                            <div class="form-group" style="margin-bottom: 0;">
                                <label>Image de droite (comparaison)</label>
                                <select id="right-image-select" class="form-control" onchange="window.screenshotsDiffSection.selectRight(this.value)">
                                    <option value="">-- Sélectionner --</option>
                                    ${this.screenshots.map(s => `<option value="${s.id}" ${this.rightImage?.id === s.id ? 'selected' : ''}>${this.escapeHtml(s.name)}</option>`).join('')}
                                </select>
                            </div>
                        </div>

                        <!-- Mode Selection -->
                        <div style="display: flex; gap: 0.5rem; margin-top: 1rem; flex-wrap: wrap;">
                            <span style="color: var(--text-secondary); padding: 0.5rem 0;">Mode:</span>
                            ${['slider', 'side-by-side', 'overlay', 'difference'].map(mode => `
                                <button class="btn btn-small ${this.diffMode === mode ? 'btn-primary' : 'btn-secondary'}" 
                                        onclick="window.screenshotsDiffSection.setMode('${mode}')">
                                    ${this.getModeIcon(mode)} ${this.getModeLabel(mode)}
                                </button>
                            `).join('')}
                            <div style="flex: 1;"></div>
                            <button class="btn btn-small btn-secondary" onclick="window.screenshotsDiffSection.uploadImage()">
                                📤 Upload
                            </button>
                            <button class="btn btn-small btn-secondary" onclick="window.screenshotsDiffSection.takeScreenshot()">
                                📸 Capture
                            </button>
                        </div>
                    </div>
                </div>

                <!-- Comparison View -->
                <div class="card">
                    <div class="card-body" style="padding: 0; overflow: hidden;">
                        <div id="diff-container" style="position: relative; min-height: 400px; background: var(--bg-tertiary);">
                            ${this.renderComparison()}
                        </div>
                    </div>
                </div>

                <!-- Diff Stats -->
                ${this.leftImage && this.rightImage ? this.renderDiffStats() : ''}

                <!-- Screenshots Library -->
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">📚 Bibliothèque de Screenshots</div>
                        <span class="card-badge">${this.screenshots.length}</span>
                    </div>
                    <div class="card-body">
                        ${this.renderLibrary()}
                    </div>
                </div>
            </div>
        `;
    }

    getModeIcon(mode) {
        const icons = { slider: '↔️', 'side-by-side': '⬛⬜', overlay: '🔲', difference: '🔍' };
        return icons[mode] || '';
    }

    getModeLabel(mode) {
        const labels = { slider: 'Slider', 'side-by-side': 'Côte à côte', overlay: 'Overlay', difference: 'Différence' };
        return labels[mode] || mode;
    }

    renderComparison() {
        if (!this.leftImage || !this.rightImage) {
            return `
                <div style="display: flex; align-items: center; justify-content: center; height: 400px; color: var(--text-tertiary);">
                    <div style="text-align: center;">
                        <div style="font-size: 3rem; margin-bottom: 1rem;">🖼️</div>
                        <p>Sélectionnez deux images à comparer</p>
                    </div>
                </div>
            `;
        }

        switch (this.diffMode) {
            case 'slider':
                return this.renderSliderMode();
            case 'side-by-side':
                return this.renderSideBySideMode();
            case 'overlay':
                return this.renderOverlayMode();
            case 'difference':
                return this.renderDifferenceMode();
            default:
                return this.renderSliderMode();
        }
    }

    renderSliderMode() {
        return `
            <div class="slider-compare" style="position: relative; width: 100%; height: 500px; overflow: hidden;">
                <img src="${this.leftImage.url}" style="position: absolute; top: 0; left: 0; width: 100%; height: 100%; object-fit: contain;">
                <div id="slider-overlay" style="position: absolute; top: 0; left: 0; width: 50%; height: 100%; overflow: hidden;">
                    <img src="${this.rightImage.url}" style="position: absolute; top: 0; left: 0; width: 200%; height: 100%; object-fit: contain;">
                </div>
                <div id="slider-handle" style="position: absolute; top: 0; left: 50%; transform: translateX(-50%); width: 4px; height: 100%; background: var(--primary); cursor: ew-resize;">
                    <div style="position: absolute; top: 50%; left: 50%; transform: translate(-50%, -50%); width: 40px; height: 40px; background: var(--primary); border-radius: 50%; display: flex; align-items: center; justify-content: center; color: white; font-weight: bold;">↔</div>
                </div>
            </div>
        `;
    }

    renderSideBySideMode() {
        return `
            <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 2px; height: 500px;">
                <div style="position: relative; background: #1a1a1a; overflow: hidden;">
                    <img src="${this.leftImage.url}" style="width: 100%; height: 100%; object-fit: contain;">
                    <span style="position: absolute; top: 10px; left: 10px; background: rgba(0,0,0,0.7); color: white; padding: 4px 8px; border-radius: 4px; font-size: 0.8rem;">Référence</span>
                </div>
                <div style="position: relative; background: #1a1a1a; overflow: hidden;">
                    <img src="${this.rightImage.url}" style="width: 100%; height: 100%; object-fit: contain;">
                    <span style="position: absolute; top: 10px; left: 10px; background: rgba(0,0,0,0.7); color: white; padding: 4px 8px; border-radius: 4px; font-size: 0.8rem;">Comparaison</span>
                </div>
            </div>
        `;
    }

    renderOverlayMode() {
        return `
            <div style="position: relative; width: 100%; height: 500px;">
                <img src="${this.leftImage.url}" style="position: absolute; top: 0; left: 0; width: 100%; height: 100%; object-fit: contain;">
                <img src="${this.rightImage.url}" id="overlay-image" style="position: absolute; top: 0; left: 0; width: 100%; height: 100%; object-fit: contain; opacity: 0.5; mix-blend-mode: difference;">
                <div style="position: absolute; bottom: 10px; left: 50%; transform: translateX(-50%); background: rgba(0,0,0,0.8); padding: 10px 20px; border-radius: 8px; display: flex; align-items: center; gap: 1rem;">
                    <span style="color: white; font-size: 0.85rem;">Opacité:</span>
                    <input type="range" min="0" max="100" value="50" oninput="document.getElementById('overlay-image').style.opacity = this.value/100">
                </div>
            </div>
        `;
    }

    renderDifferenceMode() {
        return `
            <div style="position: relative; width: 100%; height: 500px; display: flex; align-items: center; justify-content: center;">
                <canvas id="diff-canvas" style="max-width: 100%; max-height: 100%;"></canvas>
            </div>
        `;
    }

    renderDiffStats() {
        return `
            <div class="card">
                <div class="card-header">
                    <div class="card-title">📊 Statistiques de Différence</div>
                </div>
                <div class="card-body">
                    <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 1rem;">
                        <div style="text-align: center; padding: 1rem; background: var(--bg-tertiary); border-radius: 8px;">
                            <div id="diff-percent" style="font-size: 2rem; font-weight: bold; color: var(--warning);">--%</div>
                            <div style="color: var(--text-secondary); font-size: 0.85rem;">Différence</div>
                        </div>
                        <div style="text-align: center; padding: 1rem; background: var(--bg-tertiary); border-radius: 8px;">
                            <div id="diff-pixels" style="font-size: 2rem; font-weight: bold; color: var(--info);">--</div>
                            <div style="color: var(--text-secondary); font-size: 0.85rem;">Pixels modifiés</div>
                        </div>
                        <div style="text-align: center; padding: 1rem; background: var(--bg-tertiary); border-radius: 8px;">
                            <div style="font-size: 2rem; font-weight: bold; color: var(--text-primary);">${this.leftImage.width}x${this.leftImage.height}</div>
                            <div style="color: var(--text-secondary); font-size: 0.85rem;">Dimensions</div>
                        </div>
                    </div>
                </div>
            </div>
        `;
    }

    renderLibrary() {
        if (this.screenshots.length === 0) {
            return '<div style="color: var(--text-tertiary); text-align: center; padding: 2rem;">Aucun screenshot disponible</div>';
        }

        return `
            <div style="display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 1rem;">
                ${this.screenshots.map(s => `
                    <div class="screenshot-thumb" style="position: relative; aspect-ratio: 16/9; background: var(--bg-tertiary); border-radius: 8px; overflow: hidden; cursor: pointer;">
                        <img src="${s.thumbnail || s.url}" style="width: 100%; height: 100%; object-fit: cover;">
                        <div class="screenshot-overlay" style="position: absolute; inset: 0; background: rgba(0,0,0,0.7); opacity: 0; transition: opacity 0.2s; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 0.5rem;">
                            <span style="color: white; font-size: 0.8rem;">${this.escapeHtml(s.name)}</span>
                            <div style="display: flex; gap: 0.25rem;">
                                <button class="btn btn-small btn-primary" onclick="window.screenshotsDiffSection.selectAsLeft('${s.id}')">◀</button>
                                <button class="btn btn-small btn-primary" onclick="window.screenshotsDiffSection.selectAsRight('${s.id}')">▶</button>
                            </div>
                        </div>
                    </div>
                `).join('')}
            </div>
            <style>
                .screenshot-thumb:hover .screenshot-overlay { opacity: 1; }
            </style>
        `;
    }

    afterRender() {
        window.screenshotsDiffSection = this;
        
        if (this.diffMode === 'slider' && this.leftImage && this.rightImage) {
            this.initSlider();
        }
        
        if (this.diffMode === 'difference' && this.leftImage && this.rightImage) {
            this.computeDifference();
        }
    }

    initSlider() {
        const handle = document.getElementById('slider-handle');
        const overlay = document.getElementById('slider-overlay');
        if (!handle || !overlay) return;

        let isDragging = false;

        handle.addEventListener('mousedown', () => isDragging = true);
        document.addEventListener('mouseup', () => isDragging = false);
        document.addEventListener('mousemove', (e) => {
            if (!isDragging) return;
            
            const container = handle.parentElement;
            const rect = container.getBoundingClientRect();
            const x = Math.max(0, Math.min(e.clientX - rect.left, rect.width));
            const percent = (x / rect.width) * 100;
            
            handle.style.left = `${percent}%`;
            overlay.style.width = `${percent}%`;
        });
    }

    async computeDifference() {
        const canvas = document.getElementById('diff-canvas');
        if (!canvas) return;

        const ctx = canvas.getContext('2d');
        
        // Load both images
        const img1 = new Image();
        const img2 = new Image();
        
        img1.crossOrigin = 'anonymous';
        img2.crossOrigin = 'anonymous';
        
        await Promise.all([
            new Promise(r => { img1.onload = r; img1.src = this.leftImage.url; }),
            new Promise(r => { img2.onload = r; img2.src = this.rightImage.url; })
        ]);

        canvas.width = img1.width;
        canvas.height = img1.height;

        // Draw first image
        ctx.drawImage(img1, 0, 0);
        const data1 = ctx.getImageData(0, 0, canvas.width, canvas.height);

        // Draw second image
        ctx.drawImage(img2, 0, 0);
        const data2 = ctx.getImageData(0, 0, canvas.width, canvas.height);

        // Compute difference
        const diff = ctx.createImageData(canvas.width, canvas.height);
        let changedPixels = 0;

        for (let i = 0; i < data1.data.length; i += 4) {
            const r = Math.abs(data1.data[i] - data2.data[i]);
            const g = Math.abs(data1.data[i + 1] - data2.data[i + 1]);
            const b = Math.abs(data1.data[i + 2] - data2.data[i + 2]);
            
            const isDifferent = r + g + b > 30;
            
            if (isDifferent) {
                changedPixels++;
                diff.data[i] = 255;     // Red
                diff.data[i + 1] = 0;   // Green
                diff.data[i + 2] = 0;   // Blue
                diff.data[i + 3] = 255; // Alpha
            } else {
                diff.data[i] = data1.data[i];
                diff.data[i + 1] = data1.data[i + 1];
                diff.data[i + 2] = data1.data[i + 2];
                diff.data[i + 3] = 128; // Semi-transparent
            }
        }

        ctx.putImageData(diff, 0, 0);

        // Update stats
        const totalPixels = (canvas.width * canvas.height);
        const diffPercent = ((changedPixels / totalPixels) * 100).toFixed(2);
        
        const percentEl = document.getElementById('diff-percent');
        const pixelsEl = document.getElementById('diff-pixels');
        
        if (percentEl) percentEl.textContent = `${diffPercent}%`;
        if (pixelsEl) pixelsEl.textContent = changedPixels.toLocaleString();
    }

    selectLeft(id) {
        this.leftImage = this.screenshots.find(s => s.id === id) || null;
        this.refresh();
    }

    selectRight(id) {
        this.rightImage = this.screenshots.find(s => s.id === id) || null;
        this.refresh();
    }

    selectAsLeft(id) {
        this.leftImage = this.screenshots.find(s => s.id === id) || null;
        this.refresh();
    }

    selectAsRight(id) {
        this.rightImage = this.screenshots.find(s => s.id === id) || null;
        this.refresh();
    }

    setMode(mode) {
        this.diffMode = mode;
        this.refresh();
    }

    async uploadImage() {
        const input = document.createElement('input');
        input.type = 'file';
        input.accept = 'image/*';
        
        input.onchange = async (e) => {
            const file = e.target.files[0];
            if (!file) return;

            const formData = new FormData();
            formData.append('image', file);

            try {
                await fetch('/api/screenshots/upload', {
                    method: 'POST',
                    body: formData
                });
                this.showNotification('success', 'Image uploadée');
                await this.loadData();
                this.refresh();
            } catch (err) {
                this.showNotification('error', err.message);
            }
        };

        input.click();
    }

    async takeScreenshot() {
        try {
            await this.apiPost('/api/screenshots/capture');
            this.showNotification('success', 'Screenshot capturé');
            await this.loadData();
            this.refresh();
        } catch (e) {
            this.showNotification('error', e.message);
        }
    }
}

// Auto-register
if (window.SectionRegistry) {
    window.SectionRegistry.register('screenshots-diff', ScreenshotsDiffSection);
}

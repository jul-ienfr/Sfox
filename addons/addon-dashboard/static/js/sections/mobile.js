/**
 * Section Mobile - Addon Mobile Testing
 * Simule et teste les configurations mobile
 */

class MobileSection {
    constructor(container) {
        this.container = container;
    }

    render() {
        if (!this.container) return;

        this.container.innerHTML = `
            <div class="card">
                <div class="card-header">
                    <div class="card-title">📱 Tests Mobile</div>
                </div>
                <div class="card-body">
                    <p class="mb-2">Testez vos configurations en mode mobile avec différents devices.</p>
                    
                    <div class="form-group">
                        <label>Device</label>
                        <select id="mobile-device" class="form-control">
                            <option value="iPhone 13 Pro">iPhone 13 Pro</option>
                            <option value="iPhone 12">iPhone 12</option>
                            <option value="Samsung Galaxy S21">Samsung Galaxy S21</option>
                            <option value="Google Pixel 6">Google Pixel 6</option>
                            <option value="iPad Pro">iPad Pro</option>
                        </select>
                    </div>

                    <div class="form-group">
                        <label>Orientation</label>
                        <select id="mobile-orientation" class="form-control">
                            <option value="portrait">Portrait</option>
                            <option value="landscape">Paysage</option>
                        </select>
                    </div>

                    <div class="form-group">
                        <label>
                            <input type="checkbox" id="mobile-touch" checked>
                            Simuler événements tactiles
                        </label>
                    </div>

                    <button class="btn btn-primary" onclick="window.mobileSection?.startMobileTest()">
                        🚀 Lancer Test Mobile
                    </button>
                </div>
            </div>

            <div class="card">
                <div class="card-header">
                    <div class="card-title">📊 Résultats</div>
                </div>
                <div class="card-body">
                    <div id="mobile-results" class="text-muted">
                        Aucun test lancé
                    </div>
                </div>
            </div>
        `;

        window.mobileSection = this;
    }

    async startMobileTest() {
        const device = document.getElementById('mobile-device')?.value;
        const orientation = document.getElementById('mobile-orientation')?.value;
        const touchEnabled = document.getElementById('mobile-touch')?.checked;

        const resultsDiv = document.getElementById('mobile-results');
        if (resultsDiv) {
            resultsDiv.innerHTML = `
                <p>✓ Device: ${device}</p>
                <p>✓ Orientation: ${orientation}</p>
                <p>✓ Touch Events: ${touchEnabled ? 'Activés' : 'Désactivés'}</p>
                <p class="text-success mt-2">Test mobile prêt à démarrer</p>
            `;
        }
    }
}

// Export pour utilisation globale
if (typeof module !== 'undefined' && module.exports) {
    module.exports = MobileSection;
}

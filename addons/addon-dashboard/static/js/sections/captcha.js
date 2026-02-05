/**
 * Section CAPTCHA - Addon CAPTCHA Stats
 * Statistiques de résolution de CAPTCHA
 */

class CaptchaSection {
    constructor(container) {
        this.container = container;
    }

    render() {
        if (!this.container) return;

        this.container.innerHTML = `
            <div class="card">
                <div class="card-header">
                    <div class="card-title">🤖 Statistiques CAPTCHA</div>
                </div>
                <div class="card-body">
                    <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 1rem;">
                        <div style="text-align: center; padding: 1rem; border: 1px solid var(--border-color); border-radius: var(--border-radius);">
                            <div style="font-size: 2rem; font-weight: bold; color: var(--success-color);">156</div>
                            <div class="text-muted">Résolus</div>
                        </div>
                        <div style="text-align: center; padding: 1rem; border: 1px solid var(--border-color); border-radius: var(--border-radius);">
                            <div style="font-size: 2rem; font-weight: bold; color: var(--danger-color);">12</div>
                            <div class="text-muted">Échecs</div>
                        </div>
                        <div style="text-align: center; padding: 1rem; border: 1px solid var(--border-color); border-radius: var(--border-radius);">
                            <div style="font-size: 2rem; font-weight: bold; color: var(--primary-color);">92.8%</div>
                            <div class="text-muted">Taux Succès</div>
                        </div>
                        <div style="text-align: center; padding: 1rem; border: 1px solid var(--border-color); border-radius: var(--border-radius);">
                            <div style="font-size: 2rem; font-weight: bold; color: var(--text-color);">3.2s</div>
                            <div class="text-muted">Temps Moyen</div>
                        </div>
                    </div>
                </div>
            </div>

            <div class="card">
                <div class="card-header">
                    <div class="card-title">📊 Types de CAPTCHA</div>
                </div>
                <div class="card-body">
                    <table style="width: 100%;">
                        <thead>
                            <tr>
                                <th>Type</th>
                                <th>Tentatives</th>
                                <th>Succès</th>
                                <th>Taux</th>
                            </tr>
                        </thead>
                        <tbody>
                            <tr>
                                <td>reCAPTCHA v2</td>
                                <td>78</td>
                                <td>74</td>
                                <td><span class="badge badge-success">94.9%</span></td>
                            </tr>
                            <tr>
                                <td>reCAPTCHA v3</td>
                                <td>52</td>
                                <td>50</td>
                                <td><span class="badge badge-success">96.2%</span></td>
                            </tr>
                            <tr>
                                <td>hCaptcha</td>
                                <td>28</td>
                                <td>24</td>
                                <td><span class="badge badge-success">85.7%</span></td>
                            </tr>
                            <tr>
                                <td>Image Recognition</td>
                                <td>10</td>
                                <td>8</td>
                                <td><span class="badge badge-warning">80.0%</span></td>
                            </tr>
                        </tbody>
                    </table>
                </div>
            </div>

            <div class="card">
                <div class="card-header">
                    <div class="card-title">⚙️ Configuration</div>
                </div>
                <div class="card-body">
                    <div class="form-group">
                        <label>Service de résolution</label>
                        <select id="captcha-service" class="form-control">
                            <option value="2captcha">2Captcha</option>
                            <option value="anticaptcha">Anti-Captcha</option>
                            <option value="deathbycaptcha">DeathByCaptcha</option>
                            <option value="manual">Manuel (intervention utilisateur)</option>
                        </select>
                    </div>

                    <div class="form-group">
                        <label>API Key</label>
                        <input type="password" id="captcha-api-key" class="form-control" placeholder="Entrez votre clé API">
                    </div>

                    <div class="form-group">
                        <label>
                            <input type="checkbox" id="captcha-auto-retry" checked>
                            Réessayer automatiquement en cas d'échec
                        </label>
                    </div>

                    <button class="btn btn-primary" onclick="alert('Configuration CAPTCHA sauvegardée')">
                        💾 Sauvegarder
                    </button>
                </div>
            </div>
        `;
    }
}

// Export pour utilisation globale
if (typeof module !== 'undefined' && module.exports) {
    module.exports = CaptchaSection;
}

/* ========================================
   SwiftFox DASHBOARD v2 - ADDON LOADER
   Chargement dynamique d'add-ons
   Phase 4: Ajout de la section Sandbox
   ======================================== */

// Addons qui ont un fichier dans static/js/sections/ (évite 404 pour les autres)
const SECTIONS_WITH_JS = new Set([
    'activity', 'ai-assistant', 'ai-ml', 'analytics', 'arbitrage', 'audit', 'autocomplete', 'automation', 'batch',
    'business-intel', 'captcha-proxy', 'captcha', 'card-checker', 'card-checker-ui-complete',
    'checkout-errors', 'checkout-history', 'checkout-stats', 'config-center', 'console', 'consent-mgr',
    'cost-tracking', 'database', 'debugger', 'devops', 'diff', 'email', 'errors', 'fp-analysis',
    'fp-config', 'gamification', 'instances', 'lint', 'mobile', 'monitoring', 'notifications',
    'orchestration', 'packaging', 'performance', 'priorities', 'profiler', 'profiles-manager', 'proxy',
    'queue', 'recorder', 'refunds', 'replay', 'reports', 'retry', 'sandbox', 'scheduler', 'screenshots-diff',
    'screenshots', 'security', 'selectors', 'services-manager', 'sites-config', 'sms', 'sniper',
    'system-config', 'system-health', 'system-logs', 'system-monitoring', 'system-performance',
    'system-processes', 'system-updates', 'telemetry', 'templates', 'test-selectors', 'testing',
    'themes', 'video', 'workspaces'
]);

class AddonLoader {
    constructor() {
        this.loadedAddons = new Map();
        this.sections = {
            // Phase 1-3 sections
            'proxy': 'sections/proxy.js',
            'arbitrage': 'sections/arbitrage.js',
            'notifications': 'sections/notifications.js',
            'queue': 'sections/queue.js',
            'sniper': 'sections/sniper.js',
            'captcha': 'sections/captcha.js',
            'mobile': 'sections/mobile.js',
            'video': 'sections/video.js',
            'lint': 'sections/lint.js',
            'diff': 'sections/diff.js',
            'test-selectors': 'sections/test-selectors.js',
            // Phase 4: Sandbox section
            'sandbox': 'sections/sandbox.js',
            // AI Assistant
            'ai-assistant': 'sections/ai-assistant.js'
        };
        this.init();
    }

    async init() {
        console.log('🔌 AddonLoader initializing...');
        await this.loadActiveAddons();
    }

    /**
     * Charger les add-ons actifs depuis l'API
     * Phase 4: Support du chargement des sections
     */
    async loadActiveAddons() {
        try {
            const response = await fetch('/api/addons/active');
            const data = await response.json();
            const addons = data.addons;
            const addonNames = Array.isArray(addons) ? addons : (addons && typeof addons === 'object' ? Object.keys(addons) : []);
            console.log('📦 Active addons:', addonNames);
            
            for (const addonName of addonNames) {
                await this.loadAddon(addonName);
            }
        } catch (error) {
            console.warn('⚠️ Cannot load active addons:', error);
        }
    }

    /**
     * Charger une section dynamiquement
     * @param {string} sectionName - Nom de la section à charger
     */
    async loadSection(sectionName) {
        if (this.sections[sectionName]) {
            try {
                const script = document.createElement('script');
                script.src = `/static/js/${this.sections[sectionName]}`;
                document.head.appendChild(script);
                console.log(`📄 Loaded section: ${sectionName}`);
            } catch (error) {
                console.error(`❌ Error loading section ${sectionName}:`, error);
            }
        }
    }

    /**
     * Charger un add-on spécifique
     * @param {string} addonName - Nom de l'add-on à charger
     */
    async loadAddon(addonName) {
        if (this.loadedAddons.has(addonName)) {
            return this.loadedAddons.get(addonName);
        }

        // Map addon names that would be blocked by ad blockers
        const AD_BLOCK_RENAMES = { 'cookie-consent': 'consent-mgr', 'fingerprint': 'fp-config', 'fingerprint-analysis': 'fp-analysis' };
        let fileName = addonName.replace(/^addon-/, '');
        fileName = AD_BLOCK_RENAMES[fileName] || fileName;
        if (!SECTIONS_WITH_JS.has(fileName)) {
            this.loadedAddons.set(addonName, {});
            return {};
        }

        try {
            const module = await import(`/static/js/sections/${fileName}.js`);
            this.loadedAddons.set(addonName, module);
            console.log(`✅ Loaded addon: ${addonName} (from ${fileName}.js)`);
            return module;
        } catch (error) {
            if (!document.querySelector(`script[src*="${fileName}.js"]`)) {
                console.warn(`⚠️ Cannot load addon ${addonName}:`, error);
            }
            return null;
        }
    }

    /**
     * Vérifier si un add-on est actif
     * @param {string} addonName - Nom de l'add-on
     */
    isAddonActive(addonName) {
        return this.loadedAddons.has(addonName);
    }

    /**
     * Obtenir la liste des sections disponibles
     * @returns {Object} - Mapping nom de section -> chemin
     */
    getAvailableSections() {
        return { ...this.sections };
    }

    /**
     * Enregistrer une nouvelle section personnalisée
     * @param {string} name - Nom de la section
     * @param {string} path - Chemin du fichier JS
     */
    registerSection(name, path) {
        this.sections[name] = path;
        console.log(`📝 Registered section: ${name} -> ${path}`);
    }
}

// Initialiser le loader au chargement du DOM
document.addEventListener('DOMContentLoaded', () => {
    window.addonLoader = new AddonLoader();
    console.log('✅ AddonLoader ready');
});

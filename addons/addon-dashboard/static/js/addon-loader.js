/* ========================================
   CAMOUFOX DASHBOARD v2 - ADDON LOADER
   Chargement dynamique d'add-ons
   Phase 4: Ajout de la section Sandbox
   ======================================== */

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
            'sandbox': 'sections/sandbox.js'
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
            console.log('📦 Active addons:', data.addons);
            
            // Charger chaque add-on dynamiquement
            for (const addonName of data.addons || []) {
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

        try {
            // Charger les modules dynamiquement
            const module = await import(`/static/js/sections/${addonName}.js`);
            this.loadedAddons.set(addonName, module);
            console.log(`✅ Loaded addon: ${addonName}`);
            return module;
        } catch (error) {
            console.warn(`⚠️ Cannot load addon ${addonName}:`, error);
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

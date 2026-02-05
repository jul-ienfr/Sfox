/* ========================================
   i18n TRANSLATIONS - Dashboard v2.1
   Français et Anglais
   ======================================== */

const i18n = {
    currentLanguage: 'fr',
    
    translations: {
        fr: {
            // Header
            'header.title': '🚀 Camoufox Dashboard',
            'header.version': 'v2.1',
            'header.status': '● En ligne',
            
            // Navigation
            'nav.analytics': 'Analytics',
            'nav.profiles': 'Profils',
            'nav.checkout': 'Checkout',
            'nav.configuration': 'Configuration',
            'nav.system': 'Système',
            'nav.advanced': 'Avancé',
            'nav.addons': 'Add-ons',
            'nav.about': 'À Propos',
            
            // Tabs
            'tab.analytics.desc': 'Métriques et statistiques de vos checkouts',
            'tab.profiles.desc': 'Gérer vos profils de checkout',
            'tab.checkout.desc': 'Lancer et gérer vos checkouts',
            'tab.configuration.desc': 'Gérer vos configurations de sites',
            'tab.system.desc': 'Informations système et outils',
            'tab.advanced.desc': 'Fonctionnalités avancées',
            'tab.addons.desc': 'Gérer vos extensions',
            'tab.about.desc': 'Informations système et documentation',
            
            // Profiles Tab
            'profiles.new': '➕ Nouveau Profil',
            'profiles.refresh': '🔄 Rafraîchir',
            'profiles.search': '🔍 Rechercher un profil...',
            'profiles.empty': 'Aucun profil',
            'profiles.create_first': 'Créez votre premier profil pour commencer',
            'profiles.name': 'Nom du profil',
            'profiles.email': 'Email',
            'profiles.firstname': 'Prénom',
            'profiles.lastname': 'Nom',
            'profiles.phone': 'Téléphone',
            'profiles.address': 'Adresse',
            'profiles.city': 'Ville',
            'profiles.zip': 'Code postal',
            'profiles.country': 'Pays',
            'profiles.view': '👁️ Voir',
            'profiles.edit': '✏️ Éditer',
            'profiles.duplicate': '📋 Dupliquer',
            'profiles.delete': '🗑️ Supprimer',
            'profiles.save': '💾 Enregistrer',
            'profiles.cancel': 'Annuler',
            
            // System Tools
            'system.scripts': '🔧 Scripts Système',
            'system.verify_env': '✓ Vérifier Environnement',
            'system.verify_env.desc': 'Vérifie la configuration système et les dépendances',
            'system.test_fp': '🔍 Test Fingerprint',
            'system.test_fp.desc': 'Teste les fingerprints d\'un profil',
            'system.migrate_fp': '🔄 Migrer Fingerprints',
            'system.migrate_fp.desc': 'Migrer depuis Chrome/Camoufox',
            'system.config_diff': '📊 Comparer Configs',
            'system.config_diff.desc': 'Comparer deux configurations',
            'system.config_lint': '🔎 Lint Config',
            'system.config_lint.desc': 'Vérifier les erreurs de config',
            'system.config_validate': '✓ Valider Config',
            'system.config_validate.desc': 'Valider les sélecteurs',
            'system.migrate_configs': '📤 Migrer Configs',
            'system.migrate_configs.desc': 'Migrer au format actuel',
            'system.run_tests': '🧪 Lancer Tests',
            'system.run_tests.desc': 'Exécuter suite de tests',
            'system.dependencies': '📦 Dépendances',
            'system.dependencies.desc': 'Vérifier/installer dépendances',
            'system.site_recorder': '🎬 Site Recorder',
            'system.site_recorder.desc': 'Enregistrer une session de checkout',
            'system.hybrid_checkout': '🔄 Checkout Hybride',
            'system.hybrid_checkout.desc': 'Achat + Apprentissage auto',
            'system.start': '▶ Démarrer',
            'system.launch': '🔄 Lancer',
            'system.result': '📋 Résultat',
            
            // Checkout Tab
            'checkout.select_profile': '-- Sélectionner profil --',
            'checkout.select_url': '-- Sélectionner URL --',
            'checkout.select_config': '-- Sélectionner config --',
            'checkout.schedule': 'Programmer le lancement',
            'checkout.start': '▶ Démarrer Checkout',
            'checkout.running': 'Checkouts en cours',
            
            // Messages
            'msg.success': '✓ Succès',
            'msg.error': '❌ Erreur',
            'msg.loading': 'Chargement...',
            'msg.confirm': 'Êtes-vous sûr ?',
            'msg.unsaved': 'Vous avez des modifications non sauvegardées',
            
            // Footer
            'footer.version': 'Camoufox Optimizer v2.1 • Dashboard modernisé',
            'footer.uptime': 'Uptime',
        },
        
        en: {
            // Header
            'header.title': '🚀 Camoufox Dashboard',
            'header.version': 'v2.1',
            'header.status': '● Online',
            
            // Navigation
            'nav.analytics': 'Analytics',
            'nav.profiles': 'Profiles',
            'nav.checkout': 'Checkout',
            'nav.configuration': 'Configuration',
            'nav.system': 'System',
            'nav.advanced': 'Advanced',
            'nav.addons': 'Add-ons',
            'nav.about': 'About',
            
            // Tabs
            'tab.analytics.desc': 'Metrics and statistics of your checkouts',
            'tab.profiles.desc': 'Manage your checkout profiles',
            'tab.checkout.desc': 'Launch and manage your checkouts',
            'tab.configuration.desc': 'Manage your site configurations',
            'tab.system.desc': 'System information and tools',
            'tab.advanced.desc': 'Advanced features',
            'tab.addons.desc': 'Manage your extensions',
            'tab.about.desc': 'System information and documentation',
            
            // Profiles Tab
            'profiles.new': '➕ New Profile',
            'profiles.refresh': '🔄 Refresh',
            'profiles.search': '🔍 Search profiles...',
            'profiles.empty': 'No profiles',
            'profiles.create_first': 'Create your first profile to get started',
            'profiles.name': 'Profile name',
            'profiles.email': 'Email',
            'profiles.firstname': 'First name',
            'profiles.lastname': 'Last name',
            'profiles.phone': 'Phone',
            'profiles.address': 'Address',
            'profiles.city': 'City',
            'profiles.zip': 'Zip code',
            'profiles.country': 'Country',
            'profiles.view': '👁️ View',
            'profiles.edit': '✏️ Edit',
            'profiles.duplicate': '📋 Duplicate',
            'profiles.delete': '🗑️ Delete',
            'profiles.save': '💾 Save',
            'profiles.cancel': 'Cancel',
            
            // System Tools
            'system.scripts': '🔧 System Scripts',
            'system.verify_env': '✓ Verify Environment',
            'system.verify_env.desc': 'Check system configuration and dependencies',
            'system.test_fp': '🔍 Test Fingerprint',
            'system.test_fp.desc': 'Test fingerprints of a profile',
            'system.migrate_fp': '🔄 Migrate Fingerprints',
            'system.migrate_fp.desc': 'Migrate from Chrome/Camoufox',
            'system.config_diff': '📊 Compare Configs',
            'system.config_diff.desc': 'Compare two configurations',
            'system.config_lint': '🔎 Lint Config',
            'system.config_lint.desc': 'Check for config errors',
            'system.config_validate': '✓ Validate Config',
            'system.config_validate.desc': 'Validate selectors',
            'system.migrate_configs': '📤 Migrate Configs',
            'system.migrate_configs.desc': 'Migrate to current format',
            'system.run_tests': '🧪 Run Tests',
            'system.run_tests.desc': 'Execute test suite',
            'system.dependencies': '📦 Dependencies',
            'system.dependencies.desc': 'Check/install dependencies',
            'system.site_recorder': '🎬 Site Recorder',
            'system.site_recorder.desc': 'Record a checkout session',
            'system.hybrid_checkout': '🔄 Hybrid Checkout',
            'system.hybrid_checkout.desc': 'Purchase + Auto learning',
            'system.start': '▶ Start',
            'system.launch': '🔄 Launch',
            'system.result': '📋 Result',
            
            // Checkout Tab
            'checkout.select_profile': '-- Select profile --',
            'checkout.select_url': '-- Select URL --',
            'checkout.select_config': '-- Select config --',
            'checkout.schedule': 'Schedule launch',
            'checkout.start': '▶ Start Checkout',
            'checkout.running': 'Running checkouts',
            
            // Messages
            'msg.success': '✓ Success',
            'msg.error': '❌ Error',
            'msg.loading': 'Loading...',
            'msg.confirm': 'Are you sure?',
            'msg.unsaved': 'You have unsaved changes',
            
            // Footer
            'footer.version': 'Camoufox Optimizer v2.1 • Modernized Dashboard',
            'footer.uptime': 'Uptime',
        }
    },
    
    /**
     * Obtenir une traduction
     */
    t(key, defaultValue = key) {
        const lang = this.translations[this.currentLanguage];
        return lang?.[key] || this.translations.fr?.[key] || defaultValue;
    },
    
    /**
     * Changer la langue
     */
    setLanguage(lang) {
        if (this.translations[lang]) {
            this.currentLanguage = lang;
            localStorage.setItem('dashboard_language', lang);
            // Trigger UI refresh
            if (window.dashboardApp) {
                window.dashboardApp.updateCurrentTab();
            }
        }
    },
    
    /**
     * Charger la langue sauvegardée
     */
    loadSavedLanguage() {
        const saved = localStorage.getItem('dashboard_language');
        if (saved && this.translations[saved]) {
            this.currentLanguage = saved;
        } else {
            // Détecter la langue du navigateur
            const browserLang = navigator.language.split('-')[0];
            if (this.translations[browserLang]) {
                this.currentLanguage = browserLang;
            }
        }
    }
};

// Charger la langue au démarrage
document.addEventListener('DOMContentLoaded', () => {
    i18n.loadSavedLanguage();
});

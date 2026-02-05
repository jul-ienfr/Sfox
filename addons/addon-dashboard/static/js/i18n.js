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
            'nav.sites': 'Sites',
            'nav.settings': 'Configuration',
            'nav.system': 'Système',
            'nav.advanced': 'Avancé',
            'nav.addons': 'Add-ons',
            'nav.logs': 'Logs',
            'nav.sandbox': 'Sandbox',
            'nav.about': 'À Propos',
            
            // Tabs
            'tab.analytics.title': '📊 Analytics',
            'tab.analytics.desc': 'Métriques et statistiques de vos checkouts',
            'tab.profiles.title': '👤 Profils',
            'tab.profiles.desc': 'Gérer vos profils de checkout',
            'tab.checkout.title': '🛒 Checkout',
            'tab.checkout.desc': 'Lancer et gérer vos checkouts',
            'tab.sites.title': '🌐 Sites',
            'tab.sites.desc': 'Gérer vos configurations de sites',
            'tab.settings.title': '⚙️ Configuration',
            'tab.settings.desc': 'Paramètres et personnalisation du dashboard',
            'tab.system.title': '🖥️ Système',
            'tab.system.desc': 'Informations système et outils',
            'tab.advanced.title': '🔧 Avancé',
            'tab.advanced.desc': 'Fonctionnalités avancées (si add-ons actifs)',
            'tab.advanced.placeholder': '🎨 Section Avancé',
            'tab.advanced.hint1': 'Cette section affiche les options des add-ons avancés actifs.',
            'tab.advanced.hint2': 'Activez des add-ons dans l\'onglet "Add-ons" pour voir le contenu ici.',
            'tab.addons.title': '🧩 Add-ons',
            'tab.addons.desc': 'Gérer vos extensions',
            'tab.logs.title': '📋 Logs',
            'tab.logs.desc': 'Visualisation des logs en temps réel',
            'tab.sandbox.title': '🧪 Mode Sandbox',
            'tab.sandbox.desc': 'Tests A/B des configurations avec métriques en temps réel',
            'tab.about.title': 'ℹ️ À Propos',
            'tab.about.desc': 'Informations système et documentation',
            
            // Profiles Tab
            'profiles.new': 'Nouveau Profil',
            'profiles.refresh': 'Rafraîchir',
            'profiles.search': 'Rechercher...',
            'profiles.all': 'Tous',
            'profiles.real': 'Réels',
            'profiles.test': 'Tests',
            'profiles.grid_view': 'Vue grille',
            'profiles.list_view': 'Vue liste',
            'profiles.empty': 'Aucun profil trouvé',
            'profiles.empty_hint': 'Créez un profil ou modifiez vos filtres',
            'profiles.incomplete': 'Identité incomplète',
            'profiles.loading': 'Chargement des profils...',
            'profiles.name': 'Nom du profil',
            'profiles.email': 'Email',
            'profiles.firstname': 'Prénom',
            'profiles.lastname': 'Nom',
            'profiles.phone': 'Téléphone',
            'profiles.address': 'Adresse',
            'profiles.city': 'Ville',
            'profiles.zip': 'Code postal',
            'profiles.country': 'Pays',
            'profiles.view': 'Voir',
            'profiles.edit': 'Éditer',
            'profiles.duplicate': 'Dupliquer',
            'profiles.delete': 'Supprimer',
            'profiles.save': 'Enregistrer',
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
            
            // Theme
            'theme.toggle': 'Changer thème',
            
            // Logs
            'logs.loading': 'Chargement des logs...',
            
            // Sandbox
            'sandbox.loading': 'Chargement du mode sandbox...',
            
            // About
            'about.app.title': 'Camoufox Optimizer',
            'about.app.subtitle': 'Système de checkout automatisé',
            'about.app.description': 'Dashboard moderne avec gestion d\'add-ons modulaire',
            'about.documentation': 'Documentation',
            'about.info': 'Info',
            'about.technologies.title': 'Technologies',
            'about.technologies.backend': '• Backend: Python 3.x + BaseHTTPServer',
            'about.technologies.frontend': '• Frontend: Vanilla JavaScript (pas de framework)',
            'about.technologies.css': '• CSS: Variables CSS + Dark Mode',
            'about.technologies.api': '• API: REST JSON (19 endpoints)',
            'about.technologies.ram': 'Consommation RAM: ~20-30 MB',
            'about.shortcuts.title': 'Raccourcis Clavier',
            'about.shortcuts.toggle_theme': '• <code>Ctrl+T</code> : Toggle thème',
            'about.shortcuts.refresh': '• <code>Ctrl+R</code> : Rafraîchir données',
            'about.shortcuts.navigation': '• <code>1-7</code> : Navigation rapide onglets',
            'about.shortcuts.more': 'Plus de raccourcis à venir...',
            
            // Footer
            'footer.version': 'Camoufox Optimizer v2.1 • Dashboard modernisé',
            'footer.uptime': 'Uptime',
            
            // Configuration Tab - Dynamic content
            'config.all': 'Toutes',
            'config.production': 'Production',
            'config.templates': 'Templates',
            'config.search': 'Rechercher...',
            'config.new': 'Nouvelle Config',
            'config.grid_view': 'Vue grille',
            'config.list_view': 'Vue liste',
            'config.edit': 'Éditer',
            'config.duplicate': 'Dupliquer',
            'config.delete': 'Supprimer',
            'config.edit_title': 'Éditer Configuration',
            'config.format': 'Formater',
            'config.validate': 'Valider',
            'config.save': 'Sauvegarder',
            'config.no_domain': 'Aucun domaine',
            'config.phases': 'phases',
            'config.modified': 'Modifié',
            'config.empty': 'Aucune configuration trouvée',
            'config.empty_hint': 'Modifiez vos filtres ou créez une nouvelle configuration',
            
            // Preferences
            'prefs.saved': 'Préférences sauvegardées',
            'prefs.language': 'Langue',
            'prefs.theme': 'Thème',
            
            // Settings Tab
            'settings.appearance': 'Apparence',
            'settings.theme': 'Thème',
            'settings.theme_hint': 'Choisissez le thème de couleur du dashboard',
            'settings.theme_changed': 'Thème modifié',
            'settings.language': 'Langue',
            'settings.language_hint': 'Changez la langue de l\'interface',
            'settings.language_changed': 'Langue modifiée',
            'settings.preferences': 'Préférences',
            'settings.animations': 'Activer les animations',
            'settings.animations_hint': 'Animations et transitions fluides',
            'settings.shortcuts': 'Raccourcis clavier',
            'settings.shortcuts_hint': 'Ctrl+T pour thème, Ctrl+R pour rafraîchir, etc.',
            'settings.actions': 'Actions',
            'settings.reset': 'Réinitialiser',
            'settings.reset_hint': 'Restaurer les paramètres par défaut',
            'settings.reset_confirm': 'Réinitialiser tous les paramètres ?',
            'settings.reset_done': 'Paramètres réinitialisés',
            'settings.save_all': 'Sauvegarder tout',
            'settings.saved': 'Paramètres sauvegardés',
            'settings.save_error': 'Erreur de sauvegarde',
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
            'nav.sites': 'Sites',
            'nav.settings': 'Settings',
            'nav.system': 'System',
            'nav.advanced': 'Advanced',
            'nav.addons': 'Add-ons',
            'nav.logs': 'Logs',
            'nav.sandbox': 'Sandbox',
            'nav.about': 'About',
            
            // Tabs
            'tab.analytics.title': '📊 Analytics',
            'tab.analytics.desc': 'Metrics and statistics of your checkouts',
            'tab.profiles.title': '👤 Profiles',
            'tab.profiles.desc': 'Manage your checkout profiles',
            'tab.checkout.title': '🛒 Checkout',
            'tab.checkout.desc': 'Launch and manage your checkouts',
            'tab.sites.title': '🌐 Sites',
            'tab.sites.desc': 'Manage your site configurations',
            'tab.settings.title': '⚙️ Settings',
            'tab.settings.desc': 'Dashboard settings and customization',
            'tab.system.title': '🖥️ System',
            'tab.system.desc': 'System information and tools',
            'tab.advanced.title': '🔧 Advanced',
            'tab.advanced.desc': 'Advanced features (if add-ons active)',
            'tab.advanced.placeholder': '🎨 Advanced Section',
            'tab.advanced.hint1': 'This section displays options for active advanced add-ons.',
            'tab.advanced.hint2': 'Enable add-ons in the "Add-ons" tab to see content here.',
            'tab.addons.title': '🧩 Add-ons',
            'tab.addons.desc': 'Manage your extensions',
            'tab.logs.title': '📋 Logs',
            'tab.logs.desc': 'Real-time log visualization',
            'tab.sandbox.title': '🧪 Sandbox Mode',
            'tab.sandbox.desc': 'A/B testing with real-time metrics',
            'tab.about.title': 'ℹ️ About',
            'tab.about.desc': 'System information and documentation',
            
            // Profiles Tab
            'profiles.new': 'New Profile',
            'profiles.refresh': 'Refresh',
            'profiles.search': 'Search...',
            'profiles.all': 'All',
            'profiles.real': 'Real',
            'profiles.test': 'Test',
            'profiles.grid_view': 'Grid view',
            'profiles.list_view': 'List view',
            'profiles.empty': 'No profiles found',
            'profiles.empty_hint': 'Create a profile or modify your filters',
            'profiles.incomplete': 'Incomplete identity',
            'profiles.loading': 'Loading profiles...',
            'profiles.name': 'Profile name',
            'profiles.email': 'Email',
            'profiles.firstname': 'First name',
            'profiles.lastname': 'Last name',
            'profiles.phone': 'Phone',
            'profiles.address': 'Address',
            'profiles.city': 'City',
            'profiles.zip': 'Zip code',
            'profiles.country': 'Country',
            'profiles.view': 'View',
            'profiles.edit': 'Edit',
            'profiles.duplicate': 'Duplicate',
            'profiles.delete': 'Delete',
            'profiles.save': 'Save',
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
            
            // Theme
            'theme.toggle': 'Toggle theme',
            
            // Logs
            'logs.loading': 'Loading logs...',
            
            // Sandbox
            'sandbox.loading': 'Loading sandbox mode...',
            
            // About
            'about.app.title': 'Camoufox Optimizer',
            'about.app.subtitle': 'Automated checkout system',
            'about.app.description': 'Modern dashboard with modular add-on management',
            'about.documentation': 'Documentation',
            'about.info': 'Info',
            'about.technologies.title': 'Technologies',
            'about.technologies.backend': '• Backend: Python 3.x + BaseHTTPServer',
            'about.technologies.frontend': '• Frontend: Vanilla JavaScript (no framework)',
            'about.technologies.css': '• CSS: CSS Variables + Dark Mode',
            'about.technologies.api': '• API: REST JSON (19 endpoints)',
            'about.technologies.ram': 'RAM Usage: ~20-30 MB',
            'about.shortcuts.title': 'Keyboard Shortcuts',
            'about.shortcuts.toggle_theme': '• <code>Ctrl+T</code> : Toggle theme',
            'about.shortcuts.refresh': '• <code>Ctrl+R</code> : Refresh data',
            'about.shortcuts.navigation': '• <code>1-7</code> : Quick tab navigation',
            'about.shortcuts.more': 'More shortcuts coming soon...',
            
            // Footer
            'footer.version': 'Camoufox Optimizer v2.1 • Modernized Dashboard',
            'footer.uptime': 'Uptime',
            
            // Configuration Tab - Dynamic content
            'config.all': 'All',
            'config.production': 'Production',
            'config.templates': 'Templates',
            'config.search': 'Search...',
            'config.new': 'New Config',
            'config.grid_view': 'Grid view',
            'config.list_view': 'List view',
            'config.edit': 'Edit',
            'config.duplicate': 'Duplicate',
            'config.delete': 'Delete',
            'config.edit_title': 'Edit Configuration',
            'config.format': 'Format',
            'config.validate': 'Validate',
            'config.save': 'Save',
            'config.no_domain': 'No domain',
            'config.phases': 'phases',
            'config.modified': 'Modified',
            'config.empty': 'No configuration found',
            'config.empty_hint': 'Modify your filters or create a new configuration',
            
            // Preferences
            'prefs.saved': 'Preferences saved',
            'prefs.language': 'Language',
            'prefs.theme': 'Theme',
            
            // Settings Tab
            'settings.appearance': 'Appearance',
            'settings.theme': 'Theme',
            'settings.theme_hint': 'Choose the dashboard color theme',
            'settings.theme_changed': 'Theme changed',
            'settings.language': 'Language',
            'settings.language_hint': 'Change the interface language',
            'settings.language_changed': 'Language changed',
            'settings.preferences': 'Preferences',
            'settings.animations': 'Enable animations',
            'settings.animations_hint': 'Smooth animations and transitions',
            'settings.shortcuts': 'Keyboard shortcuts',
            'settings.shortcuts_hint': 'Ctrl+T for theme, Ctrl+R to refresh, etc.',
            'settings.actions': 'Actions',
            'settings.reset': 'Reset',
            'settings.reset_hint': 'Restore default settings',
            'settings.reset_confirm': 'Reset all settings?',
            'settings.reset_done': 'Settings reset',
            'settings.save_all': 'Save all',
            'settings.saved': 'Settings saved',
            'settings.save_error': 'Save error',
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
            
            // Appliquer les traductions immédiatement
            this.applyTranslations();
            
            // Trigger UI refresh pour le contenu dynamique
            if (window.dashboardApp) {
                window.dashboardApp.updateCurrentTab();
            }
            
            // Mettre à jour le sélecteur de langue
            const languageSelector = document.getElementById('language-selector');
            if (languageSelector) {
                languageSelector.value = lang;
            }
        }
    },
    
    /**
     * Appliquer les traductions à tous les éléments avec data-i18n
     */
    applyTranslations() {
        // Traduire les éléments avec data-i18n
        document.querySelectorAll('[data-i18n]').forEach(el => {
            const key = el.getAttribute('data-i18n');
            const translation = this.t(key);
            if (translation && translation !== key) {
                el.textContent = translation;
            }
        });
        
        // Traduire les placeholders
        document.querySelectorAll('[data-i18n-placeholder]').forEach(el => {
            const key = el.getAttribute('data-i18n-placeholder');
            el.placeholder = this.t(key);
        });
        
        // Traduire les titles (attributs title)
        document.querySelectorAll('[data-i18n-title]').forEach(el => {
            const key = el.getAttribute('data-i18n-title');
            el.title = this.t(key);
        });
        
        // Mettre à jour l'attribut lang du HTML
        document.documentElement.lang = this.currentLanguage;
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

// Charger la langue au démarrage et appliquer les traductions
document.addEventListener('DOMContentLoaded', () => {
    i18n.loadSavedLanguage();
    // Attendre que le DOM soit complètement prêt pour appliquer les traductions
    setTimeout(() => {
        i18n.applyTranslations();
    }, 100);
});

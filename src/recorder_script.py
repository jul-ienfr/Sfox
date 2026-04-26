#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Script recorder partage - capture des clics/inputs.
Utilise par site_recorder.py et hybrid_checkout.py.
"""

CLICK_LISTENER_SCRIPT = """

() => {
    // Anti-double installation
    if (window._recorderInstalled) {
        console.log('[RECORDER] Déjà installé sur cette page');
        return;
    }
    window._recorderInstalled = true;
    window._recorderEvents = [];
    window._lastScrollTime = 0;
    window._lastScrollPos = {x: 0, y: 0};
    window._recorderInteractedFields = new Set();
    
    // NOUVEAU: Timing pour mesurer le temps depuis chargement
    window._pageLoadStart = performance.now();
    
    console.log('[RECORDER] Installation des listeners sur:', window.location.href);
    console.log('[RECORDER] CHECKPOINT 0: Début installation - URL:', window.location.href.substring(0, 60));
    
    // ===== FONCTION D'ENVOI D'ÉVÉNEMENTS (CRITIQUE - définie en premier) =====
    function sendEvent(eventData) {
        try {
            // Payload trimming: supprimer les champs null/undefined/vides (#41)
            var cleaned = {};
            for (var k in eventData) {
                if (!eventData.hasOwnProperty(k)) continue;
                var v = eventData[k];
                if (v === null || v === undefined || v === '') continue;
                if (Array.isArray(v) && v.length === 0) continue;
                cleaned[k] = v;
            }
            eventData = cleaned;
            window._recorderEvents.push(eventData);
            // Cap mémoire: limiter à 1000 événements max (#40)
            // Préserver les events critiques (form_scan, navigation, wizard, phase_marker, iframe)
            if (window._recorderEvents.length > 1000) {
                var criticalTypes = {form_scan:1, navigation:1, wizard_step_change:1, phase_marker:1, iframe_detected:1, recorder_installed:1, popup_opened:1};
                var critical = [], rest = [];
                window._recorderEvents.forEach(function(e) {
                    (criticalTypes[e.type] ? critical : rest).push(e);
                });
                rest.splice(0, Math.min(200, rest.length));
                window._recorderEvents = critical.concat(rest);
                window._recorderEvents.sort(function(a, b) { return (a.timestamp||0) - (b.timestamp||0); });
            }
            // Masquer les données sensibles dans le log console (#144)
            var logData = Object.assign({}, eventData);
            if (logData.value_entered && logData.input_type && /password|card|cvv|cvc|ccv|secret/i.test(logData.input_type + '|' + (logData.element_name || '') + '|' + (logData.field_label || ''))) {
                logData.value_entered = '***';
            }
            const jsonStr = JSON.stringify(eventData);
            console.log('[RECORDER_EVENT]' + JSON.stringify(logData));
            if (typeof window._recorderCallback === 'function') {
                try { window._recorderCallback(jsonStr); } catch(e) {}
            }
            if (typeof window._recorderBindingCDP === 'function') {
                try { window._recorderBindingCDP(jsonStr); } catch(e) {}
            }
        } catch(e) {
            console.log('[RECORDER] Erreur sendEvent:', e.message);
        }
    }
    
    // ===== SÉLECTEUR SIMPLE (CRITIQUE - défini en premier) =====
    function getSimpleSelector(el) {
        try {
            if (!el || !el.tagName) return 'unknown';
            if (el.id) return '#' + el.id;
            let s = el.tagName.toLowerCase();
            if (el.className && typeof el.className === 'string') {
                const cls = el.className.trim().split(/\\s+/).filter(c => c).slice(0, 2).join('.');
                if (cls) s += '.' + cls;
            }
            return s;
        } catch(e) {
            return 'unknown';
        }
    }
    
    // ===== FONCTIONS UTILITAIRES AMÉLIORÉES (Section 9) =====
    
    // NOUVEAU: Détection du type de validation du champ
    function detectFieldValidation(el) {
        if (!el) return null;
        const type = (el.getAttribute('type') || '').toLowerCase();
        const name = (el.getAttribute('name') || '').toLowerCase();
        const placeholder = (el.getAttribute('placeholder') || '').toLowerCase();
        const pattern = el.getAttribute('pattern') || '';
        const autocomplete = (el.getAttribute('autocomplete') || '').toLowerCase();
        
        // Patterns de détection
        const validations = {
            'email': ['email', 'mail', 'courriel', 'e-mail'],
            'phone': ['phone', 'tel', 'telephone', 'mobile', 'cellular', 'telefon'],
            'postal_code': ['postal', 'zip', 'postcode', 'zipcode', 'plz', 'code_postal'],
            'card_number': ['card', 'carte', 'credit', 'debit', 'payment', 'cc-number'],
            'cvv': ['cvv', 'cvc', 'security', 'securite', 'cc-csc'],
            'expiry': ['expir', 'date', 'mm', 'yy', 'cc-exp'],
            'name': ['name', 'nom', 'prenom', 'firstname', 'lastname', 'surname'],
            'address': ['address', 'adresse', 'street', 'rue', 'direccion'],
            'city': ['city', 'ville', 'town', 'ciudad', 'stadt'],
            'country': ['country', 'pays', 'pais', 'land']
        };
        
        // Vérifier le type HTML5
        if (type === 'email' || type === 'tel' || type === 'url') return type;
        
        // Vérifier autocomplete
        for (const [key, patterns] of Object.entries(validations)) {
            if (patterns.some(p => autocomplete.includes(p))) return key;
        }
        
        // Vérifier name et placeholder
        for (const [key, patterns] of Object.entries(validations)) {
            if (patterns.some(p => name.includes(p) || placeholder.includes(p))) return key;
        }
        
        return null;
    }
    
    // NOUVEAU: Calculer la profondeur DOM
    function getDomDepth(el) {
        let depth = 0;
        let current = el;
        while (current && current !== document.documentElement) {
            depth++;
            current = current.parentElement;
        }
        return depth;
    }
    
    // NOUVEAU: Générer le chemin DOM
    function getDomPath(el, maxDepth = 5) {
        const path = [];
        let current = el;
        for (let i = 0; i < maxDepth && current && current !== document.body && current !== document.documentElement; i++) {
            let tag = current.tagName.toLowerCase();
            if (current.id) tag += '#' + current.id;
            else if (current.className && typeof current.className === 'string') {
                const cls = current.className.trim().split(/\\s+/).slice(0, 2).join('.');
                if (cls) tag += '.' + cls;
            }
            path.unshift(tag);
            current = current.parentElement;
        }
        return path.join(' > ');
    }
    
    // NOUVEAU: Temps depuis chargement de la page
    function getPageLoadTime() {
        return Math.round(performance.now() - (window._pageLoadStart || 0));
    }
    
    // ===== SÉLECTEURS RICHES + ALTERNATIVES (Playwright: data-testid, label, placeholder) =====
    function getFieldLabel(el) {
        if (!el) return null;
        const id = el.id;
        if (id) {
            const label = document.querySelector('label[for="' + CSS.escape(id) + '"]');
            if (label && label.textContent) return (label.textContent || '').trim().replace(/\\s+/g, ' ').substring(0, 80);
        }
        let parent = el.parentElement;
        for (let i = 0; i < 3 && parent; i++) {
            if (parent.tagName && parent.tagName.toLowerCase() === 'label' && parent.textContent) {
                return (parent.textContent || '').trim().replace(/\\s+/g, ' ').substring(0, 80);
            }
            parent = parent.parentElement;
        }
        // Méthode 3: aria-labelledby
        const labelledBy = el.getAttribute && el.getAttribute('aria-labelledby');
        if (labelledBy) {
            const labelEl = document.getElementById(labelledBy);
            if (labelEl && labelEl.textContent) return (labelEl.textContent || '').trim().substring(0, 80);
        }
        return null;
    }
    function getRichSelectors(el) {
        const tag = el ? el.tagName.toLowerCase() : '';
        const id = el ? (el.id || '') : '';
        const name = el && el.getAttribute ? el.getAttribute('name') : null;
        const href = el && el.href ? el.href : null;
        const ariaLabel = el && el.getAttribute ? el.getAttribute('aria-label') : null;
        const dataTestid = el && el.getAttribute ? el.getAttribute('data-testid') : null;
        const placeholder = el && el.getAttribute ? el.getAttribute('placeholder') : null;
        const fieldLabel = getFieldLabel(el);
        const text = el ? (el.textContent || '').trim().replace(/\\s+/g, ' ').substring(0, 60) : '';
        const inputType = el && el.getAttribute ? el.getAttribute('type') : null;
        const isRequired = el && (el.hasAttribute('required') || el.getAttribute('aria-required') === 'true');
        const alts = [];
        let primary = getSimpleSelector(el);
        
        // Priorité des alternatives (Section 8/9):
        // 1. data-testid (Playwright prioritaire)
        if (dataTestid) alts.push('[data-testid="' + dataTestid + '"]');
        // 2. id (si pas dynamique)
        if (id && !id.match(/\\d{5,}/)) alts.push('#' + id.replace(/([!"#$%&'()*+,.\\/:;<=>?@[\\\\]^`{|}~])/g, '\\\\$1'));
        // 3. name
        if (name) alts.push(tag + '[name="' + name + '"]');
        // 4. aria-label
        if (ariaLabel) alts.push('[aria-label="' + ariaLabel.replace(/"/g, '\\\\"') + '"]');
        // 5. placeholder
        if (placeholder && tag) alts.push(tag + '[placeholder*="' + placeholder.replace(/"/g, '\\\\"').substring(0, 30) + '"]');
        // 6. label associé
        if (fieldLabel && tag) alts.push('label:has-text("' + fieldLabel.replace(/"/g, '\\\\"').substring(0, 30) + '") + ' + tag);
        // 7. href pour liens
        if (href && tag === 'a') {
            try {
                var rawHref = el.getAttribute && el.getAttribute('href');
                if (rawHref && rawHref !== '#' && rawHref !== 'javascript:void(0)' && rawHref.indexOf('javascript:') !== 0) {
                    var path = (el.pathname || '').split('/').filter(Boolean).pop() || '';
                    if (path && path.length > 3) alts.push('a[href*="' + path.replace(/"/g, '') + '"]');
                }
            } catch(hr) {}
        }
        // 8. texte visible
        if (text && text.length >= 2 && text.length <= 50) {
            const esc = text.replace(/"/g, '\\\\"');
            alts.push(tag + ':has-text("' + esc + '")');
        }
        
        // LIMITER à 5 alternatives max (Section 9)
        const uniqueAlts = alts.filter((v, i, a) => a.indexOf(v) === i).slice(0, 5);
        
        return {
            selector: primary,
            selector_alternatives: uniqueAlts,
            element_name: name,
            element_href: href,
            element_aria_label: ariaLabel,
            element_testid: dataTestid,
            element_placeholder: placeholder,
            field_label: fieldLabel,
            // NOUVEAUX champs Section 9
            input_type: inputType,
            is_required: isRequired,
            validation_pattern: detectFieldValidation(el),
            dom_depth: getDomDepth(el),
            dom_path: getDomPath(el),
            page_load_time_ms: getPageLoadTime()
        };
    }
    
    // ===== LISTENERS DE CLIC CRITIQUES (attachés EN PREMIER, avant tout le reste) =====
    console.log('[RECORDER] CHECKPOINT 0.5: Attachement listeners critiques');
    console.log('[RECORDER] DEBUG document.readyState:', document.readyState);
    console.log('[RECORDER] DEBUG document.body exists:', !!document.body);
    console.log('[RECORDER] DEBUG window.location.href:', window.location.href);
    try {
        // CLICK - listener principal
        document.addEventListener('click', function(e) {
            try {
                const el = e.target;
                if (!el || !el.tagName) return;  // Guard: null/text node (#127)
                console.log('[RECORDER] Click détecté sur:', el.tagName);
                const rich = getRichSelectors(el);
                sendEvent({
                    type: 'click',
                    timestamp: Date.now(),
                    event_timestamp: new Date().toISOString(),
                    selector: rich.selector,
                    selector_alternatives: rich.selector_alternatives,
                    element_tag: el ? el.tagName : null,
                    element_id: el ? el.id : null,
                    element_name: rich.element_name,
                    element_href: rich.element_href,
                    element_aria_label: rich.element_aria_label,
                    element_testid: rich.element_testid,
                    element_placeholder: rich.element_placeholder,
                    field_label: rich.field_label,
                    element_text: el ? (el.textContent || '').trim().substring(0, 100) : null,
                    position: { clientX: e.clientX, clientY: e.clientY },
                    page_url: window.location.href,
                    // Nouveaux champs Section 9
                    input_type: rich.input_type,
                    is_required: rich.is_required,
                    validation_pattern: rich.validation_pattern,
                    dom_depth: rich.dom_depth,
                    dom_path: rich.dom_path,
                    page_load_time_ms: rich.page_load_time_ms,
                    is_page_ready: document.readyState === 'complete'
                });
            } catch(clickErr) {
                console.log('[RECORDER] Erreur click handler:', clickErr.message);
            }
        }, true);
        console.log('[RECORDER] Click listener OK');

    } catch(criticalErr) {
        console.log('[RECORDER] ERREUR CRITIQUE listeners:', criticalErr.message);
    }
    console.log('[RECORDER] CHECKPOINT 0.9: Listeners critiques attachés');
    
    // ===== RESTE DU CODE DANS TRY-CATCH GLOBAL =====
    try {
    
    // ===== FONCTIONS UTILITAIRES (non critiques) =====
    
    // Générer un sélecteur CSS unique
    function getSelector(el) {
        if (!el || el.nodeType !== Node.ELEMENT_NODE) return '';
        if (el.id) return '#' + el.id;
        
        let path = [];
        while (el && el.nodeType === Node.ELEMENT_NODE) {
            let selector = el.tagName.toLowerCase();
            if (el.id) {
                selector = '#' + el.id;
                path.unshift(selector);
                break;
            }
            if (el.className && typeof el.className === 'string') {
                const classes = el.className.trim().split(/\\s+/).filter(c => c && !c.match(/^[0-9]/)).slice(0, 3);
                if (classes.length > 0) {
                    selector += '.' + classes.join('.');
                }
            }
            
            let sibling = el;
            let nth = 1;
            while (sibling = sibling.previousElementSibling) {
                if (sibling.tagName === el.tagName) nth++;
            }
            if (nth > 1) selector += ':nth-of-type(' + nth + ')';
            
            path.unshift(selector);
            el = el.parentElement;
            if (path.length > 5) break;
        }
        return path.join(' > ');
    }
    
    // Obtenir des sélecteurs alternatifs (robustes, pour fallback). Priorité Playwright : data-testid en tête.
    function getAlternativeSelectors(el) {
        if (!el) return [];
        const tag = el.tagName.toLowerCase();
        const alts = [];
        const testid = el.getAttribute && el.getAttribute('data-testid');
        if (testid) alts.push('[data-testid="' + testid.replace(/"/g, '\\\\"') + '"]');
        if (el.name) alts.push(tag ? tag + '[name="' + el.name + '"]' : '[name="' + el.name + '"]');
        if (el.getAttribute && el.getAttribute('aria-label')) alts.push('[aria-label="' + el.getAttribute('aria-label').replace(/"/g, '\\\\"') + '"]');
        if (el.getAttribute && el.getAttribute('placeholder')) alts.push(tag + '[placeholder*="' + (el.getAttribute('placeholder') || '').replace(/"/g, '\\\\"').substring(0, 40) + '"]');
        if (el.id) {
            const labelEl = document.querySelector('label[for="' + (el.id || '').replace(/"/g, '\\\\"') + '"]');
            if (labelEl && labelEl.textContent) alts.push('label:has-text("' + (labelEl.textContent || '').trim().replace(/\\s+/g, ' ').substring(0, 30).replace(/"/g, '\\\\"') + '") + ' + tag);
        }
        if (el.getAttribute && el.getAttribute('role')) alts.push('[role="' + el.getAttribute('role') + '"]');
        if (el.type) alts.push(tag + '[type="' + el.type + '"]');
        if (el.id) {
            alts.push('#' + el.id.replace(/([!"#$%&'()*+,.\\/:;<=>?@[\\\\]^`{|}~])/g, '\\\\$1'));
            if (/[-_]\\d{3,}$/.test(el.id)) {
                const prefix = el.id.replace(/[-_]?\\d+$/, '');
                if (prefix) alts.push(tag + '[id^="' + prefix + '"]');
            }
        }
        if (el.href && tag === 'a') {
            try {
                const path = (el.pathname || '').split('/').filter(Boolean).pop() || '';
                if (path) alts.push('a[href*="' + path.replace(/"/g, '') + '"]');
            } catch(hr) {}
        }
        const text = (el.textContent || '').trim().replace(/\\s+/g, ' ').substring(0, 50);
        if (text && text.length >= 2 && text.length <= 50) {
            alts.push(tag + ':has-text("' + text.replace(/"/g, '\\\\"') + '")');
        }
        return alts.filter((v, i, a) => v && a.indexOf(v) === i);
    }
    
    // Obtenir le chemin parent
    function getParentPath(el, depth = 6) {
        const path = [];
        let current = el;
        for (let i = 0; i < depth && current && current !== document.body; i++) {
            path.push({
                tag: current.tagName,
                id: current.id || null,
                classes: current.classList ? Array.from(current.classList).slice(0, 5) : [],
                role: current.getAttribute ? current.getAttribute('role') : null,
                type: current.getAttribute ? current.getAttribute('type') : null,
                text: (current.textContent || '').trim().substring(0, 80)
            });
            current = current.parentElement;
        }
        return path;
    }
    
    // ===== NOUVELLE FONCTION: getComputedStyle pour les éléments =====
    function getElementStyles(el) {
        if (!el || !el.getBoundingClientRect) return {};
        try {
            const styles = window.getComputedStyle(el);
            return {
                display: styles.display,
                visibility: styles.visibility,
                opacity: styles.opacity,
                position: styles.position,
                zIndex: styles.zIndex,
                backgroundColor: styles.backgroundColor,
                color: styles.color,
                fontSize: styles.fontSize,
                fontWeight: styles.fontWeight,
                cursor: styles.cursor,
                pointerEvents: styles.pointerEvents
            };
        } catch(e) {
            return {};
        }
    }
    
    // ===== NOUVELLE FONCTION: Support Shadow DOM =====
    function getShadowHostInfo(el) {
        // Vérifier si l'élément est dans un Shadow DOM
        let shadowInfo = null;
        let current = el;
        while (current) {
            if (current.getRootNode && current.getRootNode() instanceof ShadowRoot) {
                const shadowRoot = current.getRootNode();
                shadowInfo = {
                    inShadowDom: true,
                    shadowHost: shadowRoot.host ? getSelector(shadowRoot.host) : null,
                    shadowMode: shadowRoot.mode
                };
                break;
            }
            current = current.parentElement;
        }
        return shadowInfo;
    }
    
    // Injecter listeners dans Shadow DOM
    // Sprint 4 Phase 2.4: Ajout paste + file_upload listeners dans shadow roots
    function injectIntoShadowRoot(shadowRoot, prefix = 'shadow') {
        if (shadowRoot._recorderInjected) return;
        shadowRoot._recorderInjected = true;

        console.log('[RECORDER] Injection dans Shadow DOM:', prefix);

        // Ajouter les mêmes listeners
        shadowRoot.addEventListener('click', function(e) {
            handleClick(e, prefix);
        }, true);

        shadowRoot.addEventListener('input', function(e) {
            handleInput(e, prefix);
        }, true);

        shadowRoot.addEventListener('change', function(e) {
            handleChange(e, prefix);
        }, true);

        // Paste listener dans Shadow DOM
        shadowRoot.addEventListener('paste', function(e) {
            try {
                const el = e.target;
                let pastedValue = '';
                if (e.clipboardData && e.clipboardData.getData) {
                    pastedValue = e.clipboardData.getData('text/plain');
                }
                const rich = getRichSelectors(el);
                sendEvent({
                    type: 'paste',
                    timestamp: Date.now(),
                    selector: prefix + '/' + (rich.selector || getSelector(el)),
                    selector_alternatives: rich.selector_alternatives || getAlternativeSelectors(el),
                    element_tag: el.tagName,
                    element_id: el.id || null,
                    element_name: rich.element_name,
                    value: pastedValue.substring(0, 500),
                    value_length: pastedValue.length,
                    page_url: window.location.href,
                    in_iframe: false,
                    in_shadow_dom: true
                });
            } catch(pasteErr) {
                console.log('[RECORDER] Erreur paste handler (shadow):', pasteErr.message);
            }
        }, true);

        // File upload listener dans Shadow DOM
        shadowRoot.addEventListener('change', function(e) {
            try {
                const el = e.target;
                if (!el || el.tagName !== 'INPUT' || (el.getAttribute('type') || '').toLowerCase() !== 'file') return;
                const fileNames = el.files ? Array.from(el.files).map(function(f) { return f.name; }) : [];
                if (fileNames.length === 0) return;
                const rich = getRichSelectors(el);
                sendEvent({
                    type: 'file_upload',
                    timestamp: Date.now(),
                    selector: prefix + '/' + (rich.selector || getSelector(el)),
                    selector_alternatives: rich.selector_alternatives || getAlternativeSelectors(el),
                    element_tag: el.tagName,
                    element_id: el.id || null,
                    element_name: rich.element_name,
                    file_names: fileNames,
                    file_count: fileNames.length,
                    page_url: window.location.href,
                    in_iframe: false,
                    in_shadow_dom: true
                });
            } catch(fileErr) {
                console.log('[RECORDER] Erreur file_upload handler (shadow):', fileErr.message);
            }
        }, true);
    }

    // Scanner et injecter dans tous les Shadow DOM existants (#145: custom elements only)
    function scanForShadowDom() {
        const allElements = document.querySelectorAll(':defined');
        allElements.forEach((el, index) => {
            if (el.shadowRoot) {
                injectIntoShadowRoot(el.shadowRoot, 'shadow-' + (el.id || el.tagName + index));
            }
        });
    }

    // ===== Sprint 4 Phase 2.4: Traversée récursive Shadow DOM =====
    // Limite de profondeur max=15 pour éviter stack overflow (#32)
    function attachToShadowRoots(root, depth) {
        if (!depth) depth = 0;
        if (depth > 15) return;
        try {
            root.querySelectorAll('*').forEach(function(el) {
                if (el.shadowRoot) {
                    var shadowPrefix = 'shadow-' + (el.id || el.tagName.toLowerCase() + '-' + Math.random().toString(36).substring(2, 6));
                    injectIntoShadowRoot(el.shadowRoot, shadowPrefix);
                    // Récursion: traverser les shadow roots imbriqués
                    attachToShadowRoots(el.shadowRoot, depth + 1);
                }
            });
        } catch(shadowErr) {
            console.log('[RECORDER] Erreur attachToShadowRoots:', shadowErr.message);
        }
    }
    
    // sendEvent est déjà défini en haut du script (version critique)
    
    // ===== DÉTECTION DES IFRAMES =====
    // Sprint 4 Phase 2.4: Cross-origin iframes safety avec try/catch renforcé
    function detectIframes() {
        let iframes;
        try {
            iframes = document.querySelectorAll('iframe');
        } catch(queryErr) {
            console.log('[RECORDER] Erreur querySelectorAll iframes:', queryErr.message);
            return;
        }

        iframes.forEach((iframe, index) => {
            try {
                if (iframe._recorderDetected) return;
                iframe._recorderDetected = true;

                let rect;
                try {
                    rect = iframe.getBoundingClientRect();
                } catch(rectErr) {
                    rect = {left: 0, top: 0, width: 0, height: 0};
                }

                // Ignorer les iframes invisibles (trackers, pixels, pubs 1x1)
                if (rect.width < 50 && rect.height < 50) {
                    return;
                }

                // Accès sécurisé aux attributs de l'iframe
                let iframeSrc = null;
                try { iframeSrc = iframe.src || null; } catch(e) { /* cross-origin */ }

                // Ignorer les iframes sans URL réelle
                if (!iframeSrc || iframeSrc === 'about:blank' || iframeSrc === 'about:srcdoc' || iframeSrc.startsWith('javascript:')) {
                    return;
                }

                // Blocklist: ne pas instrumenter les iframes tiers (#146: hostname-based)
                var _skipInstrumentation = false;
                try {
                    var _iframeHost = new URL(iframeSrc, window.location.href).hostname.toLowerCase();
                    var _blockedDomains = ['paypal.com','stripe.com','recaptcha.net','gstatic.com','adyen.com','braintreegateway.com','mollie.com','mollie.nl','checkout.com','worldpay.com','klarna.com','hcaptcha.com'];
                    _skipInstrumentation = _blockedDomains.some(function(d) { return _iframeHost === d || _iframeHost.endsWith('.' + d); });
                } catch(urlErr) {
                    _skipInstrumentation = /paypal\.com|stripe\.com|recaptcha\.net|adyen\.com|checkout\.com/i.test(iframeSrc);
                }

                let iframeName = null;
                try { iframeName = iframe.name || null; } catch(e) { /* cross-origin */ }

                let iframeId = null;
                try { iframeId = iframe.id || null; } catch(e) { /* cross-origin */ }

                const eventData = {
                    type: 'iframe_detected',
                    timestamp: Date.now(),
                    selector: getSelector(iframe),
                    selector_alternatives: getAlternativeSelectors(iframe),
                    iframe_src: iframeSrc,
                    iframe_name: iframeName,
                    iframe_id: iframeId,
                    iframe_index: index,
                    position: {
                        x: Math.round(rect.left),
                        y: Math.round(rect.top),
                        width: Math.round(rect.width),
                        height: Math.round(rect.height)
                    },
                    is_payment_iframe: (iframeSrc || '').match(/mollie|stripe|paypal|adyen|braintree|checkout\.com|worldpay|klarna|afterpay|square|2checkout|authorize\.net|sagepay|cybersource/i) ? true : false,
                    detected_psp: (function(src) {
                        if (!src) return null;
                        var s = src.toLowerCase();
                        var psps = {
                            'stripe': /stripe\.com/,
                            'adyen': /adyen\.com/,
                            'paypal': /paypal\.com/,
                            'braintree': /braintree/,
                            'mollie': /mollie\.(com|nl)/,
                            'checkout.com': /checkout\.com/,
                            'worldpay': /worldpay/,
                            'klarna': /klarna/,
                            'afterpay': /afterpay/,
                            'square': /square(up)?\.com/,
                            '2checkout': /2checkout/,
                            'authorize.net': /authorize\.net/,
                            'sagepay': /sagepay|opayo/,
                            'cybersource': /cybersource/,
                            'ngenius': /ngenius|network\.ae/,
                            'paytr': /paytr/,
                            'iyzico': /iyzico|iyzipay/
                        };
                        for (var name in psps) {
                            if (psps[name].test(s)) return name;
                        }
                        return null;
                    })(iframeSrc),
                    page_url: window.location.href,
                    is_cross_origin: false
                };

                // Tenter d'injecter les listeners dans l'iframe (same-origin uniquement)
                // Skip instrumentation pour les iframes tierces (paiement, captcha)
                if (!_skipInstrumentation) {
                    try {
                        const contentDoc = iframe.contentDocument;
                        if (contentDoc) {
                            injectListenersInDocument(contentDoc, 'iframe:' + (iframeId || iframeName || index));
                            console.log('[RECORDER] Listeners injectés dans iframe same-origin:', iframeSrc);
                        } else {
                            eventData.is_cross_origin = true;
                            console.log('[RECORDER] WARNING: iframe cross-origin détectée (contentDocument null), src:', iframeSrc);
                        }
                    } catch(crossOriginErr) {
                        eventData.is_cross_origin = true;
                        console.log('[RECORDER] WARNING: iframe cross-origin (SecurityError), src:', iframeSrc, '- Message:', crossOriginErr.message);
                    }

                    // Tentative supplémentaire via contentWindow (avec protection cross-origin)
                    if (eventData.is_cross_origin) {
                        try {
                            const contentWin = iframe.contentWindow;
                            if (contentWin) {
                                try {
                                    const testAccess = contentWin.document;
                                    if (testAccess) {
                                        injectListenersInDocument(testAccess, 'iframe:' + (iframeId || iframeName || index));
                                        eventData.is_cross_origin = false;
                                    }
                                } catch(secErr) {
                                    console.log('[RECORDER] iframe cross-origin confirmée (SecurityError sur contentWindow.document):', iframeSrc);
                                }
                            }
                        } catch(winErr) {}
                    }
                } else {
                    eventData.is_cross_origin = true;
                    console.log('[RECORDER] iframe tierce ignorée (blocklist):', iframeSrc.substring(0, 60));
                }

                sendEvent(eventData);
            } catch(iframeErr) {
                console.log('[RECORDER] Erreur traitement iframe #' + index + ':', iframeErr.message);
            }
        });
    }
    
    // Observer les nouveaux iframes (avec protection robuste)
    const iframeObserver = new MutationObserver(() => {
        detectIframes();
    });
    
    function startIframeObserver() {
        try {
            if (document.body && document.body.nodeType === 1) {
                iframeObserver.observe(document.body, { childList: true, subtree: true });
            }
        } catch(e) {
            // Silencieux - l'observer n'est pas critique
        }
    }
    
    // Essayer maintenant, sinon au DOMContentLoaded
    startIframeObserver();
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', startIframeObserver);
    }
    
    // Détection initiale + retry pour iframes PSP lentes (#37)
    setTimeout(detectIframes, 1000);
    setInterval(detectIframes, 3000);
    setTimeout(detectIframes, 10000);  // 3ème tentative pour iframes réseau lent
    
    // ===== DÉTECTION DROPDOWN CUSTOM (React Select, Radix UI, Shadcn, etc.) =====
    function detectCustomDropdownSelection(el) {
        if (!el || !el.getAttribute) return null;

        const role = (el.getAttribute('role') || '').toLowerCase();
        const dataValue = el.getAttribute('data-value');
        const isRadix = el.hasAttribute('data-radix-collection-item');
        const parentRole = el.parentElement ? (el.parentElement.getAttribute('role') || '').toLowerCase() : '';
        const classes = (el.className && typeof el.className === 'string') ? el.className.toLowerCase() : '';

        // Patterns de détection d'item dropdown custom
        const isDropdownItem = (
            role === 'option' ||
            role === 'menuitem' ||
            role === 'menuitemradio' ||
            isRadix ||
            (el.tagName === 'LI' && parentRole === 'listbox') ||
            classes.includes('select-option') ||
            classes.includes('select__option') ||
            classes.includes('option') ||
            classes.includes('dropdown-item') ||
            classes.includes('listbox-option') ||
            classes.includes('menu-item') ||
            dataValue !== null
        );

        if (!isDropdownItem) return null;

        // Extraire la valeur sélectionnée
        const selectedText = (el.textContent || '').trim().substring(0, 100);
        const selectedValue = dataValue || el.getAttribute('data-id') || selectedText;

        // Trouver le conteneur/select associé (remonter le DOM)
        let container = null;
        let containerSelector = null;
        let current = el.parentElement;
        for (let i = 0; i < 8 && current && current !== document.body; i++) {
            const cRole = current.getAttribute ? (current.getAttribute('role') || '') : '';
            const cClasses = (current.className && typeof current.className === 'string') ? current.className.toLowerCase() : '';
            const ariaControls = current.getAttribute ? current.getAttribute('aria-controls') : null;

            if (cRole === 'listbox' || cRole === 'menu' || cRole === 'combobox' ||
                cClasses.includes('select-menu') || cClasses.includes('select__menu') ||
                cClasses.includes('dropdown-menu') || cClasses.includes('listbox') ||
                current.hasAttribute('data-radix-popper-content-wrapper')) {
                container = current;
                containerSelector = getSelector(current);
                break;
            }
            current = current.parentElement;
        }

        return {
            selected_text: selectedText,
            selected_value: selectedValue,
            is_custom_dropdown: true,
            dropdown_type: isRadix ? 'radix' : (classes.includes('select') ? 'react-select' : 'generic'),
            container_selector: containerSelector
        };
    }

    // ===== HANDLERS RÉUTILISABLES (pour Shadow DOM) =====
    function handleClick(e, prefix = '') {
        const el = e.target;
        const rect = el.getBoundingClientRect ? el.getBoundingClientRect() : {left:0,top:0,width:0,height:0};
        const pfx = prefix ? prefix + '/' : '';

        // Détecter si c'est un clic sur un item de dropdown custom
        const dropdownInfo = detectCustomDropdownSelection(el);

        const eventData = {
            type: 'click',
            timestamp: Date.now(),
            selector: pfx + getSelector(el),
            selector_alternatives: getAlternativeSelectors(el),
            element_tag: el.tagName,
            element_id: el.id || null,
            element_classes: el.classList ? Array.from(el.classList).slice(0, 10) : [],
            element_text: (el.textContent || '').trim().substring(0, 200),
            element_role: el.getAttribute ? el.getAttribute('role') : null,
            element_type: el.getAttribute ? el.getAttribute('type') : null,
            element_name: el.getAttribute ? el.getAttribute('name') : null,
            element_value: el.value || null,
            element_href: el.href || null,
            element_testid: el.getAttribute ? el.getAttribute('data-testid') : null,
            element_placeholder: el.getAttribute ? el.getAttribute('placeholder') : null,
            field_label: typeof getFieldLabelForEl === 'function' ? getFieldLabelForEl(el) : null,
            position: {
                x: Math.round(rect.left + rect.width/2),
                y: Math.round(rect.top + rect.height/2),
                clientX: e.clientX,
                clientY: e.clientY,
                pageX: e.pageX,
                pageY: e.pageY
            },
            computed_styles: getElementStyles(el),
            shadow_dom: getShadowHostInfo(el),
            parent_path: getParentPath(el),
            page_url: window.location.href,
            in_iframe: prefix ? true : false,
            viewport: {width: window.innerWidth, height: window.innerHeight},
            scroll: {x: window.scrollX, y: window.scrollY}
        };

        // Enrichir avec les infos dropdown custom
        if (dropdownInfo) {
            eventData.selected_text = dropdownInfo.selected_text;
            eventData.selected_value = dropdownInfo.selected_value;
            eventData.is_custom_dropdown = true;
            eventData.dropdown_type = dropdownInfo.dropdown_type;
            eventData.container_selector = dropdownInfo.container_selector;
            console.log('[RECORDER] Dropdown custom détecté:', dropdownInfo.dropdown_type, '- Valeur:', dropdownInfo.selected_text);
        }

        sendEvent(eventData);
    }
    
    // #150: getFieldLabelForEl supprimé — utiliser getFieldLabel() à la place
    var getFieldLabelForEl = getFieldLabel;
    // Détection autofill navigateur (#48)
    function isAutofilled(el) {
        // #147: try each pseudo-selector independently (Firefox throws on :-webkit-autofill)
        var filled = false;
        try { filled = el.matches(':-webkit-autofill'); } catch(e) {}
        if (!filled) { try { filled = el.matches(':autofill'); } catch(e) {} }
        return filled ||
            (el.hasAttribute && el.hasAttribute('data-com-onepassword-filled')) ||
            (el.hasAttribute && el.hasAttribute('data-lpignore'));
    }

    function handleInput(e, prefix = '') {
        const el = e.target;
        if (!el || !el.tagName) return;  // Guard: null/text node (#127)
        const pfx = prefix ? prefix + '/' : '';
        const isContentEditable = el.isContentEditable === true;
        if (el._inputTimeout) clearTimeout(el._inputTimeout);
        el._inputTimeout = setTimeout(function() {
            const rich = getRichSelectors(el);
            // Sprint 4 Phase 2.4: Support contenteditable
            const capturedValue = isContentEditable ? (el.textContent || '') : (el.value || '');
            sendEvent({
                type: 'input',
                timestamp: Date.now(),
                event_timestamp: new Date().toISOString(),
                selector: pfx + (rich.selector || getSelector(el)),
                selector_alternatives: rich.selector_alternatives || getAlternativeSelectors(el),
                element_tag: el.tagName,
                element_id: el.id || null,
                element_name: rich.element_name,
                element_type: el.getAttribute ? el.getAttribute('type') : null,
                element_placeholder: rich.element_placeholder,
                element_testid: rich.element_testid,
                element_aria_label: rich.element_aria_label,
                field_label: rich.field_label || getFieldLabelForEl(el),
                value_length: capturedValue.length,
                value_entered: (el.getAttribute && el.getAttribute('type') === 'password') ? '***' : capturedValue,
                contenteditable: isContentEditable,
                is_autofill: isAutofilled(el),
                computed_styles: getElementStyles(el),
                shadow_dom: getShadowHostInfo(el),
                page_url: window.location.href,
                in_iframe: prefix ? true : false,
                // Nouveaux champs Section 9
                input_type: rich.input_type,
                is_required: rich.is_required,
                validation_pattern: rich.validation_pattern,
                dom_depth: rich.dom_depth,
                dom_path: rich.dom_path,
                page_load_time_ms: rich.page_load_time_ms,
                is_page_ready: document.readyState === 'complete'
            });
        }, 500);
    }
    
    function handleChange(e, prefix = '') {
        const el = e.target;
        const pfx = prefix ? prefix + '/' : '';
        const rich = getRichSelectors(el);
        sendEvent({
            type: 'change',
            timestamp: Date.now(),
            event_timestamp: new Date().toISOString(),
            selector: pfx + (rich.selector || getSelector(el)),
            selector_alternatives: rich.selector_alternatives || getAlternativeSelectors(el),
            element_tag: el.tagName,
            element_id: el.id || null,
            element_name: rich.element_name,
            element_type: el.getAttribute ? el.getAttribute('type') : null,
            element_placeholder: rich.element_placeholder,
            element_testid: rich.element_testid,
            element_aria_label: rich.element_aria_label,
            field_label: rich.field_label,
            new_value: el.type === 'password' ? '***' : (el.value || '').substring(0, 100),
            checked: el.checked,
            selected_index: el.selectedIndex,
            selected_text: el.options && el.selectedIndex >= 0 ? el.options[el.selectedIndex].text : null,
            computed_styles: getElementStyles(el),
            shadow_dom: getShadowHostInfo(el),
            page_url: window.location.href,
            in_iframe: prefix ? true : false,
            // Nouveaux champs Section 9
            input_type: rich.input_type,
            is_required: rich.is_required,
            validation_pattern: rich.validation_pattern,
            dom_depth: rich.dom_depth,
            dom_path: rich.dom_path,
            page_load_time_ms: rich.page_load_time_ms,
            is_page_ready: document.readyState === 'complete'
        });
    }
    
    // ===== INJECTION DES LISTENERS =====
    function injectListenersInDocument(doc, prefix = '') {
        // Guard: ne pas réattacher sur document principal (déjà un listener click ligne 252)
        if (doc === document) return;
        const pfx = prefix ? prefix + '/' : '';
        
        // CLICK - utiliser le handler réutilisable
        doc.addEventListener('click', function(e) {
            console.log('[RECORDER] Click détecté sur:', e.target.tagName);
            handleClick(e, prefix);
        }, true);
        
        // TOUCHEND - pour les appareils tactiles (mobile)
        // Sur certains navigateurs, click ne se déclenche pas en mode touch
        doc.addEventListener('touchend', function(e) {
            // Éviter le double événement si click se déclenche aussi
            if (e.target._lastTouchEnd && Date.now() - e.target._lastTouchEnd < 300) return;
            e.target._lastTouchEnd = Date.now();
            
            const touch = e.changedTouches[0];
            if (!touch) return;
            
            const el = document.elementFromPoint(touch.clientX, touch.clientY) || e.target;
            console.log('[RECORDER] Touch détecté sur:', el.tagName);
            
            const rect = el.getBoundingClientRect ? el.getBoundingClientRect() : {left:0,top:0,width:0,height:0};
            sendEvent({
                type: 'tap',
                timestamp: Date.now(),
                selector: pfx + getSelector(el),
                selector_alternatives: getAlternativeSelectors(el),
                element_tag: el.tagName,
                element_id: el.id || null,
                element_classes: el.classList ? Array.from(el.classList).slice(0, 10) : [],
                element_text: (el.textContent || '').trim().substring(0, 200),
                element_role: el.getAttribute ? el.getAttribute('role') : null,
                element_type: el.getAttribute ? el.getAttribute('type') : null,
                element_name: el.getAttribute ? el.getAttribute('name') : null,
                element_value: el.value || null,
                element_href: el.href || null,
                position: {
                    x: Math.round(rect.left + rect.width/2), 
                    y: Math.round(rect.top + rect.height/2),
                    touchX: touch.clientX,
                    touchY: touch.clientY,
                    pageX: touch.pageX,
                    pageY: touch.pageY
                },
                computed_styles: getElementStyles(el),
                shadow_dom: getShadowHostInfo(el),
                parent_path: getParentPath(el),
                page_url: window.location.href,
                in_iframe: prefix ? true : false,
                viewport: {width: window.innerWidth, height: window.innerHeight},
                scroll: {x: window.scrollX, y: window.scrollY},
                is_touch: true
            });
        }, true);
        
        // POINTERDOWN supprimé (Sprint 1 Phase 2.1) - le listener click capture phase est suffisant
        // et évite les doublons. Le type 'pointer' n'est pas utilisé par auto_to_site_config.

        // DOUBLE-CLICK
        doc.addEventListener('dblclick', function(e) {
            const el = e.target;
            const rect = el.getBoundingClientRect ? el.getBoundingClientRect() : {left:0,top:0,width:0,height:0};
            sendEvent({
                type: 'dblclick',
                timestamp: Date.now(),
                selector: pfx + getSelector(el),
                selector_alternatives: getAlternativeSelectors(el),
                element_tag: el.tagName,
                element_text: (el.textContent || '').trim().substring(0, 100),
                position: {x: Math.round(rect.left + rect.width/2), y: Math.round(rect.top + rect.height/2)},
                computed_styles: getElementStyles(el),
                page_url: window.location.href,
                in_iframe: prefix ? true : false
            });
        }, true);
        
        // CONTEXT MENU (clic droit)
        doc.addEventListener('contextmenu', function(e) {
            const el = e.target;
            const rect = el.getBoundingClientRect ? el.getBoundingClientRect() : {left:0,top:0,width:0,height:0};
            sendEvent({
                type: 'contextmenu',
                timestamp: Date.now(),
                selector: pfx + getSelector(el),
                element_tag: el.tagName,
                position: {x: Math.round(rect.left + rect.width/2), y: Math.round(rect.top + rect.height/2)},
                page_url: window.location.href,
                in_iframe: prefix ? true : false
            });
        }, true);
        
        // INPUT (saisie dans champs) - avec computed_styles et shadow_dom
        // Sprint 4 Phase 2.4: Support contenteditable
        doc.addEventListener('input', function(e) {
            const el = e.target;
            const isContentEditable = el.isContentEditable === true;

            // Accepter INPUT/TEXTAREA/SELECT classiques OU les éléments contenteditable
            if (!['INPUT', 'TEXTAREA', 'SELECT'].includes(el.tagName) && !isContentEditable) return;

            // Tracker le champ comme interagi (pour filtre field_error)
            try { window._recorderInteractedFields.add(getSimpleSelector(el)); } catch(e) {}

            clearTimeout(el._inputTimeout);
            el._inputTimeout = setTimeout(() => {
                // Pour contenteditable: capturer textContent au lieu de value
                const capturedValue = isContentEditable ? (el.textContent || '') : (el.value || '');

                sendEvent({
                    type: 'input',
                    timestamp: Date.now(),
                    selector: pfx + getSelector(el),
                    selector_alternatives: getAlternativeSelectors(el),
                    element_tag: el.tagName,
                    element_id: el.id || null,
                    element_type: el.type || null,
                    element_name: el.name || null,
                    element_placeholder: el.placeholder || null,
                    element_testid: el.getAttribute ? el.getAttribute('data-testid') : null,
                    field_label: el.id ? (doc.querySelector('label[for="' + el.id.replace(/"/g, '\\\\"') + '"]')?.textContent?.trim() || null) : null,
                    value_entered: capturedValue,
                    contenteditable: isContentEditable,
                    computed_styles: getElementStyles(el),
                    shadow_dom: getShadowHostInfo(el),
                    page_url: window.location.href,
                    in_iframe: prefix ? true : false
                });
            }, 500);
        }, true);
        
        // CHANGE (select, checkbox, radio) - avec computed_styles et shadow_dom
        doc.addEventListener('change', function(e) {
            const el = e.target;
            const isSelect = el.tagName === 'SELECT';
            const isCheckbox = el.type === 'checkbox';
            const isRadio = el.type === 'radio';

            if (!isSelect && !isCheckbox && !isRadio) return;

            // Tracker le champ comme interagi (pour filtre field_error)
            try { window._recorderInteractedFields.add(getSimpleSelector(el)); } catch(e) {}

            sendEvent({
                type: isSelect ? 'select' : 'change',
                timestamp: Date.now(),
                selector: pfx + getSelector(el),
                selector_alternatives: getAlternativeSelectors(el),
                element_tag: el.tagName,
                element_id: el.id || null,
                element_name: el.name || null,
                element_type: el.type || null,
                selected_value: el.value,
                computed_styles: getElementStyles(el),
                shadow_dom: getShadowHostInfo(el),
                selected_text: isSelect ? (el.options[el.selectedIndex]?.text || null) : null,
                checked: isCheckbox || isRadio ? el.checked : null,
                page_url: window.location.href,
                in_iframe: prefix ? true : false
            });
        }, true);
        
        // FOCUS
        doc.addEventListener('focus', function(e) {
            const el = e.target;
            if (!el.tagName || !['INPUT', 'TEXTAREA', 'SELECT', 'BUTTON', 'A'].includes(el.tagName)) return;

            // Tracker le champ comme interagi (pour filtre field_error)
            if (['INPUT', 'TEXTAREA', 'SELECT'].includes(el.tagName)) {
                try { window._recorderInteractedFields.add(getSimpleSelector(el)); } catch(e) {}
            }

            sendEvent({
                type: 'focus',
                timestamp: Date.now(),
                selector: pfx + getSelector(el),
                selector_alternatives: getAlternativeSelectors(el),
                element_tag: el.tagName,
                element_id: el.id || null,
                element_type: el.type || null,
                element_name: el.name || null,
                page_url: window.location.href,
                in_iframe: prefix ? true : false
            });
        }, true);
        
        // BLUR
        doc.addEventListener('blur', function(e) {
            const el = e.target;
            if (!el.tagName || !['INPUT', 'TEXTAREA', 'SELECT'].includes(el.tagName)) return;
            
            sendEvent({
                type: 'blur',
                timestamp: Date.now(),
                selector: pfx + getSelector(el),
                element_tag: el.tagName,
                element_id: el.id || null,
                element_name: el.name || null,
                final_value: el.value || null,
                page_url: window.location.href,
                in_iframe: prefix ? true : false
            });
        }, true);
        
        // KEYDOWN (touches spéciales : Enter, Tab, Escape)
        doc.addEventListener('keydown', function(e) {
            const specialKeys = ['Enter', 'Tab', 'Escape', 'ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight', 'Backspace', 'Delete'];
            if (!specialKeys.includes(e.key) && !e.ctrlKey && !e.altKey && !e.metaKey) return;
            
            const el = e.target;
            sendEvent({
                type: 'keydown',
                timestamp: Date.now(),
                key: e.key,
                code: e.code,
                ctrl: e.ctrlKey,
                alt: e.altKey,
                shift: e.shiftKey,
                meta: e.metaKey,
                selector: pfx + getSelector(el),
                element_tag: el.tagName,
                element_id: el.id || null,
                page_url: window.location.href,
                in_iframe: prefix ? true : false
            });
        }, true);
        
        // SUBMIT (formulaires)
        doc.addEventListener('submit', function(e) {
            const form = e.target;
            sendEvent({
                type: 'submit',
                timestamp: Date.now(),
                selector: pfx + getSelector(form),
                form_id: form.id || null,
                form_name: form.name || null,
                form_action: form.action || null,
                form_method: form.method || null,
                page_url: window.location.href,
                in_iframe: prefix ? true : false
            });
        }, true);

        // ===== PASTE (capture du collage) - Sprint 4 Phase 2.4 =====
        doc.addEventListener('paste', function(e) {
            try {
                const el = e.target;
                let pastedValue = '';
                if (e.clipboardData && e.clipboardData.getData) {
                    pastedValue = e.clipboardData.getData('text/plain');
                }
                const rich = getRichSelectors(el);
                sendEvent({
                    type: 'paste',
                    timestamp: Date.now(),
                    selector: pfx + (rich.selector || getSelector(el)),
                    selector_alternatives: rich.selector_alternatives || getAlternativeSelectors(el),
                    element_tag: el.tagName,
                    element_id: el.id || null,
                    element_name: rich.element_name,
                    element_type: el.getAttribute ? el.getAttribute('type') : null,
                    element_placeholder: rich.element_placeholder,
                    field_label: rich.field_label || getFieldLabelForEl(el),
                    value: pastedValue.substring(0, 500),
                    value_length: pastedValue.length,
                    page_url: window.location.href,
                    in_iframe: prefix ? true : false,
                    dom_depth: rich.dom_depth,
                    dom_path: rich.dom_path,
                    page_load_time_ms: rich.page_load_time_ms
                });
                console.log('[RECORDER] Paste détecté, longueur:', pastedValue.length);
            } catch(pasteErr) {
                console.log('[RECORDER] Erreur paste handler:', pasteErr.message);
            }
        }, true);

        // ===== FILE UPLOAD (détection upload fichier) - Sprint 4 Phase 2.4 =====
        doc.addEventListener('change', function(e) {
            try {
                const el = e.target;
                // Filtrer uniquement les input[type="file"]
                if (!el || el.tagName !== 'INPUT' || (el.getAttribute('type') || '').toLowerCase() !== 'file') return;

                const fileNames = el.files ? Array.from(el.files).map(function(f) { return f.name; }) : [];
                const fileSizes = el.files ? Array.from(el.files).map(function(f) { return f.size; }) : [];
                const fileTypes = el.files ? Array.from(el.files).map(function(f) { return f.type; }) : [];

                if (fileNames.length === 0) return;

                const rich = getRichSelectors(el);
                sendEvent({
                    type: 'file_upload',
                    timestamp: Date.now(),
                    selector: pfx + (rich.selector || getSelector(el)),
                    selector_alternatives: rich.selector_alternatives || getAlternativeSelectors(el),
                    element_tag: el.tagName,
                    element_id: el.id || null,
                    element_name: rich.element_name,
                    field_label: rich.field_label || getFieldLabelForEl(el),
                    file_names: fileNames,
                    file_sizes: fileSizes,
                    file_types: fileTypes,
                    file_count: fileNames.length,
                    accept_attribute: el.getAttribute('accept') || null,
                    multiple: el.hasAttribute('multiple'),
                    page_url: window.location.href,
                    in_iframe: prefix ? true : false,
                    dom_depth: rich.dom_depth,
                    dom_path: rich.dom_path,
                    page_load_time_ms: rich.page_load_time_ms
                });
                console.log('[RECORDER] File upload détecté:', fileNames.join(', '));
            } catch(fileErr) {
                console.log('[RECORDER] Erreur file_upload handler:', fileErr.message);
            }
        }, true);
    }
    
    // Injecter dans le document principal
    injectListenersInDocument(document, '');
    console.log('[RECORDER] CHECKPOINT 1: Listeners injectés dans document');
    
    // ===== SCROLL (throttled) =====
    let scrollTimeout = null;
    window.addEventListener('scroll', function(e) {
        const now = Date.now();
        if (now - window._lastScrollTime < 300) return; // Throttle 300ms
        
        clearTimeout(scrollTimeout);
        scrollTimeout = setTimeout(() => {
            const scrollX = window.scrollX || window.pageXOffset;
            const scrollY = window.scrollY || window.pageYOffset;
            
            // Ignorer les petits mouvements
            if (Math.abs(scrollX - window._lastScrollPos.x) < 50 && Math.abs(scrollY - window._lastScrollPos.y) < 50) return;
            
            window._lastScrollTime = now;
            window._lastScrollPos = {x: scrollX, y: scrollY};
            
            sendEvent({
                type: 'scroll',
                timestamp: now,
                scroll_x: scrollX,
                scroll_y: scrollY,
                viewport_height: window.innerHeight,
                document_height: document.documentElement.scrollHeight,
                scroll_percent: Math.round((scrollY / (document.documentElement.scrollHeight - window.innerHeight)) * 100),
                page_url: window.location.href
            });
        }, 200);
    }, true);
    console.log('[RECORDER] CHECKPOINT 2: Scroll listener ajouté');
    
    // ===== M6: MutationObserver OPTIMISÉ (Sprint 3) =====
    // Cible les <form> et conteneurs checkout en priorité, fallback sur body
    // Filtre les mutations non pertinentes pour réduire la charge CPU
    console.log('[RECORDER] CHECKPOINT 3: Avant MutationObserver');

    // ===== DOM_MUTATION: Détection de phases SPA (Sprint 4 Phase 2.7) =====
    // Throttle: max 1 événement dom_mutation par seconde
    var _lastDomMutationTime = 0;
    var _SPA_STRUCTURAL_TAGS = {FORM: true, FIELDSET: true, SECTION: true};

    function checkStructuralDomMutation(mutations) {
        try {
            var now = Date.now();
            // Throttle: max 1 événement dom_mutation par seconde
            if (now - _lastDomMutationTime < 1000) return;

            var addedForms = 0;
            var removedForms = 0;

            for (var mi = 0; mi < mutations.length; mi++) {
                var mutation = mutations[mi];
                if (mutation.type !== 'childList') continue;

                // Compter les <form>, <fieldset>, <section> ajoutés
                for (var aj = 0; aj < mutation.addedNodes.length; aj++) {
                    var anode = mutation.addedNodes[aj];
                    if (anode.nodeType === Node.ELEMENT_NODE) {
                        if (_SPA_STRUCTURAL_TAGS[anode.tagName]) {
                            addedForms++;
                        }
                        // Vérifier aussi les enfants directs (1 niveau)
                        if (anode.querySelectorAll) {
                            var achildren = anode.querySelectorAll('form, fieldset, section');
                            addedForms += achildren.length;
                        }
                    }
                }

                // Compter les <form>, <fieldset>, <section> supprimés
                for (var rj = 0; rj < mutation.removedNodes.length; rj++) {
                    var rnode = mutation.removedNodes[rj];
                    if (rnode.nodeType === Node.ELEMENT_NODE) {
                        if (_SPA_STRUCTURAL_TAGS[rnode.tagName]) {
                            removedForms++;
                        }
                        if (rnode.querySelectorAll) {
                            var rchildren = rnode.querySelectorAll('form, fieldset, section');
                            removedForms += rchildren.length;
                        }
                    }
                }
            }

            // Émettre un événement dom_mutation seulement si des éléments structurels ont changé
            if (addedForms > 0 || removedForms > 0) {
                _lastDomMutationTime = now;
                sendEvent({
                    type: 'dom_mutation',
                    timestamp: now,
                    added_forms: addedForms,
                    removed_forms: removedForms,
                    page_url: window.location.href,
                    page_load_time_ms: getPageLoadTime(),
                    is_page_ready: document.readyState === 'complete'
                });
                console.log('[RECORDER] dom_mutation: +' + addedForms + ' / -' + removedForms + ' structural elements');
            }
        } catch(domMutErr) {
            // Silencieux - ne pas casser l'observer existant
        }
    }

    try {
        let lastBodyHTML = document.body ? document.body.innerHTML.length : 0;

        // rAF batching: grouper les mutations avant traitement (#43)
        var _pendingMutations = [];
        var _rafScheduled = false;

        function processBatchedMutations() {
            _rafScheduled = false;
            var allMutations = _pendingMutations;
            _pendingMutations = [];

            // Détecter les changements structurels (form/fieldset/section)
            checkStructuralDomMutation(allMutations);

            // Filtre: ignorer les mutations non pertinentes
            var hasRelevantMutation = false;
            var addedNodeCount = 0;

            for (var i = 0; i < allMutations.length; i++) {
                var mutation = allMutations[i];
                if (mutation.type === 'childList' && (mutation.addedNodes.length > 0 || mutation.removedNodes.length > 0)) {
                    for (var j = 0; j < mutation.addedNodes.length; j++) {
                        if (mutation.addedNodes[j].nodeType === Node.ELEMENT_NODE) {
                            addedNodeCount++;
                            hasRelevantMutation = true;
                        }
                    }
                }
            }

            if (!hasRelevantMutation) return;

            // Vérifier si le DOM a changé significativement
            if (addedNodeCount > 5) {
                var currentLength = document.body ? document.body.innerHTML.length : 0;
                var significantChange = Math.abs(currentLength - lastBodyHTML) > 1000;

                if (significantChange) {
                    lastBodyHTML = currentLength;
                    console.log('[RECORDER] Changement DOM significatif détecté (' + addedNodeCount + ' noeuds)');
                    scanForShadowDom();
                    detectIframes();
                    scanFormFields();
                    detectWizardStep();
                }
            }

            // Chercher les nouveaux éléments avec Shadow DOM
            for (var i = 0; i < allMutations.length; i++) {
                var mutation = allMutations[i];
                for (var j = 0; j < mutation.addedNodes.length; j++) {
                    var node = mutation.addedNodes[j];
                    if (node.nodeType === Node.ELEMENT_NODE) {
                        if (node.shadowRoot) {
                            injectIntoShadowRoot(node.shadowRoot, 'shadow-dynamic-' + (node.id || node.tagName));
                        }
                        if (node.querySelectorAll) {
                            var children = node.querySelectorAll('*');
                            var limit = Math.min(children.length, 100);
                            for (var k = 0; k < limit; k++) {
                                if (children[k].shadowRoot) {
                                    injectIntoShadowRoot(children[k].shadowRoot, 'shadow-child-' + (children[k].id || children[k].tagName));
                                }
                            }
                        }
                    }
                }
            }
        }

        const domChangeObserver = new MutationObserver((mutations) => {
            // rAF batching: accumuler les mutations et traiter au prochain frame (#43)
            for (var i = 0; i < mutations.length; i++) {
                _pendingMutations.push(mutations[i]);
            }
            if (!_rafScheduled) {
                _rafScheduled = true;
                requestAnimationFrame(processBatchedMutations);
            }
        });

        // Cibler les <form> et conteneurs checkout en priorité, fallback sur body
        try {
            // Chercher les forms et conteneurs checkout
            const checkoutSelectors = 'form, [id*="checkout"], [class*="checkout"], [id*="payment"], [class*="payment"], [id*="cart"], [class*="cart"], [data-checkout], [role="form"]';
            const targetElements = document.querySelectorAll(checkoutSelectors);

            if (targetElements.length > 0) {
                // Observer chaque form/conteneur checkout individuellement
                let observedCount = 0;
                targetElements.forEach(el => {
                    try {
                        domChangeObserver.observe(el, {childList: true, subtree: true, attributes: false});
                        observedCount++;
                    } catch(e) { /* élément invalide */ }
                });
                console.log('[RECORDER] MutationObserver activé sur ' + observedCount + ' form/checkout conteneurs');

                // Observer aussi body pour les nouveaux forms qui apparaissent dynamiquement
                // mais avec subtree: false pour limiter le scope
                if (document.body && document.body.nodeType === 1) {
                    domChangeObserver.observe(document.body, {childList: true, subtree: false, attributes: false});
                    console.log('[RECORDER] MutationObserver fallback sur body (childList direct uniquement)');
                }
            } else {
                // Aucun form trouvé: fallback sur body complet (SPA, page dynamique)
                if (document.body && document.body.nodeType === 1) {
                    domChangeObserver.observe(document.body, {childList: true, subtree: true, attributes: false});
                    console.log('[RECORDER] MutationObserver fallback complet sur body (aucun form trouvé)');
                }
            }
        } catch(observeError) {
            // Silencieux - pas critique
        }
    } catch(e) {
        console.log('[RECORDER] MutationObserver erreur:', e.message);
    }
    console.log('[RECORDER] CHECKPOINT 4: MutationObserver configuré');
    
    // ===== DETECTION VARIANTES PRODUIT (#24) =====
    var _VARIANT_PATTERNS = /\b(size|taille|pointure|couleur|color|colour|qty|quantity|quantit[eé]|variant|variante|option|dimension)\b/i;
    function _isVariantField(el) {
        try {
            var n = (el.getAttribute('name') || '').toLowerCase();
            var id = (el.id || '').toLowerCase();
            var lbl = '';
            if (el.labels && el.labels.length > 0) lbl = (el.labels[0].textContent || '').toLowerCase();
            return _VARIANT_PATTERNS.test(n) || _VARIANT_PATTERNS.test(id) || _VARIANT_PATTERNS.test(lbl);
        } catch(e) { return false; }
    }

    // ===== SCAN FORMULAIRE AUTOMATIQUE (form_scan) =====
    // Scanne tous les champs visibles du formulaire et émet un événement form_scan
    var _lastFormScanTime = 0;
    function scanFormFields() {
        try {
            var now = Date.now();
            // Throttle: max 1 scan toutes les 3 secondes
            if (now - _lastFormScanTime < 3000) return;
            _lastFormScanTime = now;

            var fields = [];
            var inputs = document.querySelectorAll('input, select, textarea, [contenteditable="true"]');
            for (var i = 0; i < inputs.length && i < 200; i++) {
                var el = inputs[i];
                // Ignorer les champs cachés et type=hidden
                if (!el) continue;
                if (el.getAttribute && el.getAttribute('type') === 'hidden') continue;
                try {
                    var styles = window.getComputedStyle(el);
                    if (styles.display === 'none' || styles.visibility === 'hidden') continue;
                    if (el.offsetWidth === 0 && el.offsetHeight === 0) continue;
                } catch(styleErr) { continue; }

                var rich = getRichSelectors(el);
                // Détection contexte shipping/billing (#22)
                var addressContext = '';
                try {
                    var acAttr = (el.getAttribute('autocomplete') || '').toLowerCase();
                    var nameAttr = (el.getAttribute('name') || '').toLowerCase();
                    var idAttr = (el.id || '').toLowerCase();
                    var parentForm = el.closest && el.closest('fieldset, [data-address-type], [class*="shipping"], [class*="billing"], [class*="livraison"], [class*="facturation"]');
                    var parentClass = parentForm ? (parentForm.className || '').toLowerCase() : '';
                    var parentId = parentForm ? (parentForm.id || '').toLowerCase() : '';
                    if (acAttr.indexOf('shipping') >= 0 || nameAttr.indexOf('shipping') >= 0 || nameAttr.indexOf('livraison') >= 0 || idAttr.indexOf('shipping') >= 0 || parentClass.indexOf('shipping') >= 0 || parentClass.indexOf('livraison') >= 0 || parentId.indexOf('shipping') >= 0) {
                        addressContext = 'shipping';
                    } else if (acAttr.indexOf('billing') >= 0 || nameAttr.indexOf('billing') >= 0 || nameAttr.indexOf('facturation') >= 0 || idAttr.indexOf('billing') >= 0 || parentClass.indexOf('billing') >= 0 || parentClass.indexOf('facturation') >= 0 || parentId.indexOf('billing') >= 0) {
                        addressContext = 'billing';
                    }
                } catch(ctxErr) {}
                fields.push({
                    selector: rich.selector,
                    selector_alternatives: rich.selector_alternatives,
                    name: el.getAttribute ? (el.getAttribute('name') || '') : '',
                    type: el.getAttribute ? (el.getAttribute('type') || el.tagName.toLowerCase()) : el.tagName.toLowerCase(),
                    label: rich.field_label || '',
                    required: rich.is_required || false,
                    validation_pattern: rich.validation_pattern || null,
                    placeholder: rich.element_placeholder || '',
                    has_value: !!(el.value && el.value.length > 0),
                    element_tag: el.tagName,
                    address_context: addressContext,
                    autocomplete_hint: (el.getAttribute('autocomplete') || ''),
                    is_variant: _isVariantField(el)
                });
            }

            // Détecter checkbox "same as" shipping/billing (#22)
            var sameAsCheckbox = null;
            try {
                var cbxs = document.querySelectorAll('input[type="checkbox"]');
                for (var ci = 0; ci < cbxs.length; ci++) {
                    var cb = cbxs[ci];
                    var cbName = (cb.getAttribute('name') || '').toLowerCase();
                    var cbId = (cb.id || '').toLowerCase();
                    var cbLabel = '';
                    if (cb.labels && cb.labels.length > 0) cbLabel = (cb.labels[0].textContent || '').toLowerCase();
                    if (cbName.indexOf('same') >= 0 || cbId.indexOf('same') >= 0 || cbLabel.indexOf('same') >= 0 ||
                        cbLabel.indexOf('identique') >= 0 || cbLabel.indexOf('même adresse') >= 0 ||
                        cbName.indexOf('ship_to_different') >= 0 || cbId.indexOf('ship_to_different') >= 0) {
                        sameAsCheckbox = {selector: getSelector(cb), checked: cb.checked, label: cbLabel.substring(0, 80)};
                        break;
                    }
                }
            } catch(cbErr) {}

            if (fields.length > 0) {
                var scanEvent = {
                    type: 'form_scan',
                    timestamp: now,
                    page_url: window.location.href,
                    fields: fields,
                    field_count: fields.length,
                    page_load_time_ms: getPageLoadTime()
                };
                if (sameAsCheckbox) scanEvent.same_as_checkbox = sameAsCheckbox;
                // Détection autocomplete adresse (Google Places, Algolia, etc.) (#13)
                try {
                    var addrAutoComplete = null;
                    if (document.querySelector('.pac-container')) addrAutoComplete = 'google_places';
                    else if (document.querySelector('.algolia-places, .ap-suggestion')) addrAutoComplete = 'algolia_places';
                    else if (document.querySelector('[data-addressfinder], .af_list')) addrAutoComplete = 'addressfinder';
                    else if (document.querySelector('.tt-menu, .typeahead')) addrAutoComplete = 'typeahead';
                    if (addrAutoComplete) scanEvent.address_autocomplete = addrAutoComplete;
                } catch(acErr) {}
                sendEvent(scanEvent);
                console.log('[RECORDER] form_scan: ' + fields.length + ' champs détectés');
            }
        } catch(scanErr) {
            console.log('[RECORDER] Erreur scanFormFields:', scanErr.message);
        }
    }

    // ===== DÉTECTION WIZARD / FORMULAIRE MULTI-ÉTAPES (#19) =====
    // Détecte les transitions entre étapes d'un wizard/stepper/accordéon SPA
    var _lastWizardStep = null;
    var _lastWizardCheckTime = 0;

    function detectWizardStep() {
        try {
            var now = Date.now();
            // Throttle: max 1 check toutes les 2 secondes
            if (now - _lastWizardCheckTime < 2000) return;
            _lastWizardCheckTime = now;

            // Patterns de détection d'étapes wizard
            var stepSelectors = [
                '[data-step]', '[data-wizard-step]', '[data-checkout-step]',
                '.step.active', '.wizard-step.active', '.stepper__step--active',
                '.checkout-step.active', '.checkout-step--current',
                '[aria-current="step"]', '[aria-selected="true"][role="tab"]',
                '.accordion-item.active', '.accordion-collapse.show',
                '.tab-pane.active', '.tab-pane.show',
                '.progress-step.current', '.progress-step.active',
            ];

            var currentStep = null;
            var stepIndex = null;
            var stepLabel = null;
            var stepSelector = null;

            for (var si = 0; si < stepSelectors.length; si++) {
                var sel = stepSelectors[si];
                try {
                    var el = document.querySelector(sel);
                    if (!el) continue;
                    // Récupérer l'index/label de l'étape
                    stepSelector = sel;
                    stepIndex = el.getAttribute('data-step') ||
                                el.getAttribute('data-wizard-step') ||
                                el.getAttribute('data-checkout-step') ||
                                el.getAttribute('aria-posinset') || null;
                    stepLabel = (el.getAttribute('aria-label') || el.textContent || '').trim().substring(0, 60);

                    // Chercher un indicateur de progression (stepper)
                    if (!stepIndex) {
                        // Compter les étapes actives et trouver l'index courant
                        var allSteps = document.querySelectorAll(sel.replace('.active', '').replace('.show', '').replace('.current', '').replace('[aria-selected="true"]', '').replace('[aria-current="step"]', ''));
                        if (allSteps.length > 1) {
                            for (var idx = 0; idx < allSteps.length; idx++) {
                                if (allSteps[idx] === el) {
                                    stepIndex = String(idx + 1);
                                    break;
                                }
                            }
                        }
                    }

                    currentStep = (stepIndex || '') + ':' + (stepLabel || '').substring(0, 20);
                    break;
                } catch(selErr) { continue; }
            }

            // Détecter aussi les boutons next/prev pour confirmer un wizard
            if (!currentStep) {
                var nextBtns = document.querySelectorAll('button[type="button"], a.btn, [role="button"]');
                var hasNextPrev = false;
                for (var bi = 0; bi < nextBtns.length && bi < 50; bi++) {
                    var btnText = (nextBtns[bi].textContent || '').trim().toLowerCase();
                    if (/^(next|suivant|continue|continuer|weiter|proceed|step\s*\d)$/i.test(btnText)) {
                        hasNextPrev = true;
                        break;
                    }
                }
                if (!hasNextPrev) return; // Pas un wizard
            }

            // Comparer avec l'étape précédente
            if (currentStep && currentStep !== _lastWizardStep) {
                var prevStep = _lastWizardStep;
                _lastWizardStep = currentStep;

                // Compter les champs visibles (#148: offsetHeight au lieu de getBoundingClientRect)
                var visibleFields = 0;
                try {
                    var inputs = document.querySelectorAll('input:not([type="hidden"]), select, textarea');
                    for (var fi = 0; fi < inputs.length; fi++) {
                        if (inputs[fi].offsetWidth > 0 && inputs[fi].offsetHeight > 0) visibleFields++;
                    }
                } catch(fe) {}

                sendEvent({
                    type: 'wizard_step_change',
                    timestamp: now,
                    page_url: window.location.href,
                    step_index: stepIndex,
                    step_label: stepLabel,
                    step_selector: stepSelector,
                    previous_step: prevStep,
                    current_step: currentStep,
                    visible_fields: visibleFields,
                    page_load_time_ms: getPageLoadTime()
                });
                console.log('[RECORDER] wizard_step_change: ' + (prevStep || 'init') + ' -> ' + currentStep);

                // Re-scanner les champs après changement d'étape
                _lastFormScanTime = 0; // Reset le throttle
                scanFormFields();
            }
        } catch(wizardErr) {
            console.log('[RECORDER] Erreur detectWizardStep:', wizardErr.message);
        }
    }

    // ===== CAPTURE ERREURS FORMULAIRE (#18) =====
    // Observer les champs invalides et les messages d'erreur après soumission
    var _lastFieldErrors = {};
    function detectFieldErrors() {
        try {
            var interacted = window._recorderInteractedFields || new Set();
            // 1. Champs :invalid natifs HTML5
            document.querySelectorAll(':invalid').forEach(function(el) {
                if (el.tagName === 'FORM' || el.tagName === 'FIELDSET') return;
                var key = getSimpleSelector(el);
                // Ne reporter que les champs avec lesquels l'utilisateur a interagi
                if (!interacted.has(key)) return;
                if (_lastFieldErrors[key]) return;
                _lastFieldErrors[key] = true;
                var rich = getRichSelectors(el);
                sendEvent({
                    type: 'field_error',
                    timestamp: Date.now(),
                    selector: rich.selector || key,
                    selector_alternatives: rich.selector_alternatives,
                    element_name: rich.element_name,
                    error_type: 'html5_invalid',
                    validation_message: el.validationMessage || '',
                    page_url: window.location.href
                });
            });
            // 2. Champs aria-invalid
            document.querySelectorAll('[aria-invalid="true"]').forEach(function(el) {
                var key = getSimpleSelector(el);
                if (!interacted.has(key)) return;
                if (_lastFieldErrors[key]) return;
                _lastFieldErrors[key] = true;
                var rich = getRichSelectors(el);
                var errMsg = '';
                var errId = el.getAttribute('aria-errormessage') || el.getAttribute('aria-describedby');
                if (errId) {
                    var errEl = document.getElementById(errId);
                    if (errEl) errMsg = (errEl.textContent || '').trim().substring(0, 120);
                }
                sendEvent({
                    type: 'field_error',
                    timestamp: Date.now(),
                    selector: rich.selector || key,
                    selector_alternatives: rich.selector_alternatives,
                    element_name: rich.element_name,
                    error_type: 'aria_invalid',
                    validation_message: errMsg,
                    page_url: window.location.href
                });
            });
            // 3. Classes d'erreur CSS courantes
            document.querySelectorAll('.is-invalid, .error, .has-error, .field-error, .input-error').forEach(function(el) {
                if (el.tagName !== 'INPUT' && el.tagName !== 'SELECT' && el.tagName !== 'TEXTAREA') return;
                var key = getSimpleSelector(el);
                if (!interacted.has(key)) return;
                if (_lastFieldErrors[key]) return;
                _lastFieldErrors[key] = true;
                var rich = getRichSelectors(el);
                sendEvent({
                    type: 'field_error',
                    timestamp: Date.now(),
                    selector: rich.selector || key,
                    selector_alternatives: rich.selector_alternatives,
                    element_name: rich.element_name,
                    error_type: 'css_class',
                    page_url: window.location.href
                });
            });
        } catch(e) {
            console.log('[RECORDER] Erreur detectFieldErrors:', e.message);
        }
    }
    // Vérifier les erreurs après chaque clic (soumission formulaire)
    document.addEventListener('click', function() {
        setTimeout(detectFieldErrors, 1000);
        // Reset cache pour re-détecter sur prochain clic
        setTimeout(function() { _lastFieldErrors = {}; }, 3000);
    }, true);

    // ===== DETECTION ETATS DE CHARGEMENT / SPINNERS (#17) =====
    var _loadingActive = false;
    var _loadingStart = 0;
    var _LOADING_SELECTORS = '.loading, .spinner, .loader, .skeleton, [aria-busy="true"], .is-loading, .btn-loading, .processing, .please-wait';

    function detectLoadingState() {
        try {
            var loadingEls = document.querySelectorAll(_LOADING_SELECTORS);
            var visibleLoading = false;
            for (var i = 0; i < loadingEls.length; i++) {
                var el = loadingEls[i];
                if (el.offsetWidth > 0 && el.offsetHeight > 0) {
                    visibleLoading = true;
                    break;
                }
            }
            if (visibleLoading && !_loadingActive) {
                _loadingActive = true;
                _loadingStart = Date.now();
                sendEvent({
                    type: 'loading_state',
                    timestamp: _loadingStart,
                    state: 'start',
                    page_url: window.location.href
                });
            } else if (!visibleLoading && _loadingActive) {
                var duration = Date.now() - _loadingStart;
                _loadingActive = false;
                sendEvent({
                    type: 'loading_state',
                    timestamp: Date.now(),
                    state: 'end',
                    duration_ms: duration,
                    page_url: window.location.href
                });
            }
        } catch(e) {}
    }
    // Vérifier après chaque clic (transition de page/étape)
    document.addEventListener('click', function() {
        setTimeout(detectLoadingState, 300);
        setTimeout(detectLoadingState, 1000);
        setTimeout(detectLoadingState, 2500);
        setTimeout(detectLoadingState, 5000);
    }, true);

    // ===== SCAN INITIAL SHADOW DOM =====
    // Sprint 4 Phase 2.4: Traversée récursive + MutationObserver pour shadow roots dynamiques
    setTimeout(() => {
        scanForShadowDom();
        attachToShadowRoots(document);
        // Scan initial des formulaires
        scanFormFields();
        // Détection wizard initiale
        detectWizardStep();
        console.log('[RECORDER] Scan Shadow DOM + form_scan + wizard initial terminé');
    }, 500);

    // ===== Sprint 4 Phase 2.4: MutationObserver dédié aux Shadow Roots dynamiques =====
    try {
        const shadowRootObserver = new MutationObserver(function(mutations) {
            for (let i = 0; i < mutations.length; i++) {
                const mutation = mutations[i];
                for (let j = 0; j < mutation.addedNodes.length; j++) {
                    const node = mutation.addedNodes[j];
                    if (node.nodeType !== Node.ELEMENT_NODE) continue;
                    // Vérifier si le noeud ajouté a un shadow root
                    if (node.shadowRoot) {
                        const prefix = 'shadow-dyn-' + (node.id || node.tagName.toLowerCase());
                        injectIntoShadowRoot(node.shadowRoot, prefix);
                        attachToShadowRoots(node.shadowRoot);
                    }
                    // Vérifier les enfants du noeud ajouté (limité à 200 pour performance)
                    if (node.querySelectorAll) {
                        try {
                            const children = node.querySelectorAll('*');
                            const limit = Math.min(children.length, 200);
                            for (let k = 0; k < limit; k++) {
                                if (children[k].shadowRoot) {
                                    const childPrefix = 'shadow-dyn-child-' + (children[k].id || children[k].tagName.toLowerCase());
                                    injectIntoShadowRoot(children[k].shadowRoot, childPrefix);
                                    attachToShadowRoots(children[k].shadowRoot);
                                }
                            }
                        } catch(childErr) { /* silencieux */ }
                    }
                }
            }
        });

        if (document.body && document.body.nodeType === 1) {
            shadowRootObserver.observe(document.body, { childList: true, subtree: true });
            console.log('[RECORDER] MutationObserver Shadow DOM dédié activé');
        } else {
            document.addEventListener('DOMContentLoaded', function() {
                if (document.body) {
                    shadowRootObserver.observe(document.body, { childList: true, subtree: true });
                    console.log('[RECORDER] MutationObserver Shadow DOM dédié activé (après DOMContentLoaded)');
                }
            });
        }
    } catch(shadowObsErr) {
        console.log('[RECORDER] Erreur MutationObserver Shadow DOM:', shadowObsErr.message);
    }

    // ===== SCAN PÉRIODIQUE (backup, auto-cleanup #149) =====
    var _lastFlagLostLog = 0;
    var _shadowScanStableCount = 0;
    var _shadowScanInterval = setInterval(() => {
        // Revérifier que les listeners sont toujours actifs (throttle 30s)
        if (!window._recorderInstalled) {
            var _now = Date.now();
            if (_now - _lastFlagLostLog > 30000) {
                console.log('[RECORDER] Flag _recorderInstalled perdu!');
                _lastFlagLostLog = _now;
            }
        }
        // Scanner les nouveaux Shadow DOM
        scanForShadowDom();
        attachToShadowRoots(document);
        // Auto-stop après DOM stable (#149)
        if (document.readyState === 'complete') {
            _shadowScanStableCount++;
            if (_shadowScanStableCount > 12) {  // 60s de stabilité
                clearInterval(_shadowScanInterval);
                console.log('[RECORDER] Shadow DOM scan arrêté (DOM stable)');
            }
        } else {
            _shadowScanStableCount = 0;
        }
    }, 5000);
    
    // ===== FLUSH DEBOUNCE AVANT NAVIGATION (#31) =====
    // Si l'utilisateur navigue pendant le debounce 500ms de handleInput,
    // les derniers caractères seraient perdus. Ce listener force l'envoi.
    window.addEventListener('beforeunload', function() {
        try {
            document.querySelectorAll('input, textarea, [contenteditable]').forEach(function(el) {
                if (el._inputTimeout) {
                    clearTimeout(el._inputTimeout);
                    el._inputTimeout = null;
                    var isContentEditable = el.isContentEditable === true;
                    var val = isContentEditable ? (el.textContent || '') : (el.value || '');
                    if (val.length > 0) {
                        var rich = getRichSelectors(el);
                        sendEvent({
                            type: 'input',
                            timestamp: Date.now(),
                            selector: rich.selector || getSimpleSelector(el),
                            selector_alternatives: rich.selector_alternatives,
                            element_name: rich.element_name,
                            value_length: val.length,
                            value_entered: (el.getAttribute && el.getAttribute('type') === 'password') ? '***' : val,
                            page_url: window.location.href,
                            _flushed_on_unload: true
                        });
                    }
                }
            });
        } catch(e) {
            console.log('[RECORDER] Erreur flush beforeunload:', e.message);
        }
    });

    // ===== OVERLAY ASSISTED RECORDING (#15) =====
    // Panneau live montrant les champs détectés et le statut d'enregistrement
    // Afficher uniquement dans les frames qui contiennent des champs de formulaire visibles
    try {
        function _createOverlay() {
            if (document.getElementById('_recorder_overlay')) return;
            if (!document.body) return false;
            // Ne créer l'overlay que s'il y a des champs visibles à afficher
            var visibleFields = document.querySelectorAll('input:not([type="hidden"]), select, textarea');
            var hasVisibleFields = false;
            for (var i = 0; i < visibleFields.length; i++) {
                if (visibleFields[i].offsetWidth > 0 || visibleFields[i].offsetHeight > 0) {
                    hasVisibleFields = true;
                    break;
                }
            }
            if (!hasVisibleFields) return false;
            var overlay = document.createElement('div');
            overlay.id = '_recorder_overlay';
            overlay.style.cssText = 'position:fixed;top:10px;right:10px;width:280px;max-height:300px;overflow-y:auto;background:rgba(0,0,0,0.45);color:#fff;font:11px monospace;padding:8px;border-radius:6px;z-index:2147483647;pointer-events:none;text-shadow:0 0 3px #000,0 0 3px #000;backdrop-filter:blur(2px);';
            // Barre titre draggable (seul element cliquable)
            var header = document.createElement('div');
            header.id = '_rec_header';
            header.style.cssText = 'color:#fff;font-weight:bold;margin-bottom:4px;cursor:grab;user-select:none;pointer-events:auto;display:flex;justify-content:space-between;align-items:center;';
            // #97 — AI status indicator badge
            var aiStatus = window._recorderAIActive ? '\\u2728AI' : '';
            header.innerHTML = '<span style="color:#ff4444;text-shadow:0 0 4px #f00">\\u25CF REC</span>' + (aiStatus ? '<span style="color:#a78bfa;font-size:9px;margin-left:4px;">' + aiStatus + '</span>' : '') + '<span style="color:#ccc;font-size:9px;font-weight:normal;">drag</span>';
            overlay.appendChild(header);
            var statsDiv = document.createElement('div');
            statsDiv.id = '_rec_stats';
            overlay.appendChild(statsDiv);
            var fieldsDiv = document.createElement('div');
            fieldsDiv.id = '_rec_fields';
            fieldsDiv.style.cssText = 'margin-top:4px;font-size:10px;max-height:200px;overflow-y:auto;';
            overlay.appendChild(fieldsDiv);
            document.body.appendChild(overlay);
            // Drag & drop sur la barre titre
            var isDragging = false, dragOffsetX = 0, dragOffsetY = 0;
            header.addEventListener('mousedown', function(e) {
                isDragging = true;
                dragOffsetX = e.clientX - overlay.getBoundingClientRect().left;
                dragOffsetY = e.clientY - overlay.getBoundingClientRect().top;
                header.style.cursor = 'grabbing';
                e.preventDefault();
                e.stopPropagation();
            });
            document.addEventListener('mousemove', function(e) {
                if (!isDragging) return;
                overlay.style.left = (e.clientX - dragOffsetX) + 'px';
                overlay.style.top = (e.clientY - dragOffsetY) + 'px';
                overlay.style.right = 'auto';
                overlay.style.bottom = 'auto';
                e.preventDefault();
            });
            document.addEventListener('mouseup', function() {
                if (isDragging) {
                    isDragging = false;
                    header.style.cursor = 'grab';
                }
            });
            return true;
        }
        // Attendre que le DOM soit prêt puis retry (champs peuvent charger dynamiquement)
        function _tryCreateOverlay() {
            if (!_createOverlay()) {
                // Retry après 2s au cas où les champs chargent dynamiquement
                setTimeout(_createOverlay, 2000);
            }
        }
        if (document.readyState === 'loading') {
            document.addEventListener('DOMContentLoaded', _tryCreateOverlay);
        } else {
            _tryCreateOverlay();
        }

        setInterval(function() {
            try {
                var statsEl = document.getElementById('_rec_stats');
                var fieldsEl = document.getElementById('_rec_fields');
                if (!statsEl) return;
                var evts = window._recorderEvents || [];
                var clicks = 0, inputs = 0, navs = 0;
                for (var i = evts.length - 1; i >= Math.max(0, evts.length - 500); i--) {
                    var t = evts[i].type;
                    if (t === 'click') clicks++;
                    else if (t === 'input') inputs++;
                    else if (t === 'navigation') navs++;
                }
                statsEl.innerHTML = 'Events: ' + evts.length + ' | C:' + clicks + ' I:' + inputs + ' N:' + navs;
                // Afficher les derniers champs détectés
                var visibleInputs = document.querySelectorAll('input:not([type="hidden"]), select, textarea');
                var fieldHtml = '';
                var shown = 0;
                for (var j = 0; j < visibleInputs.length && shown < 12; j++) {
                    var el = visibleInputs[j];
                    if (el.offsetWidth === 0 && el.offsetHeight === 0) continue;
                    var nm = el.getAttribute('name') || el.id || el.tagName.toLowerCase();
                    var filled = el.value && el.value.length > 0;
                    // #96 — AI hint overlay: afficher le hint AI pour les champs ambigus
                    var aiHint = '';
                    if (window._recorderAIHints && window._recorderAIHints[nm]) {
                        aiHint = ' <span style="color:#a78bfa;font-size:9px;">[' + window._recorderAIHints[nm] + ']</span>';
                    }
                    fieldHtml += '<div style="color:' + (filled ? '#00ffcc' : '#ffcc00') + '">' + (filled ? '\\u2714' : '\\u25CB') + ' ' + nm.substring(0, 25) + aiHint + '</div>';
                    shown++;
                }
                if (fieldsEl) fieldsEl.innerHTML = fieldHtml;
                // #97 — Update AI status badge dynamically
                var headerEl = document.getElementById('_rec_header');
                if (headerEl) {
                    var aiActive = !!window._recorderAIActive;
                    var aiBadge = headerEl.querySelector('._ai_badge');
                    if (aiActive && !aiBadge) {
                        var badge = document.createElement('span');
                        badge.className = '_ai_badge';
                        badge.style.cssText = 'color:#a78bfa;font-size:9px;margin-left:4px;';
                        badge.textContent = '\\u2728AI';
                        headerEl.insertBefore(badge, headerEl.lastElementChild);
                    } else if (!aiActive && aiBadge) {
                        aiBadge.remove();
                    }
                }
            } catch(e) {}
        }, 2000);
    } catch(overlayErr) {
        console.log('[RECORDER] Overlay error:', overlayErr.message);
    }

    // ===== HEARTBEAT - Test que la communication fonctionne =====
    // Exposé sur window pour vérification côté Python (heartbeat-based health check)
    window._recorderHeartbeatCount = window._recorderHeartbeatCount || 0;
    setInterval(() => {
        window._recorderHeartbeatCount = (window._recorderHeartbeatCount || 0) + 1;
        console.log('[RECORDER] HEARTBEAT #' + window._recorderHeartbeatCount + ' - Script actif sur: ' + window.location.href.substring(0, 50));
    }, 10000); // Toutes les 10 secondes
    
    // Listeners de diagnostic supprimés (Sprint 1 Phase 2.1) - generaient du bruit console inutile

    // Envoyer un événement de confirmation d'installation avec infos de debug complètes
    const installEvent = {
        type: 'recorder_installed',
        timestamp: Date.now(),
        page_url: window.location.href,
        page_title: document.title,
        has_callback_expose: typeof window._recorderCallback === 'function',
        has_callback_cdp: typeof window._recorderBindingCDP === 'function',
        methods_available: [
            'M6-console.log',
            typeof window._recorderCallback === 'function' ? 'M7-expose_function' : null,
            typeof window._recorderBindingCDP === 'function' ? 'M2-CDP-Binding' : null
        ].filter(Boolean),
        viewport: {width: window.innerWidth, height: window.innerHeight},
        user_agent: navigator.userAgent.substring(0, 100)
    };
    sendEvent(installEvent);
    
    console.log('[RECORDER] ====== INSTALLATION COMPLÈTE ======');
    console.log('[RECORDER] Page:', window.location.href);
    console.log('[RECORDER] Méthodes:', installEvent.methods_available.join(', '));
    console.log('[RECORDER] expose_function:', typeof window._recorderCallback);
    console.log('[RECORDER] CDP binding:', typeof window._recorderBindingCDP);
    
    } catch(globalError) {
        console.log('[RECORDER] ERREUR GLOBALE:', globalError.message);
        console.log('[RECORDER] Stack:', globalError.stack ? globalError.stack.substring(0, 200) : 'N/A');
    }
}
"""

CLICK_LISTENER_INIT_SCRIPT = "(" + CLICK_LISTENER_SCRIPT.strip() + ")()"

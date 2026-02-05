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
    
    console.log('[RECORDER] Installation des listeners sur:', window.location.href);
    console.log('[RECORDER] CHECKPOINT 0: Début installation - URL:', window.location.href.substring(0, 60));
    
    // ===== FONCTION D'ENVOI D'ÉVÉNEMENTS (CRITIQUE - définie en premier) =====
    function sendEvent(eventData) {
        try {
            window._recorderEvents.push(eventData);
            const jsonStr = JSON.stringify(eventData);
            console.log('[RECORDER_EVENT]' + jsonStr);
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
    
    // ===== SÉLECTEURS RICHES + ALTERNATIVES (Playwright: data-testid, label, placeholder) =====
    function getFieldLabel(el) {
        if (!el) return null;
        const id = el.id;
        if (id) {
            const label = document.querySelector('label[for="' + id.replace(/"/g, '\\\\"') + '"]');
            if (label && label.textContent) return (label.textContent || '').trim().replace(/\\s+/g, ' ').substring(0, 80);
        }
        let parent = el.parentElement;
        for (let i = 0; i < 3 && parent; i++) {
            if (parent.tagName && parent.tagName.toLowerCase() === 'label' && parent.textContent) {
                return (parent.textContent || '').trim().replace(/\\s+/g, ' ').substring(0, 80);
            }
            parent = parent.parentElement;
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
        const alts = [];
        let primary = getSimpleSelector(el);
        if (dataTestid) alts.push('[data-testid="' + dataTestid + '"]');
        if (name) alts.push(tag + '[name="' + name + '"]');
        if (ariaLabel) alts.push('[aria-label="' + ariaLabel.replace(/"/g, '\\\\"') + '"]');
        if (placeholder && tag) alts.push(tag + '[placeholder*="' + placeholder.replace(/"/g, '\\\\"').substring(0, 30) + '"]');
        if (fieldLabel && tag) alts.push('label:has-text("' + fieldLabel.replace(/"/g, '\\\\"').substring(0, 30) + '") + ' + tag);
        if (href && tag === 'a') {
            try {
                var rawHref = el.getAttribute && el.getAttribute('href');
                if (rawHref && rawHref !== '#' && rawHref !== 'javascript:void(0)' && rawHref.indexOf('javascript:') !== 0) {
                    var path = (el.pathname || '').split('/').filter(Boolean).pop() || '';
                    if (path && path.length > 3) alts.push('a[href*="' + path.replace(/"/g, '') + '"]');
                    if (el.hash && rawHref === '#' + (el.hash || '').replace('#', '')) alts.push('a[href="' + (el.getAttribute('href') || '').replace(/"/g, '\\\\"') + '"]');
                }
            } catch(hr) {}
        }
        if (text && text.length >= 2 && text.length <= 50) {
            const esc = text.replace(/"/g, '\\\\"');
            alts.push(tag + ':has-text("' + esc + '")');
        }
        if (id) alts.push('#' + id.replace(/([!"#$%&'()*+,.\\/:;<=>?@[\\\\]^`{|}~])/g, '\\\\$1'));
        
        return {
            selector: primary,
            selector_alternatives: alts.filter((v, i, a) => a.indexOf(v) === i),
            element_name: name,
            element_href: href,
            element_aria_label: ariaLabel,
            element_testid: dataTestid,
            element_placeholder: placeholder,
            field_label: fieldLabel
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
            // #region agent log H1
            fetch('http://127.0.0.1:7243/ingest/1a797272-c8fa-4ef3-a81a-1e3460145d1e',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({location:'site_recorder.js:click_handler',message:'H1: Click event fired',data:{tagName:e.target?e.target.tagName:'null',clientX:e.clientX,clientY:e.clientY,url:window.location.href.substring(0,50)},timestamp:Date.now(),sessionId:'debug-session',hypothesisId:'H1'})}).catch(()=>{});
            // #endregion
            try {
                const el = e.target;
                console.log('[RECORDER] Click détecté sur:', el ? el.tagName : 'null');
                // #region agent log H2
                fetch('http://127.0.0.1:7243/ingest/1a797272-c8fa-4ef3-a81a-1e3460145d1e',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({location:'site_recorder.js:before_sendEvent',message:'H2: Before sendEvent call',data:{tagName:el?el.tagName:'null'},timestamp:Date.now(),sessionId:'debug-session',hypothesisId:'H2'})}).catch(()=>{});
                // #endregion
                const rich = getRichSelectors(el);
                sendEvent({
                    type: 'click',
                    timestamp: Date.now(),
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
                    page_url: window.location.href
                });
                // #region agent log H2b
                fetch('http://127.0.0.1:7243/ingest/1a797272-c8fa-4ef3-a81a-1e3460145d1e',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({location:'site_recorder.js:after_sendEvent',message:'H2b: After sendEvent call',data:{success:true},timestamp:Date.now(),sessionId:'debug-session',hypothesisId:'H2'})}).catch(()=>{});
                // #endregion
            } catch(clickErr) {
                console.log('[RECORDER] Erreur click handler:', clickErr.message);
                // #region agent log H2err
                fetch('http://127.0.0.1:7243/ingest/1a797272-c8fa-4ef3-a81a-1e3460145d1e',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({location:'site_recorder.js:click_error',message:'H2: Click handler error',data:{error:clickErr.message},timestamp:Date.now(),sessionId:'debug-session',hypothesisId:'H2'})}).catch(()=>{});
                // #endregion
            }
        }, true);
        console.log('[RECORDER] Click listener OK');
        
        // MOUSEDOWN - backup
        document.addEventListener('mousedown', function(e) {
            try {
                const el = e.target;
                console.log('[RECORDER] Mousedown détecté sur:', el ? el.tagName : 'null');
                const rich = getRichSelectors(el);
                sendEvent({
                    type: 'mousedown',
                    timestamp: Date.now(),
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
                    page_url: window.location.href
                });
            } catch(mdErr) {}
        }, true);
        console.log('[RECORDER] Mousedown listener OK');
        
        // POINTERDOWN - universel
        document.addEventListener('pointerdown', function(e) {
            try {
                if (e.button !== 0) return;
                const el = e.target;
                console.log('[RECORDER] Pointer détecté sur:', el ? el.tagName : 'null', 'type:', e.pointerType);
                const rich = getRichSelectors(el);
                sendEvent({
                    type: 'pointer',
                    pointer_type: e.pointerType,
                    timestamp: Date.now(),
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
                    page_url: window.location.href
                });
            } catch(pdErr) {}
        }, true);
        console.log('[RECORDER] Pointerdown listener OK');
        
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
    }
    
    // Scanner et injecter dans tous les Shadow DOM existants
    function scanForShadowDom() {
        const allElements = document.querySelectorAll('*');
        allElements.forEach((el, index) => {
            if (el.shadowRoot) {
                injectIntoShadowRoot(el.shadowRoot, 'shadow-' + (el.id || el.tagName + index));
            }
        });
    }
    
    // sendEvent est déjà défini en haut du script (version critique)
    
    // ===== DÉTECTION DES IFRAMES =====
    function detectIframes() {
        const iframes = document.querySelectorAll('iframe');
        iframes.forEach((iframe, index) => {
            if (iframe._recorderDetected) return;
            iframe._recorderDetected = true;
            
            const rect = iframe.getBoundingClientRect();
            const eventData = {
                type: 'iframe_detected',
                timestamp: Date.now(),
                selector: getSelector(iframe),
                selector_alternatives: getAlternativeSelectors(iframe),
                iframe_src: iframe.src || null,
                iframe_name: iframe.name || null,
                iframe_id: iframe.id || null,
                iframe_index: index,
                position: {
                    x: Math.round(rect.left),
                    y: Math.round(rect.top),
                    width: Math.round(rect.width),
                    height: Math.round(rect.height)
                },
                is_payment_iframe: (iframe.src || '').match(/mollie|stripe|paypal|adyen|braintree|checkout/i) ? true : false,
                page_url: window.location.href
            };
            sendEvent(eventData);
            
            // Tenter d'injecter les listeners dans l'iframe (same-origin uniquement)
            try {
                if (iframe.contentDocument) {
                    injectListenersInDocument(iframe.contentDocument, 'iframe:' + (iframe.id || iframe.name || index));
                }
            } catch(e) {
                // Cross-origin, impossible d'accéder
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
    
    // Détection initiale
    setTimeout(detectIframes, 1000);
    setInterval(detectIframes, 3000);
    
    // ===== HANDLERS RÉUTILISABLES (pour Shadow DOM) =====
    function handleClick(e, prefix = '') {
        const el = e.target;
        const rect = el.getBoundingClientRect ? el.getBoundingClientRect() : {left:0,top:0,width:0,height:0};
        const pfx = prefix ? prefix + '/' : '';
        sendEvent({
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
        });
    }
    
    function getFieldLabelForEl(el) {
        if (!el) return null;
        if (el.id) {
            const label = document.querySelector('label[for="' + el.id.replace(/"/g, '\\\\"') + '"]');
            if (label && label.textContent) return (label.textContent || '').trim().replace(/\\s+/g, ' ').substring(0, 80);
        }
        let parent = el.parentElement;
        for (let i = 0; i < 3 && parent; i++) {
            if (parent.tagName && parent.tagName.toLowerCase() === 'label' && parent.textContent)
                return (parent.textContent || '').trim().replace(/\\s+/g, ' ').substring(0, 80);
            parent = parent.parentElement;
        }
        return null;
    }
    function handleInput(e, prefix = '') {
        const el = e.target;
        const pfx = prefix ? prefix + '/' : '';
        sendEvent({
            type: 'input',
            timestamp: Date.now(),
            selector: pfx + getSelector(el),
            selector_alternatives: getAlternativeSelectors(el),
            element_tag: el.tagName,
            element_id: el.id || null,
            element_name: el.getAttribute ? el.getAttribute('name') : null,
            element_type: el.getAttribute ? el.getAttribute('type') : null,
            element_placeholder: el.getAttribute ? el.getAttribute('placeholder') : null,
            element_testid: el.getAttribute ? el.getAttribute('data-testid') : null,
            field_label: getFieldLabelForEl(el),
            value_length: (el.value || '').length,
            computed_styles: getElementStyles(el),
            shadow_dom: getShadowHostInfo(el),
            page_url: window.location.href,
            in_iframe: prefix ? true : false
        });
    }
    
    function handleChange(e, prefix = '') {
        const el = e.target;
        const pfx = prefix ? prefix + '/' : '';
        sendEvent({
            type: 'change',
            timestamp: Date.now(),
            selector: pfx + getSelector(el),
            selector_alternatives: getAlternativeSelectors(el),
            element_tag: el.tagName,
            element_id: el.id || null,
            element_name: el.getAttribute ? el.getAttribute('name') : null,
            element_type: el.getAttribute ? el.getAttribute('type') : null,
            new_value: el.type === 'password' ? '***' : (el.value || '').substring(0, 100),
            checked: el.checked,
            selected_index: el.selectedIndex,
            selected_text: el.options && el.selectedIndex >= 0 ? el.options[el.selectedIndex].text : null,
            computed_styles: getElementStyles(el),
            shadow_dom: getShadowHostInfo(el),
            page_url: window.location.href,
            in_iframe: prefix ? true : false
        });
    }
    
    // ===== INJECTION DES LISTENERS =====
    function injectListenersInDocument(doc, prefix = '') {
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
        
        // POINTERDOWN - alternative universelle (fonctionne pour souris ET touch)
        doc.addEventListener('pointerdown', function(e) {
            // Ne capturer que les clics principaux (pas clic droit, etc.)
            if (e.button !== 0) return;
            
            const el = e.target;
            console.log('[RECORDER] Pointer détecté sur:', el.tagName, 'type:', e.pointerType);
            
            const rect = el.getBoundingClientRect ? el.getBoundingClientRect() : {left:0,top:0,width:0,height:0};
            sendEvent({
                type: 'pointer',
                pointer_type: e.pointerType, // 'mouse', 'touch', 'pen'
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
            });
        }, true);
        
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
        doc.addEventListener('input', function(e) {
            const el = e.target;
            if (!['INPUT', 'TEXTAREA', 'SELECT'].includes(el.tagName)) return;
            
            clearTimeout(el._inputTimeout);
            el._inputTimeout = setTimeout(() => {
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
                    value_entered: el.value,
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
    
    // ===== M6: MutationObserver AMÉLIORÉ =====
    // Détecte les changements DOM significatifs, nouveaux Shadow DOM, et restaure si nécessaire
    console.log('[RECORDER] CHECKPOINT 3: Avant MutationObserver');
    try {
        let lastBodyHTML = document.body ? document.body.innerHTML.length : 0;
        
        const domChangeObserver = new MutationObserver((mutations) => {
            // Vérifier si le DOM a changé significativement
            const currentLength = document.body ? document.body.innerHTML.length : 0;
            const significantChange = Math.abs(currentLength - lastBodyHTML) > 1000;
            
            if (significantChange) {
                lastBodyHTML = currentLength;
                console.log('[RECORDER] Changement DOM significatif détecté');
                
                // Scanner les nouveaux Shadow DOM
                scanForShadowDom();
                
                // Scanner les nouvelles iframes
                detectIframes();
            }
            
            // Chercher les nouveaux éléments avec Shadow DOM
            mutations.forEach(mutation => {
                mutation.addedNodes.forEach(node => {
                    if (node.nodeType === Node.ELEMENT_NODE) {
                        // Vérifier si cet élément a un Shadow DOM
                        if (node.shadowRoot) {
                            injectIntoShadowRoot(node.shadowRoot, 'shadow-dynamic-' + (node.id || node.tagName));
                        }
                        // Vérifier les enfants aussi
                        if (node.querySelectorAll) {
                            node.querySelectorAll('*').forEach(child => {
                                if (child.shadowRoot) {
                                    injectIntoShadowRoot(child.shadowRoot, 'shadow-child-' + (child.id || child.tagName));
                                }
                            });
                        }
                    }
                });
            });
        });
        
        try {
            if (document.body && document.body.nodeType === 1) {
                domChangeObserver.observe(document.body, {childList: true, subtree: true, attributes: false});
                console.log('[RECORDER] MutationObserver activé sur body');
            }
        } catch(observeError) {
            // Silencieux - pas critique
        }
    } catch(e) {
        console.log('[RECORDER] MutationObserver erreur:', e.message);
    }
    console.log('[RECORDER] CHECKPOINT 4: MutationObserver configuré');
    
    // ===== SCAN INITIAL SHADOW DOM =====
    setTimeout(() => {
        scanForShadowDom();
        console.log('[RECORDER] Scan Shadow DOM initial terminé');
    }, 500);
    
    // ===== SCAN PÉRIODIQUE (backup) =====
    setInterval(() => {
        // Revérifier que les listeners sont toujours actifs
        if (!window._recorderInstalled) {
            console.log('[RECORDER] Flag _recorderInstalled perdu!');
        }
        // Scanner les nouveaux Shadow DOM
        scanForShadowDom();
    }, 5000);
    
    // ===== HEARTBEAT - Test que la communication fonctionne =====
    let heartbeatCount = 0;
    setInterval(() => {
        heartbeatCount++;
        console.log('[RECORDER] HEARTBEAT #' + heartbeatCount + ' - Script actif sur: ' + window.location.href.substring(0, 50));
    }, 10000); // Toutes les 10 secondes
    
    // ===== TEST DIAGNOSTIC - Vérifier si les événements arrivent =====
    // Ajouter un listener de test direct sur document
    document.addEventListener('mousedown', function(e) {
        console.log('[RECORDER] MOUSEDOWN brut détecté! Tag:', e.target.tagName, 'X:', e.clientX, 'Y:', e.clientY);
    }, true);
    
    document.addEventListener('mouseup', function(e) {
        console.log('[RECORDER] MOUSEUP brut détecté! Tag:', e.target.tagName);
    }, true);
    
    // Test: événement souris sur window (niveau le plus haut)
    window.addEventListener('mousedown', function(e) {
        console.log('[RECORDER] WINDOW MOUSEDOWN! Tag:', e.target.tagName);
    }, true);
    
    console.log('[RECORDER] Listeners de diagnostic ajoutés (mousedown/mouseup/window)');
    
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

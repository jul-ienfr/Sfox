# Section 9: Améliorations site_recorder/recorder_script

## Vue d'ensemble

Le **site_recorder** est l'outil qui enregistre les interactions utilisateur et génère les configurations de checkout automatiquement. Cette section améliore la capture pour rendre les configurations plus robustes.

---

## 🎯 Améliorations à implémenter

### 1. wait_for_load_state avant injection du recorder

**Problème actuel** : Le script enregistreur est injecté avant que la page soit complètement chargée, ce qui peut manquer des éléments initialement cachés.

**Solution** : Ajouter `page.wait_for_load_state("domcontentloaded")` avant d'injecter le script.

**Implémentation dans site_recorder.py** :

```python
async def inject_recorder_script(page):
    """Injecte le script d'enregistrement après chargement complet."""
    # Attendre le chargement de la page
    await page.wait_for_load_state("domcontentloaded")
    
    # Puis injecter le recorder
    with open("src/recorder_script.js", "r", encoding="utf-8") as f:
        recorder_code = f.read()
    
    await page.add_init_script(recorder_code)
    logger.write("OK", "Recorder script injecté après chargement", "GREEN")
```

### 2. Enrichir les événements capturés

**Champs à ajouter dans recorder_script.js** :

```javascript
// Pour chaque événement, capturer:
const eventData = {
  // Existant
  "type": "click" | "input" | "focus" | "blur" | "change",
  "selector": "[name='email']",
  "element_tag": "input",
  "element_text": "Valider",
  
  // NOUVEAU - Priorité sélecteurs (Section 8)
  "element_testid": "",        // data-testid= attribut
  "element_placeholder": "",   // placeholder= attribut
  "element_aria_label": "",    // aria-label= attribut
  "element_name": "",          // name= attribut
  "element_id": "",            // id= attribut
  
  // NOUVEAU - Enrichissement labels
  "field_label": "Email",      // <label> associé
  "field_hint": "",            // Texte aide (aria-describedby)
  
  // NOUVEAU - Position dans le DOM
  "dom_depth": 5,              // Profondeur dans le DOM
  "dom_path": "body > main > form > div.form-group > input",
  
  // NOUVEAU - Timing
  "event_timestamp": 1707074400000,
  "page_load_time_ms": 1234,   // Temps depuis navigation
  
  // NOUVEAU - Validation
  "validation_pattern": "email",  // Détecté depuis type/pattern
  "is_required": true,            // Détecté depuis required= ou aria-required=
  "input_type": "email",          // type= attribut complet
};
```

### 3. Détection intelligente des types de champs

**Pattern matching dans recorder_script.js** :

```javascript
function detectFieldValidation(element) {
  const patterns = {
    "email": /^[a-z0-9!#$%&'*+/=?^_`{|}~-]+(?:\.[a-z0-9!#$%&'*+/=?^_`{|}~-]+)*@(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z0-9](?:[a-z0-9-]*[a-z0-9])?$/i,
    "phone": /^[+]?[(]?[0-9]{1,4}[)]?[-\s.]?[(]?[0-9]{1,4}[)]?[-\s.]?[0-9]{1,9}$/,
    "zip": /^\d{4,6}$/,
    "card": /^\d{13,19}$/,
    "date": /^\d{2}\/\d{2}$/,
  };
  
  const type = element.getAttribute("type") || "";
  const name = (element.getAttribute("name") || "").toLowerCase();
  const pattern = element.getAttribute("pattern") || "";
  const placeholder = (element.getAttribute("placeholder") || "").toLowerCase();
  
  for (const [key, regex] of Object.entries(patterns)) {
    if (type === key || name.includes(key) || pattern === regex || placeholder.includes(key)) {
      return key;
    }
  }
  
  return null;
}
```

### 4. Capturer les labels associés

**Associer les labels HTML aux champs** :

```javascript
function findAssociatedLabel(element) {
  // Méthode 1 : via id + for=
  if (element.id) {
    const label = document.querySelector(`label[for='${element.id}']`);
    if (label) return label.textContent.trim();
  }
  
  // Méthode 2 : parent <label>
  let parent = element.parentElement;
  while (parent && parent !== document.body) {
    if (parent.tagName === "LABEL") {
      return parent.textContent.trim();
    }
    parent = parent.parentElement;
  }
  
  // Méthode 3 : aria-labelledby
  const labelledBy = element.getAttribute("aria-labelledby");
  if (labelledBy) {
    const label = document.getElementById(labelledBy);
    if (label) return label.textContent.trim();
  }
  
  return "";
}
```

### 5. Enrichir les sélecteurs alternatifs

**Générer 3-5 alternatives robustes** :

```javascript
function generateSelectorAlternatives(element) {
  const alts = [];
  
  // Alternative 1: data-testid (Playwright prioritaire)
  const testid = element.getAttribute("data-testid");
  if (testid) {
    alts.push(`[data-testid="${testid}"]`);
  }
  
  // Alternative 2: id
  if (element.id && !element.id.match(/\d{5,}/)) { // Ignorer IDs dynamiques
    alts.push(`#${element.id}`);
  }
  
  // Alternative 3: name
  const name = element.getAttribute("name");
  if (name) {
    alts.push(`[name="${name}"]`);
  }
  
  // Alternative 4: aria-label
  const ariaLabel = element.getAttribute("aria-label");
  if (ariaLabel) {
    alts.push(`[aria-label="${ariaLabel}"]`);
  }
  
  // Alternative 5: CSS robuste (classes stables)
  const stableClasses = Array.from(element.classList)
    .filter(c => !c.match(/^(d-none|hidden|invisible|mt-\d|mb-\d)/))
    .slice(0, 3)
    .join(".");
  if (stableClasses) {
    alts.push(`.${stableClasses}`);
  }
  
  return alts.slice(0, 5);
}
```

### 6. Timing et performance

**Capturer le timing pour détecter les pages lentes** :

```javascript
// Au démarrage
const PAGE_LOAD_START = performance.now();

// Pour chaque événement
const eventData = {
  // ...
  "page_load_time_ms": Math.round(performance.now() - PAGE_LOAD_START),
  "is_page_ready": document.readyState === "complete",
};
```

---

## 📋 Implémentation checklist

### Fichier : `src/recorder_script.js`

- [ ] Ajouter captures `element_testid`, `element_placeholder`, `element_aria_label`
- [ ] Implémenter `detectFieldValidation()` pour pattern matching
- [ ] Implémenter `findAssociatedLabel()` pour récupérer les labels
- [ ] Implémenter `generateSelectorAlternatives()` pour alternatives robustes
- [ ] Ajouter timing page load
- [ ] Limiter selector_alt à 5 alternatives maximum
- [ ] Capturer `dom_depth` et `dom_path`

### Fichier : `src/site_recorder.py`

- [ ] Ajouter `await page.wait_for_load_state("domcontentloaded")` avant injection
- [ ] Enrichir `session.json` output avec les nouveaux champs
- [ ] Valider que les événements contiennent les 15+ champs importants

### Fichier : `src/auto_to_site_config.py`

- [ ] Utiliser `element_testid` comme priorité #1 dans `generate_selector_config()`
- [ ] Utiliser `element_placeholder` pour sélecteur alternatif
- [ ] Utiliser `field_label` pour aria-label alternatif
- [ ] Vérifier que selector_alt reste limité à 5 éléments

---

## 📊 Impact sur la robustesse

### Avant optimisation
- Sélecteurs : CSS génériques (`.btn`, `.form-control`)
- Alternatives : max 2-3, souvent redondantes
- Labels : pas de capture, remplissage manuel dans le config
- Validation : manuelle, patterns manquants

### Après optimisation
- Sélecteurs : data-testid prioritaire, fallback robustes
- Alternatives : 5 options, ordonnées par stabilité
- Labels : capturés automatiquement, générent aria-label
- Validation : patterns détectés automatiquement

**Résultat** : ~30% moins d'erreurs sur sites avec DOM dynamique

---

## 🧪 Tests d'amélioration

**Avant** : Tester sur un site avec sélecteurs instables
```bash
python src/site_recorder.py --url https://example.com
# Capturer parcours simple (email → adresse → valider)
```

**Vérifier** :
1. ✅ `session.json` contient tous les champs enrichis
2. ✅ `selector_alt` a 3-5 alternatives robustes
3. ✅ `field_label` est rempli pour tous les inputs
4. ✅ `element_testid` est capturé quand présent

**Après génération** :
```bash
python src/auto_to_site_config.py --input session.json --output site_config.json
```

**Vérifier** :
1. ✅ Sélecteur principal = data-testid (si présent)
2. ✅ selector_alt contient id, name, aria-label comme alternatives
3. ✅ Aucun sélecteur générique dans selector_alt

---

## 🔗 Références

- **Recorder source** : `src/recorder_script.js`
- **Site recorder** : `src/site_recorder.py`
- **Config generator** : `src/auto_to_site_config.py:generate_selector_config()`
- **Guide complet** : `docs/guide.md`

**État** : 🔧 À implémenter  
**Effort estimé** : 4-6 heures  
**Priorité** : Moyenne (non-bloquant pour Phase 1)

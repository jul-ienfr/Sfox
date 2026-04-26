# Architecture Add-ons - API Hooks Complete (Section 123)

## Vue d'ensemble

Le système d'add-ons de **Camoufox Optimizer** utilise une architecture à **hooks** permettant d'étendre les fonctionnalités sans modifier le core.

---

## 📁 Structure des add-ons

```
addons/
├── addons.json                    # Configuration globale des add-ons
├── common/                        # 🆕 Utilitaires partagés
│   ├── __init__.py               # get_addon_paths, load_config, setup_logger, etc.
│   └── flask_utils.py            # Intégration Flask optionnelle
├── addon-arbitrage/               # Exemple: monitoring arbitrage
│   ├── __init__.py               # Point d'entrée
│   ├── manifest.json             # Métadonnées et hooks
│   └── README.md                 # Documentation
└── addon-sniper/                 # Exemple: sniper mode
    ├── __init__.py
    ├── manifest.json
    └── README.md
```

---

## 🛠️ Utilitaires communs (`addons/common/`)

Tous les add-ons **DOIVENT** utiliser les utilitaires communs pour éviter la duplication de code.

### Imports de base

```python
from addons.common import (
    get_addon_paths,      # Chemins standardisés (addon_dir, base_dir, data_dir)
    load_config,          # Charger une configuration JSON
    save_config,          # Sauvegarder une configuration JSON
    load_json_file,       # Charger un fichier JSON quelconque
    save_json_file,       # Sauvegarder un fichier JSON quelconque
    setup_logger,         # Créer un logger configuré
    BaseAddon,            # Classe de base pour les add-ons
    ConfigManager,        # Gestionnaire de configuration avec cache
)
```

### Fonctions principales

#### `get_addon_paths(addon_file)` → Dict[str, Path]

Retourne un dictionnaire avec les chemins standardisés :

```python
_paths = get_addon_paths(__file__)
_ADDON_DIR = _paths["addon_dir"]   # Dossier de l'add-on
_BASE_DIR = _paths["base_dir"]     # Racine du projet
_DATA_DIR = _paths["data_dir"]     # Dossier data/
```

#### `load_config(path, default=None, logger=None)` → Dict

Charge une configuration JSON avec fallback :

```python
config = load_config(_CONFIG_PATH, default={"enabled": True})
```

#### `save_config(path, config, logger=None)` → bool

Sauvegarde une configuration JSON :

```python
save_config(_CONFIG_PATH, updated_config, logger=_logger)
```

#### `setup_logger(name, level=INFO)` → Logger

Crée un logger configuré avec format standardisé :

```python
_logger = setup_logger("addon-example")
_logger.info("Message de log")
```

### Intégration Flask (`addons/common/flask_utils.py`)

Pour les add-ons avec API REST :

```python
from addons.common.flask_utils import (
    HAS_FLASK,           # True si Flask est installé
    Blueprint,           # Flask Blueprint (ou None)
    request, jsonify,    # Fonctions Flask (ou None)
    json_response,       # Réponse JSON standardisée
    success_response,    # Réponse succès
    error_response,      # Réponse erreur
    require_flask,       # Décorateur pour fonctions nécessitant Flask
)

# Utilisation
if HAS_FLASK:
    bp = Blueprint("addon_example", __name__, url_prefix="/api/example")
    
    @bp.route("/status")
    def get_status():
        return success_response({"status": "ok"})
```

---

## 🎯 Hooks disponibles

### Hooks de lifecycle checkout

| Hook | Moment d'exécution | Paramètres | Valeur de retour |
|------|-------------------|-----------|------------------|
| `on_before_run` | Avant le démarrage du checkout | `(page, config, profile, logger)` | `None` ou `str` (message d'erreur pour bloquer) |
| `on_after_run` | Après le checkout (succès ou échec) | `(page, config, profile, logger, success: bool)` | `None` |
| `on_before_phase` | Avant chaque phase | `(page, phase_name, config, logger)` | `None` ou `str` (skip phase) |
| `on_after_phase` | Après chaque phase | `(page, phase_name, config, logger, success: bool)` | `None` |
| `on_step_failure` | Quand une étape échoue | `(page, step_name, phase, step_data, config, merged_config, logger)` | `"retry"`, `"skip"`, `"stop"`, ou `None` |

### Hooks d'interaction

| Hook | Moment d'exécution | Paramètres | Valeur de retour |
|------|-------------------|-----------|------------------|
| `on_field_filled` | Après remplissage d'un champ | `(page, field_name, value, config, logger)` | `None` |
| `on_button_clicked` | Après clic sur un bouton | `(page, button_name, config, logger)` | `None` |
| `on_error_detected` | Quand une erreur est détectée | `(page, error_type, error_message, config, logger)` | `None` ou `str` (action: "retry", "stop") |

### Hooks de données

| Hook | Moment d'exécution | Paramètres | Valeur de retour |
|------|-------------------|-----------|------------------|
| `on_screenshot_taken` | Après capture d'écran | `(screenshot_path, phase_name, config, logger)` | `None` |
| `on_config_generated` | Après génération de site_config.json | `(config: Dict, source_data: Dict)` | `Dict` (config modifié) |
| `on_profile_loaded` | Après chargement d'un profil | `(profile: Dict)` | `Dict` (profile modifié) |

---

## 📝 Format manifest.json

```json
{
  "name": "addon-example",
  "version": "1.0.0",
  "description": "Description de l'add-on",
  "author": "Votre nom",
  "enabled": true,
  "hooks": {
    "on_before_run": "hooks.on_before_run",
    "on_after_run": "hooks.on_after_run",
    "on_step_failure": "hooks.on_step_failure"
  },
  "dependencies": {
    "python_modules": ["requests", "discord-webhook"],
    "addons": ["addon-i18n"]
  },
  "config_file": "addon_example_config.json",
  "priority": 10
}
```

**Champs** :
- `name` : Identifiant unique de l'add-on
- `version` : Version sémantique (major.minor.patch)
- `description` : Description courte
- `author` : Auteur de l'add-on
- `enabled` : `true` pour activer l'add-on
- `hooks` : Mapping `hook_name` → `module.function`
- `dependencies.python_modules` : Modules Python requis (installés automatiquement)
- `dependencies.addons` : Add-ons requis (chargés avant)
- `config_file` : Fichier de configuration dans `data/`
- `priority` : Ordre d'exécution (0-100, défaut: 50, plus bas = priorité haute)

---

## 🔧 Implémentation d'un add-on

### Structure __init__.py (avec utilitaires communs)

```python
"""
Add-on Example - Description courte
"""
from typing import Dict, Any, Optional

# Utilisation des utilitaires communs (RECOMMANDÉ)
from addons.common import get_addon_paths, load_config, save_config, setup_logger

# Chemins standardisés
_paths = get_addon_paths(__file__)
_ADDON_DIR = _paths["addon_dir"]
_BASE_DIR = _paths["base_dir"]
_DATA_DIR = _paths["data_dir"]

# Logger configuré
_logger = setup_logger("addon-example")

# Chemin de configuration
_CONFIG_PATH = _DATA_DIR / "addon_example_config.json"

# Chargement automatique de la configuration
config = load_config(_CONFIG_PATH, default={"enabled": True})

# ========== Hooks ==========

def on_before_run(page, config: Dict, profile: Dict, logger) -> Optional[str]:
    """
    Hook exécuté avant le démarrage du checkout.
    
    Args:
        page: Instance Playwright Page
        config: Configuration du site (site_config.json)
        profile: Données du profil (identity, payment, fingerprint)
        logger: Logger pour afficher des messages
    
    Returns:
        None pour continuer, ou str (message d'erreur) pour bloquer le checkout
    """
    logger.write("INFO", "[addon-example] Hook on_before_run", "CYAN")
    
    # Exemple : vérifier une condition
    if not profile.get("identity", {}).get("email"):
        return "Email manquant dans le profil"
    
    return None


def on_after_run(page, config: Dict, profile: Dict, logger, success: bool) -> None:
    """
    Hook exécuté après le checkout (succès ou échec).
    
    Args:
        success: True si le checkout a réussi, False sinon
    """
    status = "SUCCESS" if success else "FAILED"
    logger.write("INFO", f"[addon-example] Checkout {status}", "GREEN" if success else "RED")
    
    # Exemple : envoyer une notification
    if config.get("notifications", {}).get("enabled"):
        send_notification(f"Checkout {status}", profile, config)


def on_step_failure(page, step_name: str, phase: str, step_data: Dict, 
                     config: Dict, merged_config: Dict, logger) -> Optional[str]:
    """
    Hook exécuté quand une étape échoue.
    
    Returns:
        "retry" : réessayer l'étape
        "skip"  : passer l'étape
        "stop"  : arrêter le checkout
        None    : comportement par défaut
    """
    logger.write("WARN", f"[addon-example] Étape {step_name} échouée", "YELLOW")
    
    # Exemple : retry automatique pour certains champs
    retry_fields = config.get("auto_retry_fields", ["email", "phone"])
    if step_name in retry_fields:
        logger.write("INFO", f"[addon-example] Retry auto pour {step_name}", "CYAN")
        return "retry"
    
    return None


def on_field_filled(page, field_name: str, value: Any, config: Dict, logger) -> None:
    """Hook exécuté après remplissage d'un champ."""
    logger.write("DEBUG", f"[addon-example] Champ {field_name} rempli: {value}", "CYAN")


def on_screenshot_taken(screenshot_path: Path, phase_name: str, config: Dict, logger) -> None:
    """Hook exécuté après capture d'écran."""
    logger.write("INFO", f"[addon-example] Screenshot: {screenshot_path.name}", "CYAN")


# ========== Fonctions utilitaires ==========

def send_notification(message: str, profile: Dict, config: Dict) -> None:
    """Envoie une notification (Discord, Telegram, etc.)"""
    # Implémentation de la notification
    pass
```

### Fichier de configuration (data/addon_example_config.json)

```json
{
  "enabled": true,
  "notifications": {
    "enabled": true,
    "webhook_url": "https://discord.com/api/webhooks/..."
  },
  "auto_retry_fields": ["email", "phone", "address"],
  "debug_mode": false
}
```

---

## 🚀 Chargement des add-ons

### addons_loader.py (core)

Le fichier [`src/addons_loader.py`](src/addons_loader.py) gère le chargement automatique :

```python
def load_addons() -> Dict[str, Any]:
    """Charge tous les add-ons activés depuis addons/addons.json"""
    addons_config = load_json(ADDONS_DIR / "addons.json")
    loaded = {}
    
    for addon_name in addons_config.get("enabled", []):
        addon_dir = ADDONS_DIR / addon_name
        manifest = load_json(addon_dir / "manifest.json")
        
        if not manifest.get("enabled", True):
            continue
        
        # Importer le module
        module = importlib.import_module(f"addons.{addon_name}")
        
        # Charger les hooks
        hooks = {}
        for hook_name, hook_path in manifest.get("hooks", {}).items():
            func = getattr(module, hook_path.split(".")[-1], None)
            if func:
                hooks[hook_name] = func
        
        loaded[addon_name] = {
            "module": module,
            "manifest": manifest,
            "hooks": hooks
        }
    
    return loaded
```

### Exécution des hooks (injection_engine.py)

```python
def _call_addon_hook(hook_name: str, *args, **kwargs) -> Any:
    """Appelle un hook dans tous les add-ons chargés."""
    results = []
    for addon_name, addon_data in LOADED_ADDONS.items():
        hook_func = addon_data["hooks"].get(hook_name)
        if hook_func:
            try:
                result = hook_func(*args, **kwargs)
                if result is not None:
                    results.append((addon_name, result))
            except Exception as e:
                logger.write("WARN", f"[{addon_name}] Hook {hook_name} error: {e}", "YELLOW")
    return results
```

---

## 📊 Add-ons existants

### addon-arbitrage

**Fonction** : Monitoring des prix et opportunités d'arbitrage  
**Hooks utilisés** : `on_before_run`, `on_after_run`  
**Configuration** : `data/addon_arbitrage_config.json.example`

### addon-sniper

**Fonction** : Mode sniper pour achats ultra-rapides  
**Hooks utilisés** : `on_before_phase`, `on_step_failure`  
**Configuration** : `data/addon_sniper_config.json.example`

### addon-i18n (internationalisation)

**Fonction** : Traduction des messages (FR/EN)  
**Hooks utilisés** : Aucun (API de traduction `get_i18n_message`)  
**Configuration** : Locale via `LOCALE` env var

---

## 🎨 Template pour créer un add-on

Pour créer un nouvel add-on, utilisez la structure suivante :

```
addons/addon-mon-addon/
├── __init__.py        # Point d'entrée avec hooks
├── manifest.json      # Métadonnées et configuration
└── README.md          # Documentation
```

Référez-vous aux add-ons existants (ex: `addon-arbitrage`, `addon-sniper`) comme modèles. 
Chaque add-on doit implémenter :
- Structure de base avec `__init__.py`
- Tous les hooks nécessaires documentés
- Fichier de configuration exemple dans `data/`
- Tests unitaires dans `tests/`

---

## ✅ Checklist création d'add-on

1. ✅ Créer le répertoire `addons/addon-<nom>/`
2. ✅ Copier le template et adapter `__init__.py`
3. ✅ Créer `manifest.json` avec hooks et dépendances
4. ✅ Ajouter `data/addon_<nom>_config.json.example`
5. ✅ Documenter dans `README.md`
6. ✅ Activer dans `addons/addons.json`
7. ✅ Tester avec `python src/checkout_runner.py --test-addons`

---

## 🔗 Ressources

- **Guide complet** : [`docs/guide.md`](docs/guide.md)
- **Add-ons README** : [`addons/README.md`](addons/README.md)
- **Loader source** : [`src/addons_loader.py`](src/addons_loader.py)
- **Plan Phase 2** : `site_recorder_phases_robustesse_f9868a19.plan.md` section 123

---

**Mis à jour** : 6 février 2026  
**Version API** : 3.0.0 (avec utilitaires communs `addons/common/`)  
**Statut** : ✅ Production-ready

---

## 📄 Voir aussi

- **Template add-on** : [`addons/TEMPLATE.md`](../addons/TEMPLATE.md) - Guide complet pour créer un add-on
- **Utilitaires communs** : [`addons/common/__init__.py`](../addons/common/__init__.py)
- **Utilitaires Flask** : [`addons/common/flask_utils.py`](../addons/common/flask_utils.py)

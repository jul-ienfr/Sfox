# Structure du projet

Guide pour s'y retrouver dans les fichiers et dépendances.

---

## Dossiers principaux

| Dossier | Contenu |
|--------|--------|
| **src/** | Tous les scripts Python (core, checkout_runner, injection_engine, profile_manager, etc.). |
| **data/** | Données partagées et configuration : settings.json, reel.json, test_cards.json, points_relais.json, countries.json, urls.txt, last_run.json. |
| **docs/** | Documentation (structure.md, guide.md, optimisations.md, etc.). |
| **profiles/** | Un sous-dossier par profil unifié (metadata.json, cookies_desktop.json, cookies_mobile.json, logs, screenshots). |
| **site_configs/** | Config JSON par site (sélecteurs, phases). |

---

## Fichiers Python (dans src/)

| Fichier | Rôle | Dépend de |
|--------|------|-----------|
| **core.py** | Cœur partagé : chemins (BASE_DIR, DATA_DIR, SITE_CONFIGS_DIR), couleurs, liste profils, cache countries. | Aucun |
| **human_typing.py** | Saisie humaine / typos réalistes (clés QWERTY adjacentes). | Aucun |
| **checkout_phases.py** | Définition des phases du checkout (ordre, skip, méthodes livraison/paiement). | Aucun |
| **checkout_runner.py** | Menu profil + URLs, lancement navigateur, exécution checkout. | core, fingerprint |
| **injection_engine.py** | Moteur d'injection (remplissage, clics, vérification). | checkout_runner, human_typing, checkout_phases |
| **profile_manager.py** | Création et gestion des profils (menu). | core, fingerprint |
| **dropdown_helper.py** | Gestion des listes déroulantes complexes (Radix UI / Shadcn). | Aucun |
| **console_window.py** | Fenêtre console du launcher (taille, position, « toujours au premier plan »). | core |
| **fingerprint.py** | Génération des empreintes stables (profils). | Aucun |

**Point d'entrée principal** : **Launcher.bat** → appelle `src\checkout_runner.py` (charger profil, checkout) ou `src\profile_manager.py` (créer/supprimer).

---

## Chaîne d'exécution (checkout)

```
Launcher.bat  →  src\checkout_runner.py (menu)
                    ↓
              execute_profile()  →  import Camoufox (paresseux)
                    ↓
              injection_engine.run_injection()  →  checkout_phases (structure)
                                                   human_typing (typos)
```

- **Camoufox/Playwright** sont importés seulement au moment où le navigateur est lancé (dans `execute_profile`), pas au chargement du menu. Ça réduit la mémoire et le temps de démarrage du launcher.

---

## Fichiers de configuration et données

| Emplacement | Rôle |
|-------------|------|
| **data/settings.json** | Comportement global, profils de vitesse, timeouts, launcher. |
| **data/identity_data.json** | Données pour génération d'identités (noms, villes, adresses). |
| **data/fingerprint_data.json** | Données fingerprint (WebGL, résolutions, user-agents, tiers). |
| **data/ui_config.json** | Configuration UI (messages, labels, colonnes, menus). |
| **data/reel.json** | Profils de paiement réels (cartes, identités). |
| **data/test_cards.json** | Cartes de test (profile_manager.py mode test cards). |
| **data/points_relais.json** | Liste des points relais par transporteur. |
| **data/countries.json** | Codes pays → noms, indicatifs, alpha3 (cache partagé). |
| **data/urls.txt** | URLs de commande (checkout_runner). |
| **data/last_run.json** | Dernier run pour l'option « Relancer dernier ». |
| **site_configs/*.json** | Config par site (sélecteurs, phases, profil vitesse). |

---

## Fichiers JSON externalisés

### identity_data.json
Données pour la génération d'identités fictives :
- `first_names`, `last_names` : noms et prénoms
- `company_names` : noms d'entreprises
- `cities` : villes par pays (FR, TR, DE, ES, IT...)
- `street_prefixes`, `street_names` : éléments d'adresses
- `email_domains` : domaines email
- `phone_prefixes` : indicatifs téléphoniques par pays

### fingerprint_data.json
Données pour la génération de fingerprints :
- `webgl` : combinaisons WebGL par OS (windows, macos, linux, mobile)
- `user_agents` : user-agents par OS et tier (old, mid, recent)
- `tiers` : configurations matérielles cohérentes (GPU, RAM, CPU, résolution)
- `screen_resolutions` : résolutions desktop et mobile
- `platforms` : identifiants de plateforme
- `viewport_offsets` : décalages viewport

### ui_config.json
Configuration de l'interface utilisateur :
- `display` : largeur UI, colonnes du tableau
- `labels` : traductions (entity_types, device_types, delivery_types, speed_profiles)
- `messages` : messages de pause, checkout, profil, erreurs, succès
- `menus` : structure des menus (options, touches)
- `edit_profile_fields` : champs éditables avec types (dropdown, boolean, point_relais)

---

## Profils de vitesse (speed_profiles)

Trois profils prédéfinis dans `data/settings.json` :

| Profil | Description | Usage |
|--------|-------------|-------|
| **rapide** | Geek - vitesse maximale tout en restant humain | Sites familiers, tests rapides |
| **moyen** | Utilisateur lambda - vitesse normale | Usage standard |
| **lent** | Débutant - peu habitué aux achats en ligne | Sites sensibles, première visite |

### Configuration par défaut

Dans `data/settings.json` :
```json
"default_speed_profile": "rapide"
```

### Configuration par site

Dans chaque `site_configs/*.json`, deux options :

**Option 1 - Utiliser un profil prédéfini :**
```json
"speed_profile": "moyen"
```

**Option 2 - Paramètres personnalisés (surchargent le profil) :**
```json
"speed_profile": "rapide",
"typing_behavior": {
  "delay_min_ms": 20,
  "delay_max_ms": 50
}
```

### Priorité de fusion

1. Paramètres explicites du site (`typing_behavior`, `click_behavior`, etc.)
2. Profil de vitesse du site (`speed_profile`)
3. Profil de vitesse par défaut (`default_speed_profile`)
4. Paramètres globaux restants

---

## Optimisations ressources

- **Chemins centralisés** : core.py définit DATA_DIR, SITE_CONFIGS_DIR ; un seul chargement de countries (get_country_map_raw) partagé entre checkout_runner et injection_engine.
- **Import paresseux** : Camoufox/Playwright chargés uniquement au lancement du navigateur (execute_profile), pas au menu.
- **core**, **human_typing**, **checkout_phases** : petits modules sans dépendances lourdes.
- **profile_manager.py** : indépendant du checkout.

Pour aller plus vite : garder **docs/structure.md** à jour. Les scripts sont regroupés dans **src/** (convention courante en Python).

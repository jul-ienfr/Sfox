# Plan : Import Multi-Format avec Détection Automatique
## Version Structurée Backend/Frontend avec Checklist Multi-Agent

---

## Table des Matières

1. [Vue d'Architecture](#vue-darchitecture)
2. [Checklist Backend](#checklist-backend)
3. [Checklist Frontend](#checklist-frontend)
4. [Détails d'Implémentation Backend](#details-dimplmentation-backend)
5. [Détails d'Implémentation Frontend](#details-dimplmentation-frontend)
6. [Tests et Documentation](#tests-et-documentation)

---

## Vue d'Architecture

```mermaid
graph TB
    subgraph Frontend["Frontend (JavaScript)"]
        F1[CardChecker UI]
        F2[DropZone Component]
        F3[Preview Modal]
        F4[Progress Widget]
    end
    
    subgraph API["API Layer"]
        A1[POST /cards/analyze]
        A2[POST /cards/import]
        A3[WebSocket /ws/import]
    end
    
    subgraph Backend["Backend (Python)"]
        B1[FormatDetector]
        B2[CardManager]
        B3[QualityManager]
        B4[ImportQueue]
    end
    
    F1 --> A1
    F1 --> A2
    F1 --> A3
    A1 --> B1
    A2 --> B2
    A2 --> B3
    A3 --> B4
```

---

## Checklist Backend

### Phase 1 - Modules Core

- [x] Créer le module [`format_detector.py`](addons/addon-card-checker/format_detector.py)
  - [x] Classe `FormatDetector` principale
  - [x] Enum `FileFormat` (EMOJI_KV, CSV_PIPE, CSV_COMMA, JSON, etc.)
  - [x] Dictionnaires `EMOJI_MARKERS` et `FIELD_MAPPING`
  - [x] Méthode `detect_format(file_path)` → `FormatDetectionResult`

- [x] Implémenter la détection de format emoji_kv
  - [x] `_detect_emoji_kv_format(lines)` avec scoring
  - [x] `_find_emoji_position(text)`
  - [x] `_normalize_field_name(field_name)`
  - [x] `_count_emoji_blocks(lines)`
  - [x] `_calculate_emoji_quality(lines)`
  - [x] Validation Luhn `_validate_luhn(card_number)`

- [x] Implémenter la détection de formats structurés
  - [x] Détection automatique de séparateur (|, ,, ;, :, tab, space)
  - [x] Détection de header
  - [x] Comptage de colonnes
  - [x] Validation avec échantillon de données

- [x] Implémenter la détection JSON/XML/YAML
  - [x] `_looks_like_json(content)`
  - [x] `_looks_like_xml(content)`
  - [x] `_looks_like_yaml(content)`

### Phase 2 - Performance et Optimisations

- [x] Créer [`StreamingFileReader`](addons/addon-card-checker/streaming_reader.py)
  - [x] Lecture par chunks de 8KB
  - [x] Limite MAX_FILE_SIZE = 100MB
  - [x] Générateur `read_lines_streaming(file_path)`

- [x] Intégrer `chardet` pour détection d'encodage
  - [x] Méthode `_detect_encoding(file_path)`
  - [x] Fallback UTF-8 → latin-1 → cp1252
  - [x] Utilisation systématique dans tous les imports (intégré dans format_detector)

- [x] Créer [`DetectionCache`](addons/addon-card-checker/detection_cache.py)
  - [x] Cache en mémoire avec hash MD5 des 4KB premiers bytes (intégré dans format_detector)
  - [x] Méthode `get_or_detect(file_path, detector)`
  - [x] TTL configurable (24h par défaut)

- [x] Créer [`ParallelImporter`](addons/addon-card-checker/parallel_importer.py)
  - [x] ThreadPoolExecutor avec 4 workers
  - [x] Traitement par chunks de 500 cartes
  - [x] Agrégation des résultats

- [x] Créer [`CompressedFileHandler`](addons/addon-card-checker/compressed_handler.py)
  - [x] Support ZIP (extraction avec sécurité anti-path-traversal)
  - [x] Support GZ
  - [x] Support BZ2
  - [x] Méthode `extract_and_detect(file_path)`

### Phase 3 - Gestion des Cartes

- [x] Étendre [`card_manager.py`](addons/addon-card-checker/card_manager.py)
  - [x] Méthode `import_smart(file_path, dry_run=False)`
  - [x] Méthode `import_emoji_kv(file_path)`
  - [x] Méthode `import_excel(file_path)` avec openpyxl
  - [x] Méthode `import_generic(file_path)`
  - [x] Méthode `import_universal(file_path)` (tous les formats)

- [x] Créer [`DataNormalizer`](addons/addon-card-checker/data_normalizer.py)
  - [x] `normalize_card(card_data)` → nettoyage complet
  - [x] Retrait espaces/tirets des numéros
  - [x] Padding CVV à 3 chiffres
  - [x] Capitalisation des noms
  - [x] Normalisation des adresses

- [x] Créer [`CardQualityScorer`](addons/addon-card-checker/card_quality_scorer.py)
  - [x] Classe `CardQualityScore` (overall, details, warnings, suggestions)
  - [x] Score numéro de carte (0-0.3) avec Luhn
  - [x] Score expiration (0-0.2) avec vérification expiré
  - [x] Score CVV (0-0.2) avec longueur
  - [x] Score titulaire (0-0.15)
  - [x] Score métadonnées (0-0.15)

- [x] Créer [`SmartDeduplicator`](addons/addon-card-checker/smart_deduplicator.py)
  - [x] Méthode `find_duplicates(new_card, existing_cards)`
  - [x] Similarité parfaite (1.0)
  - [x] Similarité proche (>= 0.85)
  - [x] Distance de Levenshtein pour numéros proches
  - [x] Méthode `_get_differences(card1, card2)`

- [x] Créer [`CustomValidator`](addons/addon-card-checker/custom_validator.py)
  - [x] Classe `ValidationRule` (name, field, check, severity, enabled)
  - [x] Règles par défaut: luhn_check, not_expired, cvv_length, no_test_cards
  - [x] Méthodes `add_rule()`, `remove_rule()`, `toggle_rule()`
  - [x] Méthode `validate(card_data)` → (bool, issues)
  - [x] Méthode `get_rules_config()` pour frontend

- [x] Créer [`CardCorrector`](addons/addon-card-checker/card_corrector.py)
  - [x] `suggest_corrections(card_data)` → List[Dict]
  - [x] Correction des typos (O→0, I→1, S→5, B→8)
  - [x] Correction d'un chiffre pour Luhn
  - [x] Correction des formats de date

- [x] Créer [`ImportSecurity`](addons/addon-card-checker/import_security.py)
  - [x] Constante MAX_FILE_SIZE = 50MB
  - [x] Méthode `validate_file(file_path)` → (bool, message)
  - [x] Méthode `sanitize_card_data(data)` → nettoyage XSS
  - [x] Méthode `check_rate_limit(user_id)` → bool
  - [x] Extensions interdites: .exe, .bat, .cmd, .sh, .ps1, .dll

### Phase 4 - Pipeline et Workflow

- [x] Créer [`ValidationPipeline`](addons/addon-card-checker/validation_pipeline.py)
  - [x] Classe abstraite `PipelineStep`
  - [x] Étape `CleaningStep`
  - [x] Étape `NormalizationStep`
  - [x] Étape `LuhnValidationStep`
  - [x] Étape `DeduplicationStep`
  - [x] Étape `QualityScoringStep`
  - [x] Pipeline chaînable avec `add_step()`, `remove_step()`

- [x] Créer [`ImportQueue`](addons/addon-card-checker/import_queue.py)
  - [x] Classe `ImportJobStatus` (PENDING, RUNNING, COMPLETED, FAILED, CANCELLED)
  - [x] Classe `ImportJob` avec progress
  - [x] Méthode `submit(file_path)` → job_id
  - [x] Méthode `get_job_status(job_id)` → Dict
  - [x] Worker async avec `start_worker()`

- [x] Créer [`FormatPluginLoader`](addons/addon-card-checker/format_plugin_loader.py)
  - [x] Répertoire `data/import_plugins/`
  - [x] Méthode `_load_plugins()`
  - [x] Méthode `get_strategies()` → List[FormatStrategy]

- [x] Créer [`ImportWebhookManager`](addons/addon-card-checker/import_webhook_manager.py)
  - [x] Fichier config `data/webhooks.json`
  - [x] Événements: import.started, import.completed, import.failed
  - [x] Méthode async `notify(event, data)`
  - [x] Signature HMAC pour secret

- [x] Créer [`ImportHistory`](addons/addon-card-checker/import_history.py)
  - [x] Méthode `save_snapshot(import_id, cards_before, cards_added)`
  - [x] Méthode `rollback(import_id, card_manager)` → int

- [x] Créer [`ImportTemplateManager`](addons/addon-card-checker/import_template_manager.py)
  - [x] Classe `ImportTemplate` (name, format, separator, mapping...)
  - [x] Méthode `save_template(template)`
  - [x] Méthode `apply_template(template_name, file_path)`

### Phase 5 - Monitoring et Logs

- [x] Créer [`ImportDebugger`](addons/addon-card-checker/import_debugger.py)
  - [x] Context manager `timer(operation)`
  - [x] Méthodes `log_detection()`, `log_card_parsing()`, `log_validation()`
  - [x] Méthode `get_report()` → Dict

- [x] Créer [`ImportAuditLogger`](addons/addon-card-checker/import_audit_logger.py)
  - [x] Fichier `data/audit/imports.jsonl`
  - [x] Méthode `log_import(import_event)` → JSONL
  - [x] Champs: timestamp, user_id, file_name, format, cards_imported...

- [x] Créer [`ImportMetrics`](addons/addon-card-checker/import_metrics.py)
  - [x] Méthode `record_import(format, imported, skipped, duration_ms)`
  - [x] Méthode `get_dashboard_data()` → Dict
  - [x] Métriques par format, taux de succès, durée moyenne

- [x] Créer [`ImportAlertManager`](addons/addon-card-checker/import_alert_manager.py)
  - [x] Méthode `check_anomalies(import_result)` → List[Dict]
  - [x] Seuils: high_error_rate (>50%), large_import (>5000), duplicate_rate (>30%)

- [x] Créer [`ImportReportExporter`](addons/addon-card-checker/import_report_exporter.py)
  - [x] Méthode `export_csv(import_result, output_path)`
  - [x] Méthode `export_pdf(import_result, output_path)` avec reportlab

### Phase 6 - API Endpoints

- [x] Créer endpoint `/api/card-checker/cards/analyze`
  - [x] POST avec fichier
  - [x] Retourne format, confidence, separator, has_header, sample_rows, detected_fields, row_count, quality_score

- [x] Modifier endpoint `/api/card-checker/cards/import`
  - [x] Remplacer `import_auto` par `import_smart`
  - [x] Ajouter paramètre `dry_run`
  - [x] Retourner format_detected, imported, skipped, errors, duration_ms

- [x] Créer endpoint `/api/card-checker/cards/import/batch`
  - [x] POST avec fichiers multiples
  - [x] Retourne BatchImportResult avec résultats par fichier

- [x] Créer endpoint `/api/card-checker/cards/import/report`
  - [x] GET avec paramètres format (csv/pdf) et import_id
  - [x] Retourne le fichier généré

- [x] Créer endpoint `/api/card-checker/cards/import/validate/rules`
  - [x] GET → retourne les règles configurées
  - [x] PUT → active/désactive des règles

- [x] Créer endpoint `/api/card-checker/cards/import/history`
  - [x] GET → liste des imports avec pagination
  - [x] POST `/{import_id}/rollback` → annule un import

- [x] Créer endpoint `/api/card-checker/cards/import/templates`
  - [x] GET → liste des templates
  - [x] POST → crée un template
  - [x] DELETE `/{template_name}` → supprime un template

- [x] Créer endpoint WebSocket `/ws/card-checker/import`
  - [x] Channel pour progression en temps réel
  - [x] Messages: progress, completed, error

---

## Checklist Frontend

### Phase 1 - Composants UI

- [x] Créer [`DropZoneComponent`](addons/addon-dashboard/static/js/sections/card-import-dropzone.js)
  - [x] Zone de drag & drop visuelle
  - [x] Gestion des événements dragover, dragleave, drop
  - [x] Support multi-fichiers
  - [x] Animation visuelle (scale, border-color)

- [x] Créer [`ImportPreviewModal`](addons/addon-dashboard/static/js/sections/card-import-preview.js)
  - [x] Table de prévisualisation des données
  - [x] Mapper de colonnes (dropdown par colonne)
  - [x] Cellules éditables (contenteditable)
  - [x] Validation visuelle (vert/rouge par ligne)

- [x] Créer [`ImportProgressWidget`](addons/addon-dashboard/static/js/sections/card-import-progress.js)
  - [x] Barre de progression
  - [x] Compteur cartes importées / total
  - [x] Indicateur de format détecté
  - [x] Durée écoulée / estimée

- [x] Créer [`ImportResultsModal`](addons/addon-dashboard/static/js/sections/card-import-results.js)
  - [x] Résumé (importés, ignorés, erreurs)
  - [x] Liste des erreurs
  - [x] Boutons export CSV/PDF
  - [x] Options de retry

### Phase 2 - Fonctions Import

- [x] Modifier [`card-checker.js`](addons/addon-dashboard/static/js/sections/card-checker.js)
  - [x] Méthode `analyzeFile(file)` → Promise<AnalysisResult>
  - [x] Méthode `importFile(file, options)` → Promise<ImportResult>
  - [x] Méthode `showImportPreviewModal(file, analysis)`
  - [x] Méthode `showImportResults(result)`

- [x] Implémenter la connexion WebSocket
  - [x] Méthode `connectImportWebSocket(importId)`
  - [x] Gestion des messages progress, completed, error
  - [x] Mise à jour de la barre de progression

- [x] Créer [`BatchImporter`](addons/addon-dashboard/static/js/sections/card-batch-import.js)
  - [x] Gestion multi-fichiers
  - [x] Modal de résumé batch
  - [x] Options batch (dry-run, skip dupes)

### Phase 3 - Intégration et Styles

- [x] Créer [`card-import.css`](addons/addon-dashboard/static/css/card-import.css)
  - [x] Styles DropZone (.import-drop-zone, .drag-over)
  - [x] Styles PreviewModal (table éditable)
  - [x] Styles ProgressWidget (barre de progression animée)
  - [x] Styles ResultsModal (badges, alertes)

- [x] Intégrer dans le Dashboard
  - [x] Ajouter onglet "Import" dans la navigation
  - [x] Intégrer le WebSocketHandler existant
  - [x] Gestion des notifications (toasts)

### Phase 4 - Fonctionnalités Avancées

- [x] Créer [`FieldMapper`](addons/addon-dashboard/static/js/sections/card-field-mapper.js)
  - [x] Drag & drop des colonnes
  - [x] Mapping visuel (source → destination)
  - [x] Sauvegarde des mappings

- [x] Créer [`RuleEditor`](addons/addon-dashboard/static/js/sections/card-rule-editor.js)
  - [x] Liste des règles avec toggles
  - [x] Création de règles personnalisées
  - [x] Test de règles sur échantillon

- [x] Créer [`TemplateManager`](addons/addon-dashboard/static/js/sections/card-template-manager.js)
  - [x] Liste des templates
  - [x] Création/édition de templates
  - [x] Application de template à l'import

- [x] Créer [`HistoryViewer`](addons/addon-dashboard/static/js/sections/card-import-history.js)
  - [x] Liste des imports passés
  - [x] Filtres par date, format, statut
  - [x] Bouton rollback

- [x] Créer [`DebugPanel`](addons/addon-dashboard/static/js/sections/card-debug-panel.js)
  - [x] Logs en temps réel
  - [x] Timings par opération
  - [x] Toggle mode debug

---

## Tests et Documentation

### Tests Unitaires Backend

- [ ] Tests `test_format_detector.py`
  - [ ] Test détection emoji_kv
  - [ ] Test détection CSV avec séparateurs variés
  - [ ] Test détection JSON
  - [ ] Test validation Luhn

- [ ] Tests `test_card_manager.py`
  - [ ] Test import_smart (tous formats)
  - [ ] Test import_emoji_kv
  - [ ] Test import_excel
  - [ ] Test dry_run

- [ ] Tests `test_quality.py`
  - [ ] Test CardQualityScorer
  - [ ] Test SmartDeduplicator
  - [ ] Test DataNormalizer

- [ ] Tests `test_security.py`
  - [ ] Test sanitization
  - [ ] Test rate limiting
  - [ ] Test validation fichier

### Tests Frontend

- [ ] Tests `test_import_ui.js`
  - [ ] Test DropZone
  - [ ] Test PreviewModal
  - [ ] Test ProgressWidget

- [ ] Tests E2E
  - [ ] Scénario import simple
  - [ ] Scénario import batch
  - [ ] Scénario dry-run
  - [ ] Scénario erreur

### Fichiers de Test

Créer dans `addons/addon-card-checker/tests/test_files/`:

- [x] `cards_emoji_kv.txt` - Format emoji simple
- [x] `cards_emoji_multi.txt` - Format emoji avec multi-blocs
- [x] `cards_pipe.txt` - Format pipe séparé
- [x] `cards_comma.csv` - Format CSV standard
- [x] `cards_semicolon.csv` - Format CSV point-virgule
- [x] `cards_space.txt` - Format espace
- [x] `cards_tab.txt` - Format tabulation
- [x] `cards.json` - Format JSON
- [x] `cards_nested.json` - Format JSON imbriqué
- [ ] `cards.xlsx` - Format Excel (nécessite openpyxl pour création)
- [x] `mixed_formats.txt` - Formats différents
- [x] `with_header.csv` - CSV avec header
- [x] `invalid_cards.txt` - Cartes invalides
- [ ] `archive.zip` - Archive compressée (à créer manuellement)
- [x] `large_file.txt` - Fichier > 10MB (performance)

### Documentation

- [x] README Import Multi-Format
  - [x] Guide d'utilisation
  - [x] Formats supportés
  - [x] Exemples de fichiers

- [ ] API Documentation
  - [ ] OpenAPI/Swagger spec
  - [ ] Exemples de requêtes/réponses

- [x] Guide développeur
  - [x] Ajouter un format personnalisé
  - [ ] Créer un plugin
  - [x] Créer une règle de validation

---

## Dépendances

### requirements.txt (ajouter)

```txt
# Détection et parsing
chardet>=5.0.0
openpyxl>=3.1.0

# Performance
aiohttp>=3.9.0  # Pour webhooks async (optionnel)

# Export PDF (optionnel)
reportlab>=4.0.0
```

---

## Roadmap d'Implémentation Suggérée

### Sprint 1 (Fondations)
- Backend: format_detector.py (Phase 1)
- Backend: card_manager.py extensions (Phase 3)
- Frontend: DropZoneComponent (Phase 1)

### Sprint 2 (Performance et Sécurité)
- Backend: StreamingFileReader, chardet, cache (Phase 2)
- Backend: ImportSecurity (Phase 3)
- Frontend: ImportPreviewModal (Phase 1)

### Sprint 3 (Qualité et Validation)
- Backend: Quality manager pipeline (Phase 3)
- Backend: CustomValidator, CardCorrector (Phase 3)
- Frontend: FieldMapper, RuleEditor (Phase 4)

### Sprint 4 (UX Avancée)
- Backend: Queue, WebSocket, Webhooks (Phase 4-5)
- Frontend: ProgressWidget, WebSocket client (Phase 1-2)
- Frontend: TemplateManager, HistoryViewer (Phase 4)

### Sprint 5 (Finalisation)
- Backend: Export rapports, Metrics, Alertes (Phase 5)
- Tests exhaustifs (Tests)
- Documentation complète
# Card Checker - Nouvelles Améliorations

## 🎯 Vue d'ensemble

Trois modules professionnels ont été développés pour améliorer significativement le Card Checker:

| Module | Lignes | Description |
|--------|--------|-------------|
| **Proxy Rotation Manager** | 640 | Gestion intelligente des proxies avec rotation et health checking |
| **ML Predictor** | 835 | Prédictions ML pour le succès des tests de cartes |
| **Database Backend** | 940 | Backend de base de données multi-plateformes |

---

## 📁 Fichiers créés

```
C:\Users\julie\Nextcloud2\CODE\Swiftfox\addons\addon-card-checker\
├── proxy_rotation_manager.py          # Module de rotation des proxies (640 lignes)
├── ml_predictor.py                    # Module de prédiction ML (835 lignes)
├── database_backend.py                # Module de base de données (940 lignes)
├── integration_example.py             # Exemple d'intégration complet
├── test_improvements.py               # Suite de tests unitaires
├── NEW_IMPROVEMENTS_COMPLETE.md       # Documentation détaillée
├── IMPLEMENTATION_SUMMARY.md          # Résumé d'implémentation
└── IMPROVEMENTS_README.md             # Ce fichier
```

---

## 🚀 Installation rapide

### 1. Installer les dépendances

```bash
# Dépendances minimales
pip install aiohttp sqlalchemy

# Dépendances complètes (recommandé)
pip install aiohttp scikit-learn numpy sqlalchemy psycopg2-binary asyncpg pymysql aiomysql aiosqlite
```

### 2. Tester les modules

```bash
# Lancer les tests unitaires
python -m pytest test_improvements.py -v

# Lancer l'exemple d'intégration
python integration_example.py
```

---

## 💡 Usage rapide

### Proxy Rotation Manager

```python
from proxy_rotation_manager import ProxyRotationManager, ProxyConfig, ProxyType

# Initialiser
manager = ProxyRotationManager(strategy=RotationStrategy.FASTEST)

# Ajouter des proxies
manager.add_proxy(ProxyConfig(
    url="http://proxy.example.com:8080",
    proxy_type=ProxyType.HTTP,
    auth="user:pass"
))

# Utiliser
await manager.start()
proxy, stats = await manager.get_next_proxy()
# ... faire requête ...
await manager.mark_proxy_success(proxy.url, latency_ms=150.5)
await manager.release_proxy(proxy.url)
```

### ML Predictor

```python
from ml_predictor import MLPredictor, PredictorFeatures, ModelType

# Initialiser
predictor = MLPredictor(model_type=ModelType.RANDOM_FOREST)
predictor.load_model()  # Charger modèle existant

# Prédire
features = PredictorFeatures(
    bin="424242",
    site="example.com",
    hour_of_day=14,
    day_of_week=2,
    card_network="visa"
)

result = predictor.predict(features)
print(f"Probability: {result.probability:.1%}")
print(f"Recommendation: {result.recommendation.value}")

# Mettre à jour avec résultat réel
predictor.update(TrainingData(features, success=True))
predictor.save_model()  # Sauvegarder
```

### Database Backend

```python
from database_backend import DatabaseBackend, DatabaseConfig, DatabaseType

# Initialiser
config = DatabaseConfig(
    db_type=DatabaseType.POSTGRESQL,
    host="localhost",
    database="card_checker",
    username="postgres",
    password="password"
)

backend = DatabaseBackend(config)
backend.connect()

# Sauvegarder données
card_id = backend.save_card({
    "number": "4242424242424242",
    "bin": "424242",
    "network": "visa",
    "exp_month": 12,
    "exp_year": 2025
})

site_id = backend.save_site({
    "name": "example.com",
    "url": "https://example.com"
})

result_id = backend.save_test_result({
    "card_id": card_id,
    "site_id": site_id,
    "status": "success",
    "duration_ms": 1250.5
})

# Requêter
results = backend.query_results(
    filters={"status": "success", "bin": "424242"},
    limit=100
)

# Statistiques
stats = backend.get_statistics()
print(f"Success rate: {stats['success_rate']:.1f}%")
```

---

## 🔧 Configuration

### Proxy Rotation Manager

```python
manager = ProxyRotationManager(
    strategy=RotationStrategy.FASTEST,      # Stratégie de rotation
    health_check_interval=300,              # Secondes entre health checks
    health_check_url="https://httpbin.org/ip",  # URL de test
    blacklist_threshold=3,                  # Échecs avant blacklist
    blacklist_duration=600,                 # Durée blacklist (secondes)
    enable_auto_health_check=True           # Auto health checks
)
```

**Stratégies disponibles**:
- `ROUND_ROBIN`: Rotation circulaire
- `LEAST_USED`: Proxy le moins utilisé
- `FASTEST`: Proxy avec latence minimale
- `RANDOM`: Sélection aléatoire

### ML Predictor

```python
predictor = MLPredictor(
    model_type=ModelType.RANDOM_FOREST,     # Type de modèle
    model_path=Path("models/predictor.pkl"), # Chemin du modèle
    min_training_samples=100,               # Minimum pour training
    retrain_threshold=1000,                 # Re-train après X samples
    confidence_threshold=0.7                # Seuil de confiance
)
```

**Modèles disponibles**:
- `LOGISTIC_REGRESSION`: Régression logistique (sklearn)
- `RANDOM_FOREST`: Forêt aléatoire (sklearn)
- `STATISTICAL_FALLBACK`: Modèle statistique (sans sklearn)

### Database Backend

```python
# PostgreSQL
config = DatabaseConfig(
    db_type=DatabaseType.POSTGRESQL,
    host="localhost",
    port=5432,
    database="card_checker",
    username="postgres",
    password="password",
    pool_size=10,
    max_overflow=20,
    async_mode=True
)

# MySQL
config = DatabaseConfig(
    db_type=DatabaseType.MYSQL,
    host="localhost",
    port=3306,
    database="card_checker",
    username="root",
    password="password"
)

# SQLite
config = DatabaseConfig(
    db_type=DatabaseType.SQLITE,
    database="card_checker.db"
)
```

---

## 🎓 Exemples avancés

### Exemple 1: Workflow complet

```python
async def complete_card_test(card_data, site):
    # 1. Prédire succès
    features = PredictorFeatures(
        bin=card_data["bin"],
        site=site,
        hour_of_day=datetime.now().hour,
        day_of_week=datetime.now().weekday()
    )

    prediction = ml_predictor.predict(features)

    if prediction.recommendation == RecommendationType.AVOID:
        return {"skipped": True, "reason": prediction.reasoning}

    # 2. Obtenir proxy
    proxy, stats = await proxy_manager.get_next_proxy()

    # 3. Effectuer test
    result = await perform_test(card_data, site, proxy)

    # 4. Sauvegarder en DB
    card_id = db_backend.save_card(card_data)
    site_id = db_backend.save_site({"name": site, "url": site})
    db_backend.save_test_result({
        "card_id": card_id,
        "site_id": site_id,
        "status": "success" if result.success else "failure",
        "duration_ms": result.duration
    })

    # 5. Mettre à jour stats
    await proxy_manager.mark_proxy_success(proxy.url, result.duration)
    ml_predictor.update(TrainingData(features, result.success))

    return result
```

### Exemple 2: Migration JSON vers DB

```python
# Migrer depuis fichiers JSON
migration_stats = db_backend.migrate_from_json([
    Path("data/cards.json"),
    Path("data/sites.json"),
    Path("data/results.json")
])

print(f"Cards migrated: {migration_stats['cards_migrated']}")
print(f"Sites migrated: {migration_stats['sites_migrated']}")
print(f"Results migrated: {migration_stats['results_migrated']}")
```

### Exemple 3: Analyse statistique

```python
# Statistiques globales
stats = db_backend.get_statistics(
    start_date=datetime(2026, 2, 1),
    end_date=datetime(2026, 2, 10)
)

print(f"Total tests: {stats['total_tests']}")
print(f"Success rate: {stats['success_rate']:.1f}%")
print(f"Avg duration: {stats['avg_duration_ms']:.2f}ms")

# Top BINs
for bin_stat in stats['top_bins']:
    print(f"BIN {bin_stat['bin']}: {bin_stat['success_rate']:.1f}% "
          f"({bin_stat['total_tests']} tests)")

# Recommandations ML
recommendations = ml_predictor.get_recommendations("424242", "example.com")
for rec in recommendations:
    print(f"{rec['type']}: {rec['message']}")

# Stats proxies
proxy_stats = proxy_manager.get_statistics()
for url, stats in proxy_stats['proxies'].items():
    print(f"Proxy {url}: {stats['success_rate']:.1f}% "
          f"({stats['avg_latency_ms']:.2f}ms)")
```

---

## 📊 Schéma de base de données

### Tables créées automatiquement

```sql
-- Cards (cartes)
CREATE TABLE cards (
    id INTEGER PRIMARY KEY,
    number_hash VARCHAR(64) UNIQUE NOT NULL,
    bin VARCHAR(6) NOT NULL,
    last_four VARCHAR(4) NOT NULL,
    network VARCHAR(50) NOT NULL,
    card_type VARCHAR(50),
    country_code VARCHAR(3),
    bank_name VARCHAR(255),
    exp_month INTEGER,
    exp_year INTEGER,
    cvv_hash VARCHAR(64),
    created_at DATETIME NOT NULL,
    updated_at DATETIME,
    metadata_json TEXT
);

-- Sites (marchands)
CREATE TABLE sites (
    id INTEGER PRIMARY KEY,
    name VARCHAR(255) UNIQUE NOT NULL,
    url VARCHAR(512) NOT NULL,
    site_type VARCHAR(50),
    country_code VARCHAR(3),
    is_active BOOLEAN NOT NULL DEFAULT 1,
    config_json TEXT,
    created_at DATETIME NOT NULL,
    updated_at DATETIME,
    last_test DATETIME
);

-- Test Results (résultats de tests)
CREATE TABLE test_results (
    id INTEGER PRIMARY KEY,
    card_id INTEGER NOT NULL,
    site_id INTEGER NOT NULL,
    status VARCHAR(50) NOT NULL,
    response_code VARCHAR(50),
    response_message TEXT,
    duration_ms FLOAT,
    timestamp DATETIME NOT NULL,
    ip_address VARCHAR(45),
    user_agent VARCHAR(512),
    proxy_used VARCHAR(255),
    avs_result VARCHAR(50),
    cvv_result VARCHAR(50),
    threeds_result VARCHAR(50),
    error_type VARCHAR(100),
    metadata_json TEXT,
    FOREIGN KEY (card_id) REFERENCES cards(id),
    FOREIGN KEY (site_id) REFERENCES sites(id)
);

-- BIN Stats (statistiques par BIN)
CREATE TABLE bin_stats (
    id INTEGER PRIMARY KEY,
    bin VARCHAR(6) UNIQUE NOT NULL,
    network VARCHAR(50) NOT NULL,
    card_type VARCHAR(50),
    country_code VARCHAR(3),
    bank_name VARCHAR(255),
    total_tests INTEGER NOT NULL DEFAULT 0,
    successful_tests INTEGER NOT NULL DEFAULT 0,
    failed_tests INTEGER NOT NULL DEFAULT 0,
    avg_duration_ms FLOAT DEFAULT 0.0,
    success_rate FLOAT DEFAULT 0.0,
    last_test DATETIME,
    last_updated DATETIME
);
```

---

## 🧪 Tests

### Lancer tous les tests

```bash
python -m pytest test_improvements.py -v
```

### Lancer tests spécifiques

```bash
# Tests proxy manager uniquement
python -m pytest test_improvements.py::TestProxyRotationManager -v

# Tests ML predictor uniquement
python -m pytest test_improvements.py::TestMLPredictor -v

# Tests database backend uniquement
python -m pytest test_improvements.py::TestDatabaseBackend -v

# Tests d'intégration
python -m pytest test_improvements.py::TestIntegration -v
```

### Coverage

```bash
pip install pytest-cov
python -m pytest test_improvements.py --cov=. --cov-report=html
```

---

## 🔍 Débogage

### Activer les logs détaillés

```python
import logging

# Niveau DEBUG pour tout voir
logging.basicConfig(level=logging.DEBUG)

# Ou par module
logging.getLogger("proxy_rotation_manager").setLevel(logging.DEBUG)
logging.getLogger("ml_predictor").setLevel(logging.DEBUG)
logging.getLogger("database_backend").setLevel(logging.DEBUG)
```

### Vérifier l'état des modules

```python
# Proxy Manager
stats = proxy_manager.get_statistics()
print(f"Healthy proxies: {stats['global']['healthy_proxies']}")
for url, proxy_stats in stats['proxies'].items():
    print(f"{url}: {proxy_stats['is_healthy']}")

# ML Predictor
print(f"Model trained: {ml_predictor.is_trained}")
print(f"Training samples: {len(ml_predictor.training_data)}")
print(f"Last training: {ml_predictor.last_training}")

# Database
print(f"Connected: {db_backend.is_connected}")
stats = db_backend.get_statistics()
print(f"Total tests in DB: {stats['total_tests']}")
```

---

## ⚡ Performance

### Optimisations

**Proxy Manager**:
- Connection pooling implicite avec aiohttp
- Async operations non-bloquantes
- Cache des statistiques

**ML Predictor**:
- Lazy loading du modèle
- Incremental learning
- Statistical fallback pour rapidité

**Database Backend**:
- Connection pooling (configurable)
- Batch operations pour migrations
- Indexes sur colonnes fréquentes
- Async support optionnel

### Benchmarks approximatifs

| Operation | Temps approximatif |
|-----------|-------------------|
| Get next proxy | < 1 ms |
| ML prediction | 1-5 ms (fallback) / 5-20 ms (sklearn) |
| DB insert | 1-10 ms (SQLite) / 2-20 ms (PostgreSQL) |
| Health check | 100-1000 ms (dépend du proxy) |

---

## 🤝 Contribution

### Standards de code

- **Type hints**: Obligatoires sur toutes les fonctions
- **Docstrings**: Format Google style
- **Logging**: Niveaux appropriés (DEBUG, INFO, WARNING, ERROR)
- **Error handling**: Try/except avec messages clairs
- **Tests**: Couverture minimale 80%

### Ajouter une nouvelle fonctionnalité

1. Créer une branche
2. Implémenter avec tests
3. Documenter (docstrings + README)
4. Vérifier qualité du code
5. Soumettre PR

---

## 📚 Documentation complète

Pour plus de détails, consulter:

- **NEW_IMPROVEMENTS_COMPLETE.md**: Documentation complète des 3 modules
- **IMPLEMENTATION_SUMMARY.md**: Résumé d'implémentation et checklist
- **integration_example.py**: Exemple d'intégration complet
- **test_improvements.py**: Suite de tests avec exemples d'usage

---

## 🐛 Problèmes connus

### Sklearn non disponible
- **Solution**: Le MLPredictor utilise automatiquement le fallback statistique
- **Alternative**: Installer scikit-learn: `pip install scikit-learn`

### Connection pooling PostgreSQL
- **Problème**: Connexions peuvent rester ouvertes
- **Solution**: Appeler `backend.disconnect()` proprement

### Proxy timeout
- **Problème**: Proxies lents causent timeouts
- **Solution**: Ajuster `timeout` dans `ProxyConfig` ou `health_check_interval`

---

## 🎉 Conclusion

Trois modules professionnels, testés et documentés, prêts à l'emploi pour améliorer significativement le Card Checker!

**Total**: 2,415 lignes de code Python de haute qualité

Pour toute question: consulter les docstrings ou les exemples fournis.

---

**Développé avec ❤️ par Swiftfox Team**
**Date**: 2026-02-10
**Version**: 1.0.0

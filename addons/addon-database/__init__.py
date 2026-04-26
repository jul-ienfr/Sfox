#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Add-on Database : Gestion avancée des données et migrations.

Fonctionnalités:
- Support SQLite (par défaut)
- Migration vers PostgreSQL/MongoDB (préparé)
- Data warehouse (ETL)
- Analytics temps réel
- Query builder
- Backup/Restore automatisé
"""

import json
import logging
import sqlite3
import shutil
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, List, Optional, Tuple
from contextlib import contextmanager

# Utilisation des utilitaires communs
from addons.common import get_addon_paths, load_config, save_config, setup_logger

_paths = get_addon_paths(__file__)
_ADDON_DIR = _paths["addon_dir"]
_BASE_DIR = _paths["base_dir"]
_DATA_DIR = _paths["data_dir"]
_logger = setup_logger("addon-database")
_DATA_DIR = _BASE_DIR / "data"
_DB_PATH = _DATA_DIR / "camoufox.db"
_BACKUP_DIR = _DATA_DIR / "backups"
_logger = logging.getLogger("addon-database")

# Configuration
_config: Dict[str, Any] = {
    "db_type": "sqlite",  # sqlite, postgresql, mongodb
    "connection_string": str(_DB_PATH),
    "pool_size": 5,
    "auto_backup": True,
    "backup_interval_hours": 24,
    "retention_days": 30
}


@contextmanager
def get_connection():
    """Gestionnaire de contexte pour les connexions DB."""
    conn = sqlite3.connect(_DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()


def init_database() -> Dict[str, Any]:
    """
    Initialise la base de données avec les tables nécessaires.
    """
    _DATA_DIR.mkdir(parents=True, exist_ok=True)
    
    tables_created = []
    
    with get_connection() as conn:
        cursor = conn.cursor()
        
        # Table des runs (checkouts)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id TEXT UNIQUE,
                profile TEXT,
                url TEXT,
                config TEXT,
                status TEXT,
                started_at TIMESTAMP,
                finished_at TIMESTAMP,
                duration_ms INTEGER,
                error TEXT,
                metadata TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        tables_created.append("runs")
        
        # Table des profils
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS profiles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT UNIQUE,
                identity TEXT,
                fingerprint TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP,
                last_used_at TIMESTAMP,
                usage_count INTEGER DEFAULT 0,
                success_count INTEGER DEFAULT 0
            )
        """)
        tables_created.append("profiles")
        
        # Table des configurations
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS configs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT UNIQUE,
                content TEXT,
                domains TEXT,
                phases_count INTEGER,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP,
                usage_count INTEGER DEFAULT 0
            )
        """)
        tables_created.append("configs")
        
        # Table des métriques agrégées
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS metrics_daily (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date DATE UNIQUE,
                total_runs INTEGER DEFAULT 0,
                success_count INTEGER DEFAULT 0,
                failure_count INTEGER DEFAULT 0,
                avg_duration_ms REAL,
                profiles_used TEXT,
                configs_used TEXT
            )
        """)
        tables_created.append("metrics_daily")
        
        # Table d'audit
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS audit_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                action TEXT,
                table_name TEXT,
                record_id TEXT,
                old_value TEXT,
                new_value TEXT,
                user_id TEXT,
                timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        tables_created.append("audit_log")
        
        # Index pour les performances
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_runs_status ON runs(status)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_runs_profile ON runs(profile)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_runs_started ON runs(started_at)")
        
        conn.commit()
    
    return {
        "success": True,
        "tables_created": tables_created,
        "db_path": str(_DB_PATH)
    }


# ============================================================================
# CRUD Operations
# ============================================================================

def insert_run(run_data: Dict) -> Dict[str, Any]:
    """Insère un nouveau run."""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO runs (run_id, profile, url, config, status, started_at, metadata)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            run_data.get("run_id"),
            run_data.get("profile"),
            run_data.get("url"),
            run_data.get("config"),
            run_data.get("status", "pending"),
            run_data.get("started_at", datetime.now().isoformat()),
            json.dumps(run_data.get("metadata", {}))
        ))
        conn.commit()
        return {"success": True, "id": cursor.lastrowid}


def update_run(run_id: str, updates: Dict) -> Dict[str, Any]:
    """Met à jour un run."""
    with get_connection() as conn:
        cursor = conn.cursor()
        
        # Constante pour optimisation
        _ALLOWED_UPDATE_FIELDS = {"status", "finished_at", "duration_ms", "error"}
        
        set_clauses = []
        values = []
        
        for key, value in updates.items():
            if key in _ALLOWED_UPDATE_FIELDS:
                set_clauses.append(f"{key} = ?")
                values.append(value)
        
        if not set_clauses:
            return {"success": False, "error": "Aucun champ à mettre à jour"}
        
        values.append(run_id)
        
        cursor.execute(f"""
            UPDATE runs SET {', '.join(set_clauses)}
            WHERE run_id = ?
        """, values)
        conn.commit()
        
        return {"success": True, "updated": cursor.rowcount}


def get_runs(filters: Dict = None, limit: int = 100, offset: int = 0) -> List[Dict]:
    """Récupère les runs avec filtres."""
    with get_connection() as conn:
        cursor = conn.cursor()
        
        query = "SELECT * FROM runs WHERE 1=1"
        params = []
        
        if filters:
            if filters.get("status"):
                query += " AND status = ?"
                params.append(filters["status"])
            if filters.get("profile"):
                query += " AND profile = ?"
                params.append(filters["profile"])
            if filters.get("from_date"):
                query += " AND started_at >= ?"
                params.append(filters["from_date"])
            if filters.get("to_date"):
                query += " AND started_at <= ?"
                params.append(filters["to_date"])
        
        query += " ORDER BY started_at DESC LIMIT ? OFFSET ?"
        params.extend([limit, offset])
        
        cursor.execute(query, params)
        rows = cursor.fetchall()
        
        return [dict(row) for row in rows]


def get_run_stats() -> Dict[str, Any]:
    """Récupère les statistiques des runs."""
    with get_connection() as conn:
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT 
                COUNT(*) as total,
                SUM(CASE WHEN status = 'success' THEN 1 ELSE 0 END) as success_count,
                SUM(CASE WHEN status = 'failure' THEN 1 ELSE 0 END) as failure_count,
                AVG(duration_ms) as avg_duration
            FROM runs
        """)
        
        row = cursor.fetchone()
        
        return {
            "total": row["total"] or 0,
            "success_count": row["success_count"] or 0,
            "failure_count": row["failure_count"] or 0,
            "avg_duration_ms": round(row["avg_duration"] or 0, 2)
        }


# ============================================================================
# Query Builder
# ============================================================================

class QueryBuilder:
    """Builder pour construire des requêtes SQL."""
    
    def __init__(self, table: str):
        self.table = table
        self._select = ["*"]
        self._where = []
        self._order_by = []
        self._limit = None
        self._offset = None
        self._params = []
    
    def select(self, *columns):
        self._select = list(columns) if columns else ["*"]
        return self
    
    def where(self, column: str, operator: str, value: Any):
        self._where.append(f"{column} {operator} ?")
        self._params.append(value)
        return self
    
    def where_in(self, column: str, values: List):
        placeholders = ", ".join(["?" for _ in values])
        self._where.append(f"{column} IN ({placeholders})")
        self._params.extend(values)
        return self
    
    def order_by(self, column: str, direction: str = "ASC"):
        self._order_by.append(f"{column} {direction}")
        return self
    
    def limit(self, limit: int):
        self._limit = limit
        return self
    
    def offset(self, offset: int):
        self._offset = offset
        return self
    
    def build(self) -> Tuple[str, List]:
        query = f"SELECT {', '.join(self._select)} FROM {self.table}"
        
        if self._where:
            query += " WHERE " + " AND ".join(self._where)
        
        if self._order_by:
            query += " ORDER BY " + ", ".join(self._order_by)
        
        if self._limit is not None:
            query += f" LIMIT {self._limit}"
        
        if self._offset is not None:
            query += f" OFFSET {self._offset}"
        
        return query, self._params
    
    def execute(self) -> List[Dict]:
        query, params = self.build()
        with get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, params)
            return [dict(row) for row in cursor.fetchall()]


def query(table: str) -> QueryBuilder:
    """Crée un nouveau QueryBuilder."""
    return QueryBuilder(table)


# ============================================================================
# ETL (Extract, Transform, Load)
# ============================================================================

def extract_from_json(source_path: str) -> List[Dict]:
    """Extrait les données d'un fichier JSON."""
    path = Path(source_path)
    if not path.exists():
        return []
    
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, list):
                return data
            elif isinstance(data, dict):
                # Chercher une liste dans le dict
                for key in ["runs", "items", "data", "records"]:
                    if key in data and isinstance(data[key], list):
                        return data[key]
                return [data]
    except Exception:
        return []


def transform_runs(raw_data: List[Dict]) -> List[Dict]:
    """Transforme les données brutes en format standardisé."""
    transformed = []
    
    for item in raw_data:
        transformed.append({
            "run_id": item.get("run_id") or item.get("id") or str(hash(str(item)))[:8],
            "profile": item.get("profile", ""),
            "url": (item.get("urls") or [""])[0] if isinstance(item.get("urls"), list) else item.get("url", ""),
            "config": item.get("config", ""),
            "status": item.get("status", "unknown"),
            "started_at": item.get("started_at"),
            "finished_at": item.get("finished_at"),
            "duration_ms": item.get("duration_ms"),
            "metadata": {k: v for k, v in item.items() if k not in ["run_id", "profile", "url", "status"]}
        })
    
    return transformed


def load_to_database(data: List[Dict], table: str = "runs") -> Dict[str, Any]:
    """Charge les données dans la base."""
    inserted = 0
    errors = []
    
    for item in data:
        try:
            result = insert_run(item) if table == "runs" else {"success": False}
            if result.get("success"):
                inserted += 1
        except Exception as e:
            errors.append(str(e))
    
    return {
        "success": True,
        "inserted": inserted,
        "errors": errors[:10]  # Limiter le nombre d'erreurs retournées
    }


def run_etl(source: str, destination_table: str = "runs") -> Dict[str, Any]:
    """
    Exécute un pipeline ETL complet.
    """
    # Extract
    raw_data = extract_from_json(source)
    if not raw_data:
        return {"success": False, "error": "Aucune donnée extraite"}
    
    # Transform
    transformed = transform_runs(raw_data)
    
    # Load
    result = load_to_database(transformed, destination_table)
    
    return {
        "success": True,
        "extracted": len(raw_data),
        "transformed": len(transformed),
        "loaded": result.get("inserted", 0)
    }


# ============================================================================
# Backup & Restore
# ============================================================================

def create_backup(name: str = None) -> Dict[str, Any]:
    """Crée un backup de la base de données."""
    _BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    
    if not _DB_PATH.exists():
        return {"success": False, "error": "Base de données non trouvée"}
    
    backup_name = name or f"backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db"
    backup_path = _BACKUP_DIR / backup_name
    
    try:
        shutil.copy2(_DB_PATH, backup_path)
        return {
            "success": True,
            "backup_path": str(backup_path),
            "size_bytes": backup_path.stat().st_size
        }
    except Exception as e:
        return {"success": False, "error": str(e)}


def restore_backup(backup_name: str) -> Dict[str, Any]:
    """Restaure un backup."""
    backup_path = _BACKUP_DIR / backup_name
    
    if not backup_path.exists():
        return {"success": False, "error": "Backup non trouvé"}
    
    try:
        # Créer un backup du fichier actuel avant restauration
        if _DB_PATH.exists():
            shutil.copy2(_DB_PATH, _DB_PATH.with_suffix(".db.pre-restore"))
        
        shutil.copy2(backup_path, _DB_PATH)
        return {"success": True, "restored_from": backup_name}
    except Exception as e:
        return {"success": False, "error": str(e)}


def list_backups() -> List[Dict]:
    """Liste tous les backups disponibles."""
    if not _BACKUP_DIR.exists():
        return []
    
    backups = []
    for f in _BACKUP_DIR.glob("*.db"):
        backups.append({
            "name": f.name,
            "path": str(f),
            "size_bytes": f.stat().st_size,
            "created_at": datetime.fromtimestamp(f.stat().st_mtime).isoformat()
        })
    
    return sorted(backups, key=lambda x: x["created_at"], reverse=True)


def cleanup_old_backups(retention_days: int = None) -> Dict[str, Any]:
    """Supprime les backups plus anciens que retention_days."""
    days = retention_days or _config.get("retention_days", 30)
    cutoff = datetime.now().timestamp() - (days * 86400)
    
    deleted = 0
    for f in _BACKUP_DIR.glob("*.db"):
        if f.stat().st_mtime < cutoff:
            f.unlink()
            deleted += 1
    
    return {"success": True, "deleted": deleted}


# ============================================================================
# Status et configuration
# ============================================================================

def get_database_status() -> Dict[str, Any]:
    """Retourne le statut de la base de données."""
    status = {
        "db_type": _config.get("db_type"),
        "db_path": str(_DB_PATH),
        "exists": _DB_PATH.exists(),
        "size_bytes": _DB_PATH.stat().st_size if _DB_PATH.exists() else 0
    }
    
    if _DB_PATH.exists():
        with get_connection() as conn:
            cursor = conn.cursor()
            
            # Compter les tables
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
            status["tables"] = [row[0] for row in cursor.fetchall()]
            
            # Stats par table
            status["table_counts"] = {}
            for table in status["tables"]:
                cursor.execute(f"SELECT COUNT(*) FROM {table}")
                status["table_counts"][table] = cursor.fetchone()[0]
    
    return status


def get_config() -> Dict[str, Any]:
    """Retourne la configuration."""
    return _config.copy()


def update_config(new_config: Dict) -> Dict[str, Any]:
    """Met à jour la configuration."""
    _config.update(new_config)
    return {"success": True, "config": _config}


# ============================================================================
# Hooks
# ============================================================================

def register(register_hook):
    """Enregistre les hooks de l'add-on."""
    init_database()


# Export
__all__ = [
    "init_database",
    "insert_run",
    "update_run",
    "get_runs",
    "get_run_stats",
    "query",
    "QueryBuilder",
    "run_etl",
    "create_backup",
    "restore_backup",
    "list_backups",
    "cleanup_old_backups",
    "get_database_status",
    "get_config",
    "update_config",
    "register"
]

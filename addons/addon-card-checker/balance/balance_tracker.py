"""
Balance Tracker - Historique des découvertes de solde

Gère l'historique des soldes découverts, permet le suivi et l'analyse.
"""

import json
import sqlite3
from dataclasses import dataclass, asdict
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict, Any
from enum import Enum
import threading
import logging

logger = logging.getLogger(__name__)


class DiscoveryMethod(Enum):
    """Méthode utilisée pour découvrir le solde."""
    BINARY_SEARCH = "binary_search"
    PARTIAL_APPROVAL = "partial_approval"
    API_CHECK = "api_check"
    MANUAL = "manual"
    ESTIMATED = "estimated"


@dataclass
class BalanceRecord:
    """Enregistrement d'une découverte de solde."""
    id: Optional[int]
    card_id: str  # Hash ou identifiant unique de la carte
    balance: float
    confidence: float  # 0.0 - 1.0
    method: DiscoveryMethod
    site: Optional[str]  # Site utilisé pour la découverte
    currency: str
    discovered_at: datetime
    iterations: Optional[int]  # Nombre d'itérations si recherche binaire
    metadata: Dict[str, Any]
    
    def to_dict(self) -> Dict[str, Any]:
        """Convertit en dictionnaire."""
        return {
            "id": self.id,
            "card_id": self.card_id,
            "balance": self.balance,
            "confidence": self.confidence,
            "method": self.method.value,
            "site": self.site,
            "currency": self.currency,
            "discovered_at": self.discovered_at.isoformat(),
            "iterations": self.iterations,
            "metadata": self.metadata
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "BalanceRecord":
        """Crée depuis un dictionnaire."""
        return cls(
            id=data.get("id"),
            card_id=data["card_id"],
            balance=data["balance"],
            confidence=data["confidence"],
            method=DiscoveryMethod(data["method"]),
            site=data.get("site"),
            currency=data.get("currency", "USD"),
            discovered_at=datetime.fromisoformat(data["discovered_at"]),
            iterations=data.get("iterations"),
            metadata=data.get("metadata", {})
        )


class BalanceTracker:
    """
    Gestionnaire d'historique des découvertes de solde.
    
    Stocke et permet de requêter les soldes découverts.
    Utilise SQLite pour la persistance.
    """
    
    def __init__(self, db_path: Optional[Path] = None):
        """
        Args:
            db_path: Chemin vers la base SQLite. Si None, utilise un défaut.
        """
        if db_path is None:
            db_path = Path.home() / ".card_checker" / "balance_history.db"
        
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        
        self._lock = threading.Lock()
        self._init_database()
    
    def _init_database(self):
        """Initialise la structure de la base de données."""
        with self._get_connection() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS balance_records (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    card_id TEXT NOT NULL,
                    balance REAL NOT NULL,
                    confidence REAL NOT NULL,
                    method TEXT NOT NULL,
                    site TEXT,
                    currency TEXT DEFAULT 'USD',
                    discovered_at TEXT NOT NULL,
                    iterations INTEGER,
                    metadata TEXT,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # Index pour les recherches fréquentes
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_card_id 
                ON balance_records(card_id)
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_discovered_at 
                ON balance_records(discovered_at)
            """)
            
            conn.commit()
    
    def _get_connection(self) -> sqlite3.Connection:
        """Obtient une connexion à la base."""
        conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn
    
    def record(
        self,
        card_id: str,
        balance: float,
        confidence: float,
        method: DiscoveryMethod,
        site: Optional[str] = None,
        currency: str = "USD",
        iterations: Optional[int] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> BalanceRecord:
        """
        Enregistre une nouvelle découverte de solde.
        
        Args:
            card_id: Identifiant unique de la carte
            balance: Solde découvert
            confidence: Niveau de confiance (0.0 - 1.0)
            method: Méthode de découverte utilisée
            site: Site web utilisé (optionnel)
            currency: Devise (défaut: USD)
            iterations: Nombre d'itérations (pour recherche binaire)
            metadata: Données additionnelles
        
        Returns:
            L'enregistrement créé
        """
        record = BalanceRecord(
            id=None,
            card_id=card_id,
            balance=balance,
            confidence=min(1.0, max(0.0, confidence)),
            method=method,
            site=site,
            currency=currency,
            discovered_at=datetime.utcnow(),
            iterations=iterations,
            metadata=metadata or {}
        )
        
        with self._lock:
            with self._get_connection() as conn:
                cursor = conn.execute("""
                    INSERT INTO balance_records 
                    (card_id, balance, confidence, method, site, currency, 
                     discovered_at, iterations, metadata)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    record.card_id,
                    record.balance,
                    record.confidence,
                    record.method.value,
                    record.site,
                    record.currency,
                    record.discovered_at.isoformat(),
                    record.iterations,
                    json.dumps(record.metadata)
                ))
                record.id = cursor.lastrowid
                conn.commit()
        
        logger.info(f"Solde enregistré: {card_id[:8]}... = {balance} {currency}")
        return record
    
    def get_history(
        self,
        card_id: str,
        limit: int = 10
    ) -> List[BalanceRecord]:
        """
        Récupère l'historique des soldes pour une carte.
        
        Args:
            card_id: Identifiant de la carte
            limit: Nombre max d'enregistrements
        
        Returns:
            Liste des enregistrements, du plus récent au plus ancien
        """
        with self._get_connection() as conn:
            rows = conn.execute("""
                SELECT * FROM balance_records 
                WHERE card_id = ?
                ORDER BY discovered_at DESC
                LIMIT ?
            """, (card_id, limit)).fetchall()
        
        return [self._row_to_record(row) for row in rows]
    
    def get_all_history(
        self,
        limit: int = 100,
        method: Optional[DiscoveryMethod] = None,
        since: Optional[datetime] = None
    ) -> List[BalanceRecord]:
        """
        Récupère l'historique global des découvertes.
        
        Args:
            limit: Nombre max d'enregistrements
            method: Filtrer par méthode (optionnel)
            since: Ne prendre que les découvertes depuis cette date
        
        Returns:
            Liste des enregistrements
        """
        query = "SELECT * FROM balance_records WHERE 1=1"
        params: List[Any] = []
        
        if method:
            query += " AND method = ?"
            params.append(method.value)
        
        if since:
            query += " AND discovered_at >= ?"
            params.append(since.isoformat())
        
        query += " ORDER BY discovered_at DESC LIMIT ?"
        params.append(limit)
        
        with self._get_connection() as conn:
            rows = conn.execute(query, params).fetchall()
        
        return [self._row_to_record(row) for row in rows]
    
    def get_latest_balance(self, card_id: str) -> Optional[BalanceRecord]:
        """
        Récupère la dernière découverte de solde pour une carte.
        
        Args:
            card_id: Identifiant de la carte
        
        Returns:
            Dernier enregistrement ou None
        """
        history = self.get_history(card_id, limit=1)
        return history[0] if history else None
    
    def get_statistics(self) -> Dict[str, Any]:
        """
        Calcule des statistiques sur les découvertes.
        
        Returns:
            Dict avec les statistiques
        """
        with self._get_connection() as conn:
            # Nombre total
            total = conn.execute(
                "SELECT COUNT(*) FROM balance_records"
            ).fetchone()[0]
            
            # Par méthode
            by_method = {}
            for row in conn.execute("""
                SELECT method, COUNT(*), AVG(balance), AVG(confidence)
                FROM balance_records
                GROUP BY method
            """).fetchall():
                by_method[row[0]] = {
                    "count": row[1],
                    "avg_balance": row[2],
                    "avg_confidence": row[3]
                }
            
            # Statistiques de solde
            stats = conn.execute("""
                SELECT 
                    MIN(balance), MAX(balance), AVG(balance),
                    AVG(confidence), COUNT(DISTINCT card_id)
                FROM balance_records
            """).fetchone()
        
        return {
            "total_discoveries": total,
            "unique_cards": stats[4],
            "balance_min": stats[0],
            "balance_max": stats[1],
            "balance_avg": stats[2],
            "avg_confidence": stats[3],
            "by_method": by_method
        }
    
    def delete_history(self, card_id: str) -> int:
        """
        Supprime l'historique d'une carte.
        
        Args:
            card_id: Identifiant de la carte
        
        Returns:
            Nombre d'enregistrements supprimés
        """
        with self._lock:
            with self._get_connection() as conn:
                cursor = conn.execute(
                    "DELETE FROM balance_records WHERE card_id = ?",
                    (card_id,)
                )
                count = cursor.rowcount
                conn.commit()
        
        logger.info(f"Supprimé {count} enregistrements pour {card_id[:8]}...")
        return count
    
    def export_to_json(self, output_path: Path) -> int:
        """
        Exporte tous les enregistrements en JSON.
        
        Args:
            output_path: Chemin du fichier de sortie
        
        Returns:
            Nombre d'enregistrements exportés
        """
        records = self.get_all_history(limit=999999)
        
        data = {
            "exported_at": datetime.utcnow().isoformat(),
            "count": len(records),
            "records": [r.to_dict() for r in records]
        }
        
        output_path.write_text(json.dumps(data, indent=2), encoding='utf-8')
        logger.info(f"Exporté {len(records)} enregistrements vers {output_path}")
        return len(records)
    
    def _row_to_record(self, row: sqlite3.Row) -> BalanceRecord:
        """Convertit une ligne SQLite en BalanceRecord."""
        return BalanceRecord(
            id=row["id"],
            card_id=row["card_id"],
            balance=row["balance"],
            confidence=row["confidence"],
            method=DiscoveryMethod(row["method"]),
            site=row["site"],
            currency=row["currency"],
            discovered_at=datetime.fromisoformat(row["discovered_at"]),
            iterations=row["iterations"],
            metadata=json.loads(row["metadata"]) if row["metadata"] else {}
        )

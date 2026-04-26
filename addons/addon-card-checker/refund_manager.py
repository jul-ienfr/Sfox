"""
Refund Manager - Phase 24: Refund Management
=============================================

Fonctionnalités:
- Capture order ID si succès
- Lien vers page annulation
- Timer pour refund
- Alerte si pas refund dans X heures
- Liste commandes en attente
"""

import json
import logging
from pathlib import Path
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, asdict, field
from enum import Enum

logger = logging.getLogger("addon-card-checker.refund_manager")


class RefundStatus(Enum):
    """Statut du remboursement."""
    PENDING = "pending"           # En attente de refund
    INITIATED = "initiated"       # Refund demandé
    PROCESSING = "processing"     # En cours de traitement
    COMPLETED = "completed"       # Refund effectué
    FAILED = "failed"             # Refund échoué
    EXPIRED = "expired"           # Délai dépassé
    NOT_NEEDED = "not_needed"     # Pas de refund nécessaire


@dataclass
class OrderInfo:
    """Information sur une commande."""
    id: str
    card_id: str
    site_name: str
    order_id: str = ""              # ID commande sur le site
    confirmation_number: str = ""    # Numéro de confirmation
    amount: float = 0.0
    currency: str = "EUR"
    order_url: str = ""             # URL de la commande
    cancel_url: str = ""            # URL d'annulation
    status: str = "pending"
    created_at: str = ""
    refund_deadline: str = ""       # Date limite pour refund
    refund_status: str = "pending"
    refund_at: Optional[str] = None
    notes: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def __post_init__(self):
        if not self.created_at:
            self.created_at = datetime.utcnow().isoformat() + "Z"
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'OrderInfo':
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


@dataclass
class RefundAlert:
    """Alerte de refund."""
    order_id: str
    card_id: str
    site_name: str
    alert_type: str  # "deadline_approaching", "deadline_exceeded", "failed"
    message: str
    deadline: str
    hours_remaining: float
    created_at: str = ""
    
    def __post_init__(self):
        if not self.created_at:
            self.created_at = datetime.utcnow().isoformat() + "Z"
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class RefundManager:
    """Gestionnaire des remboursements."""
    
    ORDERS_FILE = "card_checker_orders.json"
    
    # Délais par défaut par site (en heures)
    DEFAULT_REFUND_DEADLINES = {
        "amazon": 48,
        "ebay": 72,
        "default": 24
    }
    
    def __init__(self, data_dir: Path, config: Dict[str, Any] = None):
        self.data_dir = Path(data_dir)
        self.config = config or {}
        self._orders: Dict[str, OrderInfo] = {}
        self._load()
    
    def _load(self):
        """Charge les commandes."""
        path = self.data_dir / self.ORDERS_FILE
        if path.exists():
            try:
                with open(path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self._orders = {
                        order_data['id']: OrderInfo.from_dict(order_data)
                        for order_data in data
                    }
                logger.info(f"Loaded {len(self._orders)} orders")
            except Exception as e:
                logger.error(f"Failed to load orders: {e}")
    
    def _save(self):
        """Sauvegarde les commandes."""
        try:
            self.data_dir.mkdir(parents=True, exist_ok=True)
            path = self.data_dir / self.ORDERS_FILE
            with open(path, 'w', encoding='utf-8') as f:
                json.dump([o.to_dict() for o in self._orders.values()], f, indent=2, ensure_ascii=False)
        except Exception as e:
            logger.error(f"Failed to save orders: {e}")
    
    def _generate_id(self) -> str:
        """Génère un ID unique."""
        import uuid
        return f"order_{uuid.uuid4().hex[:12]}"
    
    def _get_refund_deadline(self, site_name: str) -> str:
        """Calcule la deadline de refund pour un site."""
        site_lower = site_name.lower()
        hours = self.DEFAULT_REFUND_DEADLINES.get(
            site_lower, 
            self.DEFAULT_REFUND_DEADLINES["default"]
        )
        deadline = datetime.utcnow() + timedelta(hours=hours)
        return deadline.isoformat() + "Z"
    
    # ==================== CRUD ====================
    
    def create_order(self, card_id: str, site_name: str, 
                     order_id: str = "", amount: float = 0,
                     order_url: str = "", cancel_url: str = "",
                     **metadata) -> OrderInfo:
        """
        Crée une nouvelle commande à suivre.
        
        Args:
            card_id: ID de la carte utilisée
            site_name: Nom du site
            order_id: ID de commande sur le site
            amount: Montant
            order_url: URL de la commande
            cancel_url: URL d'annulation
            **metadata: Données supplémentaires
        
        Returns:
            OrderInfo créée
        """
        order = OrderInfo(
            id=self._generate_id(),
            card_id=card_id,
            site_name=site_name,
            order_id=order_id,
            amount=amount,
            order_url=order_url,
            cancel_url=cancel_url,
            refund_deadline=self._get_refund_deadline(site_name),
            metadata=metadata
        )
        
        self._orders[order.id] = order
        self._save()
        
        logger.info(f"Created order {order.id} for card {card_id} on {site_name}")
        return order
    
    def get_order(self, order_id: str) -> Optional[OrderInfo]:
        """Récupère une commande par ID."""
        return self._orders.get(order_id)
    
    def get_orders_for_card(self, card_id: str) -> List[OrderInfo]:
        """Récupère toutes les commandes d'une carte."""
        return [o for o in self._orders.values() if o.card_id == card_id]
    
    def get_pending_orders(self) -> List[OrderInfo]:
        """Récupère les commandes en attente de refund."""
        return [
            o for o in self._orders.values() 
            if o.refund_status in ["pending", "initiated", "processing"]
        ]
    
    def update_order(self, order_id: str, updates: Dict[str, Any]) -> Optional[OrderInfo]:
        """Met à jour une commande."""
        order = self._orders.get(order_id)
        if not order:
            return None
        
        for key, value in updates.items():
            if hasattr(order, key) and key not in ["id", "created_at"]:
                setattr(order, key, value)
        
        self._save()
        return order
    
    def delete_order(self, order_id: str) -> bool:
        """Supprime une commande."""
        if order_id in self._orders:
            del self._orders[order_id]
            self._save()
            return True
        return False
    
    # ==================== Refund Actions ====================
    
    def mark_refund_initiated(self, order_id: str) -> bool:
        """Marque une commande comme refund demandé."""
        order = self._orders.get(order_id)
        if order:
            order.refund_status = RefundStatus.INITIATED.value
            self._save()
            return True
        return False
    
    def mark_refund_completed(self, order_id: str) -> bool:
        """Marque une commande comme remboursée."""
        order = self._orders.get(order_id)
        if order:
            order.refund_status = RefundStatus.COMPLETED.value
            order.refund_at = datetime.utcnow().isoformat() + "Z"
            self._save()
            logger.info(f"Order {order_id} refunded")
            return True
        return False
    
    def mark_refund_failed(self, order_id: str, reason: str = "") -> bool:
        """Marque un refund comme échoué."""
        order = self._orders.get(order_id)
        if order:
            order.refund_status = RefundStatus.FAILED.value
            order.notes = reason
            self._save()
            return True
        return False
    
    def mark_not_needed(self, order_id: str) -> bool:
        """Marque une commande comme ne nécessitant pas de refund."""
        order = self._orders.get(order_id)
        if order:
            order.refund_status = RefundStatus.NOT_NEEDED.value
            self._save()
            return True
        return False
    
    # ==================== Alerts ====================
    
    def check_deadlines(self) -> List[RefundAlert]:
        """
        Vérifie les deadlines et génère des alertes.
        
        Returns:
            Liste des alertes
        """
        alerts = []
        now = datetime.utcnow()
        
        for order in self._orders.values():
            if order.refund_status not in ["pending", "initiated"]:
                continue
            
            if not order.refund_deadline:
                continue
            
            try:
                deadline = datetime.fromisoformat(order.refund_deadline.replace("Z", "+00:00"))
                deadline = deadline.replace(tzinfo=None)
            except (ValueError, TypeError):
                continue
            
            hours_remaining = (deadline - now).total_seconds() / 3600
            
            if hours_remaining <= 0:
                # Deadline passed
                order.refund_status = RefundStatus.EXPIRED.value
                alerts.append(RefundAlert(
                    order_id=order.id,
                    card_id=order.card_id,
                    site_name=order.site_name,
                    alert_type="deadline_exceeded",
                    message=f"Refund deadline exceeded for order {order.order_id}",
                    deadline=order.refund_deadline,
                    hours_remaining=hours_remaining
                ))
            elif hours_remaining <= 6:
                # Deadline approaching
                alerts.append(RefundAlert(
                    order_id=order.id,
                    card_id=order.card_id,
                    site_name=order.site_name,
                    alert_type="deadline_approaching",
                    message=f"Refund deadline in {hours_remaining:.1f} hours",
                    deadline=order.refund_deadline,
                    hours_remaining=hours_remaining
                ))
        
        if alerts:
            self._save()
        
        return alerts
    
    def get_overdue_orders(self) -> List[OrderInfo]:
        """Récupère les commandes dont la deadline est dépassée."""
        now = datetime.utcnow()
        overdue = []
        
        for order in self._orders.values():
            if order.refund_status not in ["pending", "initiated"]:
                continue
            
            if not order.refund_deadline:
                continue
            
            try:
                deadline = datetime.fromisoformat(order.refund_deadline.replace("Z", "+00:00"))
                deadline = deadline.replace(tzinfo=None)
                if deadline < now:
                    overdue.append(order)
            except (ValueError, TypeError):
                continue
        
        return overdue
    
    def get_orders_expiring_soon(self, hours: int = 12) -> List[Dict[str, Any]]:
        """Récupère les commandes qui expirent bientôt."""
        now = datetime.utcnow()
        threshold = now + timedelta(hours=hours)
        expiring = []
        
        for order in self._orders.values():
            if order.refund_status not in ["pending", "initiated"]:
                continue
            
            if not order.refund_deadline:
                continue
            
            try:
                deadline = datetime.fromisoformat(order.refund_deadline.replace("Z", "+00:00"))
                deadline = deadline.replace(tzinfo=None)
                if now < deadline <= threshold:
                    expiring.append({
                        "order": order.to_dict(),
                        "hours_remaining": (deadline - now).total_seconds() / 3600
                    })
            except (ValueError, TypeError):
                continue
        
        # Sort by hours remaining
        expiring.sort(key=lambda x: x["hours_remaining"])
        return expiring
    
    # ==================== Statistics ====================
    
    def get_statistics(self) -> Dict[str, Any]:
        """Retourne les statistiques des refunds."""
        orders = list(self._orders.values())
        
        by_status = {}
        for status in RefundStatus:
            by_status[status.value] = sum(1 for o in orders if o.refund_status == status.value)
        
        by_site = {}
        for order in orders:
            site = order.site_name
            if site not in by_site:
                by_site[site] = {"total": 0, "refunded": 0, "pending": 0}
            by_site[site]["total"] += 1
            if order.refund_status == "completed":
                by_site[site]["refunded"] += 1
            elif order.refund_status in ["pending", "initiated"]:
                by_site[site]["pending"] += 1
        
        total_amount = sum(o.amount for o in orders)
        refunded_amount = sum(o.amount for o in orders if o.refund_status == "completed")
        pending_amount = sum(o.amount for o in orders if o.refund_status in ["pending", "initiated"])
        
        return {
            "total_orders": len(orders),
            "by_status": by_status,
            "by_site": by_site,
            "amounts": {
                "total": total_amount,
                "refunded": refunded_amount,
                "pending": pending_amount
            },
            "overdue_count": len(self.get_overdue_orders())
        }


# Export
__all__ = [
    'RefundStatus',
    'OrderInfo',
    'RefundAlert',
    'RefundManager'
]

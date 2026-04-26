"""
Addon Refund - Gestion des remboursements
=========================================

Addon séparé pour gérer les remboursements de tous les checkouts.
Pas spécifique au Card Checker - fonctionnalité globale du dashboard.

Fonctionnalités:
- Capture order ID après checkout réussi
- Lien vers page annulation
- Timer pour refund avec alertes
- Alerte si pas refund dans X heures
- Liste commandes en attente de refund
- Statistiques par site/période
"""

import json
import logging
from pathlib import Path
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional, Callable
from dataclasses import dataclass, asdict, field
from enum import Enum

# Utilisation des utilitaires communs
from addons.common import get_addon_paths, load_config, save_config, setup_logger

_paths = get_addon_paths(__file__)
_ADDON_DIR = _paths["addon_dir"]
_BASE_DIR = _paths["base_dir"]
_DATA_DIR = _paths["data_dir"]
logger = setup_logger("addon-refund")

# ============================================================
# ENUMS & DATACLASSES
# ============================================================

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
    profile_id: str               # Profil utilisé (pas card_id - c'est global)
    site_name: str
    order_id: str = ""            # ID commande sur le site
    confirmation_number: str = "" # Numéro de confirmation
    amount: float = 0.0
    currency: str = "EUR"
    product_url: str = ""         # URL du produit acheté
    order_url: str = ""           # URL de la commande
    cancel_url: str = ""          # URL d'annulation
    status: str = "success"       # Statut checkout
    created_at: str = ""
    refund_deadline: str = ""     # Date limite pour refund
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
    profile_id: str
    site_name: str
    alert_type: str  # "deadline_approaching", "deadline_exceeded", "failed"
    message: str
    deadline: str
    hours_remaining: float
    created_at: str = ""
    acknowledged: bool = False
    
    def __post_init__(self):
        if not self.created_at:
            self.created_at = datetime.utcnow().isoformat() + "Z"
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


# ============================================================
# REFUND MANAGER
# ============================================================

class RefundManager:
    """Gestionnaire des remboursements - Global pour tous les checkouts."""
    
    ORDERS_FILE = "refund_orders.json"
    ALERTS_FILE = "refund_alerts.json"
    
    # Délais par défaut par site (en heures)
    DEFAULT_REFUND_DEADLINES = {
        "amazon": 48,
        "amazon.fr": 48,
        "amazon.de": 48,
        "amazon.com": 48,
        "ebay": 72,
        "ebay.fr": 72,
        "fnac": 24,
        "fnac.com": 24,
        "darty": 24,
        "boulanger": 24,
        "cdiscount": 48,
        "aliexpress": 168,  # 7 jours
        "wish": 168,
        "default": 24
    }
    
    # Seuils d'alerte (en heures)
    ALERT_THRESHOLDS = {
        "warning": 12,      # Alerte jaune
        "critical": 6,      # Alerte rouge
        "urgent": 2         # Alerte urgente
    }
    
    def __init__(self, data_dir: Path = None, config: Dict[str, Any] = None):
        self.data_dir = Path(data_dir) if data_dir else Path(__file__).parent.parent.parent / "data"
        self.config = config or {}
        self._orders: Dict[str, OrderInfo] = {}
        self._alerts: List[RefundAlert] = []
        self._load()
    
    def _load(self):
        """Charge les commandes et alertes."""
        # Orders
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
        
        # Alerts
        alerts_path = self.data_dir / self.ALERTS_FILE
        if alerts_path.exists():
            try:
                with open(alerts_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self._alerts = [RefundAlert(**a) for a in data]
            except Exception as e:
                logger.error(f"Failed to load alerts: {e}")
    
    def _save(self):
        """Sauvegarde les commandes."""
        try:
            self.data_dir.mkdir(parents=True, exist_ok=True)
            path = self.data_dir / self.ORDERS_FILE
            with open(path, 'w', encoding='utf-8') as f:
                json.dump([o.to_dict() for o in self._orders.values()], f, indent=2, ensure_ascii=False)
        except Exception as e:
            logger.error(f"Failed to save orders: {e}")
    
    def _save_alerts(self):
        """Sauvegarde les alertes."""
        try:
            self.data_dir.mkdir(parents=True, exist_ok=True)
            path = self.data_dir / self.ALERTS_FILE
            with open(path, 'w', encoding='utf-8') as f:
                json.dump([a.to_dict() for a in self._alerts], f, indent=2, ensure_ascii=False)
        except Exception as e:
            logger.error(f"Failed to save alerts: {e}")
    
    def _generate_id(self) -> str:
        """Génère un ID unique."""
        import uuid
        return f"order_{uuid.uuid4().hex[:12]}"
    
    def _get_refund_deadline(self, site_name: str, custom_hours: int = None) -> str:
        """Calcule la deadline de refund pour un site."""
        if custom_hours:
            hours = custom_hours
        else:
            site_lower = site_name.lower()
            hours = self.DEFAULT_REFUND_DEADLINES.get(
                site_lower, 
                self.DEFAULT_REFUND_DEADLINES["default"]
            )
        deadline = datetime.utcnow() + timedelta(hours=hours)
        return deadline.isoformat() + "Z"
    
    # ==================== CRUD ====================
    
    def create_order(self, profile_id: str, site_name: str, 
                     order_id: str = "", amount: float = 0,
                     product_url: str = "", order_url: str = "", 
                     cancel_url: str = "", custom_deadline_hours: int = None,
                     **metadata) -> OrderInfo:
        """
        Crée une nouvelle commande à suivre.
        
        Args:
            profile_id: ID du profil utilisé
            site_name: Nom du site
            order_id: ID de commande sur le site
            amount: Montant
            product_url: URL du produit
            order_url: URL de la commande
            cancel_url: URL d'annulation
            custom_deadline_hours: Deadline personnalisée en heures
            **metadata: Données supplémentaires
        
        Returns:
            OrderInfo créée
        """
        order = OrderInfo(
            id=self._generate_id(),
            profile_id=profile_id,
            site_name=site_name,
            order_id=order_id,
            amount=amount,
            product_url=product_url,
            order_url=order_url,
            cancel_url=cancel_url,
            refund_deadline=self._get_refund_deadline(site_name, custom_deadline_hours),
            metadata=metadata
        )
        
        self._orders[order.id] = order
        self._save()
        
        logger.info(f"Created order {order.id} for profile {profile_id} on {site_name}")
        return order
    
    def get_order(self, order_id: str) -> Optional[OrderInfo]:
        """Récupère une commande par ID."""
        return self._orders.get(order_id)
    
    def get_all_orders(self, limit: int = 100, offset: int = 0) -> List[OrderInfo]:
        """Récupère toutes les commandes avec pagination."""
        orders = sorted(
            self._orders.values(),
            key=lambda o: o.created_at,
            reverse=True
        )
        return orders[offset:offset + limit]
    
    def get_orders_for_profile(self, profile_id: str) -> List[OrderInfo]:
        """Récupère toutes les commandes d'un profil."""
        return [o for o in self._orders.values() if o.profile_id == profile_id]
    
    def get_orders_for_site(self, site_name: str) -> List[OrderInfo]:
        """Récupère toutes les commandes d'un site."""
        return [o for o in self._orders.values() if o.site_name.lower() == site_name.lower()]
    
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
    
    def clear_completed(self) -> int:
        """Supprime les commandes complétées (refund effectué ou non nécessaire)."""
        to_delete = [
            o.id for o in self._orders.values()
            if o.refund_status in ["completed", "not_needed"]
        ]
        for oid in to_delete:
            del self._orders[oid]
        self._save()
        return len(to_delete)
    
    # ==================== Refund Actions ====================
    
    def mark_refund_initiated(self, order_id: str, notes: str = "") -> bool:
        """Marque une commande comme refund demandé."""
        order = self._orders.get(order_id)
        if order:
            order.refund_status = RefundStatus.INITIATED.value
            if notes:
                order.notes = notes
            self._save()
            return True
        return False
    
    def mark_refund_completed(self, order_id: str, notes: str = "") -> bool:
        """Marque une commande comme remboursée."""
        order = self._orders.get(order_id)
        if order:
            order.refund_status = RefundStatus.COMPLETED.value
            order.refund_at = datetime.utcnow().isoformat() + "Z"
            if notes:
                order.notes = notes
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
    
    def mark_not_needed(self, order_id: str, reason: str = "") -> bool:
        """Marque une commande comme ne nécessitant pas de refund."""
        order = self._orders.get(order_id)
        if order:
            order.refund_status = RefundStatus.NOT_NEEDED.value
            if reason:
                order.notes = reason
            self._save()
            return True
        return False
    
    def extend_deadline(self, order_id: str, extra_hours: int) -> bool:
        """Étend la deadline d'une commande."""
        order = self._orders.get(order_id)
        if order and order.refund_deadline:
            try:
                current = datetime.fromisoformat(order.refund_deadline.replace("Z", "+00:00"))
                current = current.replace(tzinfo=None)
                new_deadline = current + timedelta(hours=extra_hours)
                order.refund_deadline = new_deadline.isoformat() + "Z"
                self._save()
                return True
            except (ValueError, TypeError):
                pass
        return False
    
    # ==================== Alerts ====================
    
    def check_deadlines(self) -> List[RefundAlert]:
        """
        Vérifie les deadlines et génère des alertes.
        
        Returns:
            Liste des nouvelles alertes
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
                alert = RefundAlert(
                    order_id=order.id,
                    profile_id=order.profile_id,
                    site_name=order.site_name,
                    alert_type="deadline_exceeded",
                    message=f"⚠️ Deadline dépassée pour {order.site_name} - Commande {order.order_id}",
                    deadline=order.refund_deadline,
                    hours_remaining=hours_remaining
                )
                alerts.append(alert)
                self._alerts.append(alert)
                
            elif hours_remaining <= self.ALERT_THRESHOLDS["urgent"]:
                alert = RefundAlert(
                    order_id=order.id,
                    profile_id=order.profile_id,
                    site_name=order.site_name,
                    alert_type="urgent",
                    message=f"🔴 URGENT: {hours_remaining:.0f}h restantes pour {order.site_name}",
                    deadline=order.refund_deadline,
                    hours_remaining=hours_remaining
                )
                alerts.append(alert)
                self._alerts.append(alert)
                
            elif hours_remaining <= self.ALERT_THRESHOLDS["critical"]:
                alert = RefundAlert(
                    order_id=order.id,
                    profile_id=order.profile_id,
                    site_name=order.site_name,
                    alert_type="critical",
                    message=f"🟠 {hours_remaining:.1f}h restantes pour {order.site_name}",
                    deadline=order.refund_deadline,
                    hours_remaining=hours_remaining
                )
                alerts.append(alert)
                self._alerts.append(alert)
                
            elif hours_remaining <= self.ALERT_THRESHOLDS["warning"]:
                alert = RefundAlert(
                    order_id=order.id,
                    profile_id=order.profile_id,
                    site_name=order.site_name,
                    alert_type="warning",
                    message=f"🟡 {hours_remaining:.1f}h restantes pour {order.site_name}",
                    deadline=order.refund_deadline,
                    hours_remaining=hours_remaining
                )
                alerts.append(alert)
                self._alerts.append(alert)
        
        if alerts:
            self._save()
            self._save_alerts()
        
        return alerts
    
    def get_alerts(self, acknowledged: bool = None) -> List[RefundAlert]:
        """Récupère les alertes, optionnellement filtrées."""
        if acknowledged is None:
            return self._alerts
        return [a for a in self._alerts if a.acknowledged == acknowledged]
    
    def acknowledge_alert(self, order_id: str) -> bool:
        """Marque les alertes d'une commande comme lues."""
        updated = False
        for alert in self._alerts:
            if alert.order_id == order_id and not alert.acknowledged:
                alert.acknowledged = True
                updated = True
        if updated:
            self._save_alerts()
        return updated
    
    def clear_old_alerts(self, days: int = 7) -> int:
        """Supprime les alertes anciennes."""
        cutoff = datetime.utcnow() - timedelta(days=days)
        old_count = len(self._alerts)
        self._alerts = [
            a for a in self._alerts
            if datetime.fromisoformat(a.created_at.replace("Z", "+00:00")).replace(tzinfo=None) > cutoff
        ]
        new_count = len(self._alerts)
        if old_count != new_count:
            self._save_alerts()
        return old_count - new_count
    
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
                by_site[site] = {"total": 0, "refunded": 0, "pending": 0, "failed": 0, "amount": 0}
            by_site[site]["total"] += 1
            by_site[site]["amount"] += order.amount
            if order.refund_status == "completed":
                by_site[site]["refunded"] += 1
            elif order.refund_status in ["pending", "initiated"]:
                by_site[site]["pending"] += 1
            elif order.refund_status == "failed":
                by_site[site]["failed"] += 1
        
        by_profile = {}
        for order in orders:
            pid = order.profile_id
            if pid not in by_profile:
                by_profile[pid] = {"total": 0, "refunded": 0, "pending": 0}
            by_profile[pid]["total"] += 1
            if order.refund_status == "completed":
                by_profile[pid]["refunded"] += 1
            elif order.refund_status in ["pending", "initiated"]:
                by_profile[pid]["pending"] += 1
        
        total_amount = sum(o.amount for o in orders)
        refunded_amount = sum(o.amount for o in orders if o.refund_status == "completed")
        pending_amount = sum(o.amount for o in orders if o.refund_status in ["pending", "initiated"])
        lost_amount = sum(o.amount for o in orders if o.refund_status in ["failed", "expired"])
        
        return {
            "total_orders": len(orders),
            "by_status": by_status,
            "by_site": by_site,
            "by_profile": by_profile,
            "amounts": {
                "total": total_amount,
                "refunded": refunded_amount,
                "pending": pending_amount,
                "lost": lost_amount,
                "currency": "EUR"
            },
            "overdue_count": len(self.get_overdue_orders()),
            "expiring_soon_count": len(self.get_orders_expiring_soon(12)),
            "unacknowledged_alerts": len([a for a in self._alerts if not a.acknowledged])
        }


# ============================================================
# ADDON REGISTRATION
# ============================================================

_refund_manager: RefundManager = None

def get_manager() -> RefundManager:
    """Récupère l'instance du RefundManager."""
    global _refund_manager
    if _refund_manager is None:
        data_dir = Path(__file__).parent.parent.parent / "data"
        _refund_manager = RefundManager(data_dir)
    return _refund_manager


def _on_checkout_success(profile_id: str = "", site_name: str = "", order_info: dict = None, **kwargs):
    """Crée automatiquement une entrée de refund après un checkout réussi."""
    manager = get_manager()
    order_info = order_info or {}
    manager.create_order(
        profile_id=profile_id,
        site_name=site_name,
        order_id=order_info.get("order_id", ""),
        amount=order_info.get("amount", 0),
        product_url=order_info.get("product_url", ""),
        order_url=order_info.get("order_url", ""),
        cancel_url=order_info.get("cancel_url", "")
    )


def register(register_hook: Callable) -> None:
    """Enregistre les hooks de l'add-on."""
    logger.info("Addon Refund registered")
    if callable(register_hook):
        register_hook("on_checkout_success", _on_checkout_success)


# Export
__all__ = [
    'RefundStatus',
    'OrderInfo', 
    'RefundAlert',
    'RefundManager',
    'get_manager',
    'register'
]

"""
Schémas Pydantic pour la validation des configurations.

Ce module définit les modèles de validation pour ui_config.json et autres
configurations du projet. Utilise Pydantic v2 pour une validation stricte
avec gestion gracieuse des erreurs.
"""

from typing import Dict, List, Optional, Any, Literal
from pydantic import BaseModel, Field, field_validator, model_validator
import logging

logger = logging.getLogger(__name__)


# =============================================================================
# Sous-modèles pour UIConfig
# =============================================================================

class ColorsSchema(BaseModel):
    """Schéma pour les codes couleur ANSI."""
    RED: str = Field(default="\033[91m", description="Rouge")
    GREEN: str = Field(default="\033[92m", description="Vert")
    YELLOW: str = Field(default="\033[93m", description="Jaune")
    CYAN: str = Field(default="\033[96m", description="Cyan")
    MAGENTA: str = Field(default="\033[95m", description="Magenta")
    BLUE: str = Field(default="\033[94m", description="Bleu")
    WHITE: str = Field(default="\033[97m", description="Blanc")
    RESET: str = Field(default="\033[0m", description="Reset")
    BOLD: str = Field(default="\033[1m", description="Gras")
    
    model_config = {"extra": "allow"}  # Permet _comment et autres champs


class TableColumnsSchema(BaseModel):
    """Schéma pour les largeurs de colonnes du tableau."""
    num: int = Field(default=3, ge=1, le=10)
    profile: int = Field(default=18, ge=5, le=50)
    country: int = Field(default=5, ge=2, le=20)
    type: int = Field(default=9, ge=3, le=20)
    card: int = Field(default=6, ge=3, le=20)
    proxy: int = Field(default=6, ge=3, le=20)
    screen: int = Field(default=10, ge=5, le=30)
    device: int = Field(default=5, ge=3, le=20)
    last_used: int = Field(default=10, ge=5, le=30)


class TruncationSchema(BaseModel):
    """Schéma pour les limites de troncation."""
    date: int = Field(default=10, ge=5, le=30)
    profile_name: int = Field(default=14, ge=5, le=50)
    location: int = Field(default=37, ge=10, le=100)


class ConsoleMinWidthsSchema(BaseModel):
    """Schéma pour les largeurs minimales de console."""
    default: int = Field(default=90, ge=60, le=300)
    real_mode: int = Field(default=105, ge=60, le=300)


class DisplaySchema(BaseModel):
    """Schéma pour les paramètres d'affichage."""
    ui_width: int = Field(default=78, ge=40, le=200)
    min_console_width: int = Field(default=80, ge=40, le=300)
    min_console_height: int = Field(default=24, ge=10, le=100)
    wrap_text_max_width: int = Field(default=76, ge=30, le=200)
    wrap_text_indent: str = Field(default="    ")
    separator_char: str = Field(default=".", max_length=5)
    separator_length: int = Field(default=60, ge=10, le=200)
    table_columns: TableColumnsSchema = Field(default_factory=TableColumnsSchema)
    truncation: TruncationSchema = Field(default_factory=TruncationSchema)
    console_extra_lines: int = Field(default=18, ge=0, le=100)
    console_min_widths: ConsoleMinWidthsSchema = Field(default_factory=ConsoleMinWidthsSchema)


class ProfileFormatsSchema(BaseModel):
    """Schéma pour les formats de noms de profils."""
    real_prefix: str = Field(default="Real_")
    virtual_prefix: str = Field(default="Virtual_")
    test_prefix: str = Field(default="Test_")
    random_prefix: str = Field(default="Test_Random_")
    id_padding: int = Field(default=3, ge=1, le=10)
    mobile_suffix: str = Field(default="_Mobile")
    desktop_suffix: str = Field(default="_PC")
    
    model_config = {"extra": "allow"}


class SymbolsSchema(BaseModel):
    """Schéma pour les symboles UI."""
    unified_connector: str = Field(default="╠═")
    simple_connector: str = Field(default="└─")
    box_top_left: str = Field(default="╔")
    box_top_right: str = Field(default="╗")
    box_bottom_left: str = Field(default="╚")
    box_bottom_right: str = Field(default="╝")
    box_horizontal: str = Field(default="═")
    box_vertical: str = Field(default="║")
    box_left_t: str = Field(default="╠")
    box_right_t: str = Field(default="╣")
    success_icon: str = Field(default="√")
    failure_icon: str = Field(default="✗")
    arrow: str = Field(default="→")
    
    model_config = {"extra": "allow"}


class EntityTypesLabelsSchema(BaseModel):
    """Schéma pour les labels de types d'entités."""
    company: str = Field(default="Pro")
    pro: str = Field(default="Pro")
    individual: str = Field(default="Perso")
    perso: str = Field(default="Perso")


class DeviceTypesLabelsSchema(BaseModel):
    """Schéma pour les labels de types d'appareils."""
    desktop: str = Field(default="PC")
    mobile: str = Field(default="Mobile")


class DeliveryTypesLabelsSchema(BaseModel):
    """Schéma pour les labels de types de livraison."""
    domicile: str = Field(default="Domicile")
    point_relais: str = Field(default="Point Relais")
    chronopost: str = Field(default="Chronopost")
    colissimo: str = Field(default="Colissimo")
    mondial_relay: str = Field(default="Mondial Relay")
    
    model_config = {"extra": "allow"}


class SpeedProfilesLabelsSchema(BaseModel):
    """Schéma pour les labels de profils de vitesse."""
    rapide: str = Field(default="RAPIDE (geek)")
    moyen: str = Field(default="MOYEN (lambda)")
    lent: str = Field(default="LENT (débutant)")


class YesNoLabelsSchema(BaseModel):
    """Schéma pour les labels oui/non."""
    yes: str = Field(default="YES")
    no: str = Field(default="NO")
    ok: str = Field(default="OK")


class LabelsSchema(BaseModel):
    """Schéma pour tous les labels."""
    entity_types: EntityTypesLabelsSchema = Field(default_factory=EntityTypesLabelsSchema)
    device_types: DeviceTypesLabelsSchema = Field(default_factory=DeviceTypesLabelsSchema)
    delivery_types: DeliveryTypesLabelsSchema = Field(default_factory=DeliveryTypesLabelsSchema)
    speed_profiles: SpeedProfilesLabelsSchema = Field(default_factory=SpeedProfilesLabelsSchema)
    yes_no: YesNoLabelsSchema = Field(default_factory=YesNoLabelsSchema)


class PauseMessagesSchema(BaseModel):
    """Schéma pour les messages de pause."""
    header: str = Field(default="--- Pause pendant la commande ---")
    keys_info: str = Field(default="Console :  P  ou  Espace  = pause,  R  = reprendre,  S  = tout arrêter.")
    browser_info: str = Field(default="Navigateur : clic, scroll ou frappe manuelle = pause automatique.")
    state_change: str = Field(default="Un message s'affichera à chaque changement d'état.")
    paused: str = Field(default="[PAUSE] Script en pause. Appuyez sur R pour reprendre.")
    resumed: str = Field(default="[REPRISE] Pause désactivée, reprise du script.")
    stopped: str = Field(default="[STOP] Arrêt demandé par l'utilisateur.")
    auto_paused: str = Field(default="[PAUSE AUTO] Interaction manuelle détectée. Appuyez sur R pour reprendre.")


class CheckoutMessagesSchema(BaseModel):
    """Schéma pour les messages de checkout."""
    phase_start: str = Field(default="Début de la phase {phase}")
    phase_end: str = Field(default="Fin de la phase {phase}")
    field_filled: str = Field(default="{field} : '{value}'")
    field_verified: str = Field(default="{field} : vérifié OK")
    field_retry: str = Field(default="{field} : tentative {attempt}/{max}")
    field_error: str = Field(default="{field} : erreur après {max} tentatives")
    cart_checking: str = Field(default="Vérification du panier...")
    cart_empty: str = Field(default="Panier vide")
    cart_has_items: str = Field(default="Panier : {count} article(s)")
    waiting_js: str = Field(default="Attente du chargement JavaScript...")
    waiting_fields: str = Field(default="Attente des champs de la phase...")
    screenshot_saved: str = Field(default="Screenshot sauvegardé : {path}")
    test_mode_pause: str = Field(default="[MODE TEST] Pause avant validation finale")


class ProfileMessagesSchema(BaseModel):
    """Schéma pour les messages de profil."""
    created: str = Field(default="Profil '{name}' créé avec succès !")
    deleted: str = Field(default="Profil '{name}' supprimé.")
    modified: str = Field(default="Profil '{name}' modifié.")
    not_found: str = Field(default="Profil '{name}' introuvable.")
    already_exists: str = Field(default="Le profil '{name}' existe déjà.")
    unified_created: str = Field(default="Profil unifié créé (Desktop + Mobile)")


class ErrorMessagesSchema(BaseModel):
    """Schéma pour les messages d'erreur."""
    file_not_found: str = Field(default="Fichier {file} introuvable")
    json_error: str = Field(default="Erreur de lecture JSON : {error}")
    timeout: str = Field(default="Timeout dépassé ({timeout}ms)")
    selector_not_found: str = Field(default="Sélecteur '{selector}' introuvable")
    iframe_error: str = Field(default="Erreur iframe : {error}")
    network_error: str = Field(default="Erreur réseau : {error}")
    validation_error: str = Field(default="Erreur de validation : {error}")


class SuccessMessagesSchema(BaseModel):
    """Schéma pour les messages de succès."""
    payment_confirmed: str = Field(default="Paiement confirmé !")
    order_completed: str = Field(default="Commande terminée avec succès")
    cookies_saved: str = Field(default="Cookies sauvegardés")
    cookies_loaded: str = Field(default="Cookies chargés ({count})")


class MessagesSchema(BaseModel):
    """Schéma pour tous les messages."""
    pause: PauseMessagesSchema = Field(default_factory=PauseMessagesSchema)
    checkout: CheckoutMessagesSchema = Field(default_factory=CheckoutMessagesSchema)
    profile: ProfileMessagesSchema = Field(default_factory=ProfileMessagesSchema)
    errors: ErrorMessagesSchema = Field(default_factory=ErrorMessagesSchema)
    success: SuccessMessagesSchema = Field(default_factory=SuccessMessagesSchema)


class MenuOptionSchema(BaseModel):
    """Schéma pour une option de menu."""
    key: str = Field(..., min_length=1)
    label: str = Field(..., min_length=1)


class MainMenuSchema(BaseModel):
    """Schéma pour le menu principal."""
    title: str = Field(default="MENU PRINCIPAL")
    options: List[MenuOptionSchema] = Field(default_factory=list)


class ProfileManagementMenuSchema(BaseModel):
    """Schéma pour le menu de gestion des profils."""
    title: str = Field(default="GESTION DES PROFILS")
    options: List[MenuOptionSchema] = Field(default_factory=list)


class CheckoutMenuKeysSchema(BaseModel):
    """Schéma pour les touches du menu checkout."""
    all: str = Field(default="A")
    multiple: str = Field(default="P")
    last: str = Field(default="L")
    modify: str = Field(default="M")
    test_mode: str = Field(default="T")
    quit: str = Field(default="0")


class CheckoutMenuLabelsSchema(BaseModel):
    """Schéma pour les labels du menu checkout."""
    all: str = Field(default="Tous")
    multiple: str = Field(default="Plusieurs (ex: 1,2,3)")
    last: str = Field(default="Relancer dernier")
    modify: str = Field(default="Modifier profil")
    test_mode: str = Field(default="Mode Test")
    quit: str = Field(default="Quitter")


class CheckoutMenuSchema(BaseModel):
    """Schéma pour le menu checkout."""
    title: str = Field(default="SELECTION DU PROFIL")
    keys: CheckoutMenuKeysSchema = Field(default_factory=CheckoutMenuKeysSchema)
    labels: CheckoutMenuLabelsSchema = Field(default_factory=CheckoutMenuLabelsSchema)


class MenusSchema(BaseModel):
    """Schéma pour tous les menus."""
    main: MainMenuSchema = Field(default_factory=MainMenuSchema)
    profile_management: ProfileManagementMenuSchema = Field(default_factory=ProfileManagementMenuSchema)
    checkout: CheckoutMenuSchema = Field(default_factory=CheckoutMenuSchema)


class EditProfileFieldSchema(BaseModel):
    """Schéma pour un champ éditable de profil."""
    id: int = Field(..., ge=1)
    key: str = Field(..., min_length=1)
    label: str = Field(..., min_length=1)
    type: Optional[str] = Field(default=None)
    options: Optional[List[str]] = Field(default=None)
    
    @field_validator('type')
    @classmethod
    def validate_type(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            allowed = {'dropdown', 'boolean', 'point_relais', 'text'}
            if v not in allowed:
                logger.warning(f"Type de champ inconnu '{v}', sera traité comme 'text'")
        return v


# =============================================================================
# Schéma principal UIConfig
# =============================================================================

class UIConfigSchema(BaseModel):
    """
    Schéma principal pour la configuration UI (ui_config.json).
    
    Valide la structure complète avec des valeurs par défaut sensées
    pour une dégradation gracieuse en cas de données manquantes.
    """
    colors: ColorsSchema = Field(default_factory=ColorsSchema)
    display: DisplaySchema = Field(default_factory=DisplaySchema)
    profile_formats: ProfileFormatsSchema = Field(default_factory=ProfileFormatsSchema)
    symbols: SymbolsSchema = Field(default_factory=SymbolsSchema)
    labels: LabelsSchema = Field(default_factory=LabelsSchema)
    messages: MessagesSchema = Field(default_factory=MessagesSchema)
    menus: MenusSchema = Field(default_factory=MenusSchema)
    edit_profile_fields: List[EditProfileFieldSchema] = Field(default_factory=list)
    
    # Permet les champs supplémentaires comme _description
    model_config = {"extra": "allow"}
    
    @model_validator(mode='after')
    def validate_menu_options(self) -> 'UIConfigSchema':
        """Vérifie que les menus ont au moins une option de sortie."""
        main_keys = [opt.key for opt in self.menus.main.options]
        if "0" not in main_keys:
            logger.warning("Menu principal sans option de sortie (key='0')")
        return self


# =============================================================================
# Fonctions utilitaires de validation
# =============================================================================

def validate_ui_config(data: Dict[str, Any]) -> tuple[UIConfigSchema, List[str]]:
    """
    Valide un dictionnaire de configuration UI.
    
    Args:
        data: Dictionnaire de configuration brute
        
    Returns:
        Tuple (config validée, liste des warnings)
    """
    warnings: List[str] = []
    
    try:
        config = UIConfigSchema.model_validate(data)
        return config, warnings
    except Exception as e:
        logger.error(f"Erreur de validation UIConfig: {e}")
        # Fallback: retourner une config par défaut
        warnings.append(f"Configuration invalide, utilisation des défauts: {e}")
        return UIConfigSchema(), warnings


def get_default_ui_config() -> UIConfigSchema:
    """Retourne une configuration UI par défaut valide."""
    return UIConfigSchema()


def config_to_dict(config: UIConfigSchema) -> Dict[str, Any]:
    """Convertit un schéma validé en dictionnaire."""
    return config.model_dump(exclude_none=True)


__all__ = [
    # Schéma principal
    "UIConfigSchema",
    
    # Sous-schémas (pour usage externe si nécessaire)
    "ColorsSchema",
    "DisplaySchema",
    "ProfileFormatsSchema",
    "SymbolsSchema",
    "LabelsSchema",
    "MessagesSchema",
    "MenusSchema",
    "EditProfileFieldSchema",
    
    # Fonctions utilitaires
    "validate_ui_config",
    "get_default_ui_config",
    "config_to_dict",
]

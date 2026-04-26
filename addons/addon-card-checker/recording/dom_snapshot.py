
logger = logging.getLogger("addon-card-checker.dom_snapshot")
"""
DOM Snapshot - Capture et analyse des snapshots DOM.

Permet de capturer l'état complet du DOM et de le comparer.
"""

import re
import json
import hashlib
from pathlib import Path
from typing import Optional, Dict, Any, List, Tuple, Set
from dataclasses import dataclass, field
from datetime import datetime
from html.parser import HTMLParser
from difflib import unified_diff, SequenceMatcher
import logging


@dataclass
class FormField:
    """Représentation d'un champ de formulaire."""
    name: str
    field_type: str
    id: Optional[str] = None
    value: Optional[str] = None
    placeholder: Optional[str] = None
    required: bool = False
    disabled: bool = False
    options: List[str] = field(default_factory=list)  # Pour select
    attributes: Dict[str, str] = field(default_factory=dict)


@dataclass
class FormInfo:
    """Informations sur un formulaire."""
    id: Optional[str]
    action: Optional[str]
    method: str
    fields: List[FormField]
    submit_buttons: List[Dict[str, str]]


@dataclass
class ErrorMessage:
    """Message d'erreur détecté dans le DOM."""
    text: str
    element_type: str
    css_classes: List[str]
    context: Optional[str] = None
    severity: str = "error"  # error, warning, info


@dataclass
class DOMSnapshot:
    """Représentation d'un snapshot DOM."""
    html: str
    url: str
    title: str
    timestamp: datetime
    checksum: str
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    @property
    def size_bytes(self) -> int:
        return len(self.html.encode('utf-8'))


@dataclass
class DOMComparison:
    """Résultat de comparaison entre deux snapshots."""
    are_identical: bool
    similarity_ratio: float
    added_elements: List[str]
    removed_elements: List[str]
    modified_elements: List[str]
    diff_text: str
    summary: str


class HTMLElementExtractor(HTMLParser):
    """Extracteur d'éléments HTML pour analyse."""
    
    def __init__(self):
        super().__init__()
        self.forms: List[Dict[str, Any]] = []
        self.current_form: Optional[Dict[str, Any]] = None
        self.errors: List[Dict[str, Any]] = []
        self.elements: List[Dict[str, Any]] = []
        self._element_stack: List[str] = []
        self._text_buffer: List[str] = []
        
        # Patterns for error detection
        self.error_classes = {
            'error', 'alert', 'warning', 'danger', 'invalid', 
            'fail', 'failed', 'decline', 'declined', 'reject',
            'err', 'mistake', 'problem', 'issue'
        }
        self.error_ids = {'error', 'alert', 'warning', 'message'}
    
    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]):
        attrs_dict = {k: v or '' for k, v in attrs}
        self._element_stack.append(tag)
        
        element = {
            'tag': tag,
            'attrs': attrs_dict,
        }
        self.elements.append(element)
        
        # Track forms
        if tag == 'form':
            self.current_form = {
                'id': attrs_dict.get('id'),
                'action': attrs_dict.get('action'),
                'method': attrs_dict.get('method', 'get').upper(),
                'fields': [],
                'buttons': [],
            }
        
        # Track form fields
        if self.current_form is not None:
            if tag == 'input':
                field = {
                    'name': attrs_dict.get('name'),
                    'type': attrs_dict.get('type', 'text'),
                    'id': attrs_dict.get('id'),
                    'value': attrs_dict.get('value'),
                    'placeholder': attrs_dict.get('placeholder'),
                    'required': 'required' in attrs_dict,
                    'disabled': 'disabled' in attrs_dict,
                }
                self.current_form['fields'].append(field)
            
            elif tag == 'select':
                field = {
                    'name': attrs_dict.get('name'),
                    'type': 'select',
                    'id': attrs_dict.get('id'),
                    'required': 'required' in attrs_dict,
                    'options': [],
                }
                self.current_form['fields'].append(field)
            
            elif tag == 'textarea':
                field = {
                    'name': attrs_dict.get('name'),
                    'type': 'textarea',
                    'id': attrs_dict.get('id'),
                    'placeholder': attrs_dict.get('placeholder'),
                    'required': 'required' in attrs_dict,
                }
                self.current_form['fields'].append(field)
            
            elif tag == 'button' or (tag == 'input' and attrs_dict.get('type') in ('submit', 'button')):
                button = {
                    'type': attrs_dict.get('type', 'submit'),
                    'name': attrs_dict.get('name'),
                    'value': attrs_dict.get('value'),
                }
                self.current_form['buttons'].append(button)
        
        # Detect error elements
        classes = set(attrs_dict.get('class', '').lower().split())
        element_id = attrs_dict.get('id', '').lower()
        
        if classes & self.error_classes or any(e in element_id for e in self.error_ids):
            self.errors.append({
                'tag': tag,
                'classes': list(classes),
                'id': attrs_dict.get('id'),
                'text': '',  # Will be filled in handle_data
            })
        
        self._text_buffer = []
    
    def handle_endtag(self, tag: str):
        if self._element_stack and self._element_stack[-1] == tag:
            self._element_stack.pop()
        
        if tag == 'form' and self.current_form is not None:
            self.forms.append(self.current_form)
            self.current_form = None
        
        # Update last error with accumulated text
        text = ''.join(self._text_buffer).strip()
        if self.errors and not self.errors[-1]['text'] and text:
            self.errors[-1]['text'] = text[:500]  # Limit length
    
    def handle_data(self, data: str):
        self._text_buffer.append(data)


class DOMSnapshotter:
    """
    Gestionnaire de snapshots DOM.
    
    Permet de capturer l'état complet du DOM d'une page,
    le comparer avec d'autres snapshots, et extraire des informations.
    """
    
    def __init__(self, output_dir: Optional[str] = None):
        """
        Initialise le snapshotter.
        
        Args:
            output_dir: Répertoire pour sauvegarder les snapshots
        """
        self.output_dir = Path(output_dir) if output_dir else Path.cwd() / "dom_snapshots"
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.snapshots: Dict[str, DOMSnapshot] = {}
    
    def _compute_checksum(self, html: str) -> str:
        """Calcule le checksum MD5 du HTML."""
        return hashlib.md5(html.encode('utf-8')).hexdigest()
    
    async def capture(
        self,
        page: Any,
        name: Optional[str] = None,
        save: bool = True
    ) -> DOMSnapshot:
        """
        Capture le DOM complet de la page.
        
        Args:
            page: Page Playwright
            name: Nom optionnel pour identifier le snapshot
            save: Si True, sauvegarde dans un fichier
            
        Returns:
            Le snapshot capturé
        """
        # Get full HTML
        html = await page.content()
        
        # Get page info
        url = page.url
        title = await page.title()
        
        snapshot = DOMSnapshot(
            html=html,
            url=url,
            title=title,
            timestamp=datetime.now(),
            checksum=self._compute_checksum(html),
            metadata={
                "name": name,
                "viewport": await page.viewport_size() if hasattr(page, 'viewport_size') else None,
            }
        )
        
        # Store in memory
        snapshot_id = name or snapshot.checksum[:12]
        self.snapshots[snapshot_id] = snapshot
        
        # Save to file if requested
        if save:
            await self._save_snapshot(snapshot, snapshot_id)
        
        return snapshot
    
    async def _save_snapshot(self, snapshot: DOMSnapshot, snapshot_id: str):
        """Sauvegarde un snapshot sur disque."""
        # Save HTML
        html_path = self.output_dir / f"{snapshot_id}.html"
        html_path.write_text(snapshot.html, encoding='utf-8')
        
        # Save metadata
        meta_path = self.output_dir / f"{snapshot_id}.meta.json"
        meta = {
            "url": snapshot.url,
            "title": snapshot.title,
            "timestamp": snapshot.timestamp.isoformat(),
            "checksum": snapshot.checksum,
            "size_bytes": snapshot.size_bytes,
            "metadata": snapshot.metadata,
        }
        meta_path.write_text(json.dumps(meta, indent=2), encoding='utf-8')
    
    def compare(
        self,
        snap1: DOMSnapshot,
        snap2: DOMSnapshot,
        context_lines: int = 3
    ) -> DOMComparison:
        """
        Compare deux snapshots DOM.
        
        Args:
            snap1: Premier snapshot (avant)
            snap2: Second snapshot (après)
            context_lines: Lignes de contexte dans le diff
            
        Returns:
            Résultat de la comparaison
        """
        # Quick check for identical
        if snap1.checksum == snap2.checksum:
            return DOMComparison(
                are_identical=True,
                similarity_ratio=1.0,
                added_elements=[],
                removed_elements=[],
                modified_elements=[],
                diff_text="",
                summary="Snapshots are identical"
            )
        
        # Compute similarity ratio
        matcher = SequenceMatcher(None, snap1.html, snap2.html)
        similarity = matcher.ratio()
        
        # Generate unified diff
        lines1 = snap1.html.splitlines(keepends=True)
        lines2 = snap2.html.splitlines(keepends=True)
        
        diff_lines = list(unified_diff(
            lines1, lines2,
            fromfile=f"snapshot1 ({snap1.timestamp})",
            tofile=f"snapshot2 ({snap2.timestamp})",
            n=context_lines
        ))
        diff_text = ''.join(diff_lines)
        
        # Extract element changes (simplified)
        added, removed, modified = self._analyze_element_changes(snap1.html, snap2.html)
        
        # Generate summary
        summary = self._generate_comparison_summary(
            similarity, len(added), len(removed), len(modified)
        )
        
        return DOMComparison(
            are_identical=False,
            similarity_ratio=round(similarity, 4),
            added_elements=added[:50],  # Limit for large DOMs
            removed_elements=removed[:50],
            modified_elements=modified[:50],
            diff_text=diff_text[:10000],  # Limit diff size
            summary=summary
        )
    
    def _analyze_element_changes(
        self,
        html1: str,
        html2: str
    ) -> Tuple[List[str], List[str], List[str]]:
        """Analyse les changements d'éléments entre deux HTML."""
        # Extract all elements with id or data-* attributes
        id_pattern = re.compile(r'<(\w+)[^>]*(?:id=["\']([^"\']+)["\'])[^>]*>', re.IGNORECASE)
        
        elements1 = set(id_pattern.findall(html1))
        elements2 = set(id_pattern.findall(html2))
        
        added = [f"{tag}#{eid}" for tag, eid in elements2 - elements1 if eid]
        removed = [f"{tag}#{eid}" for tag, eid in elements1 - elements2 if eid]
        
        # For modified, check elements present in both but with different content
        common_ids = {eid for _, eid in elements1} & {eid for _, eid in elements2}
        modified = []
        
        for eid in common_ids:
            if not eid:
                continue
            # Simple check: look for the id in both and compare surrounding content
            pattern = re.compile(rf'id=["\']({re.escape(eid)})["\'][^>]*>([^<]*)<', re.IGNORECASE)
            match1 = pattern.search(html1)
            match2 = pattern.search(html2)
            if match1 and match2 and match1.group(2) != match2.group(2):
                modified.append(f"#{eid}")
        
        return added, removed, modified
    
    def _generate_comparison_summary(
        self,
        similarity: float,
        added_count: int,
        removed_count: int,
        modified_count: int
    ) -> str:
        """Génère un résumé de la comparaison."""
        parts = [f"Similarity: {similarity:.1%}"]
        
        if added_count:
            parts.append(f"{added_count} elements added")
        if removed_count:
            parts.append(f"{removed_count} elements removed")
        if modified_count:
            parts.append(f"{modified_count} elements modified")
        
        if similarity > 0.95:
            parts.insert(0, "Minor changes:")
        elif similarity > 0.7:
            parts.insert(0, "Moderate changes:")
        else:
            parts.insert(0, "Significant changes:")
        
        return " | ".join(parts)
    
    def extract_forms(self, snapshot: DOMSnapshot) -> List[FormInfo]:
        """
        Extrait tous les formulaires d'un snapshot.
        
        Args:
            snapshot: Le snapshot à analyser
            
        Returns:
            Liste des formulaires trouvés
        """
        parser = HTMLElementExtractor()
        try:
            parser.feed(snapshot.html)
        except Exception as e:
            logger.error(f"Error: {e}", exc_info=True)
        forms = []
        for form_data in parser.forms:
            fields = []
            for f in form_data['fields']:
                fields.append(FormField(
                    name=f.get('name', ''),
                    field_type=f.get('type', 'text'),
                    id=f.get('id'),
                    value=f.get('value'),
                    placeholder=f.get('placeholder'),
                    required=f.get('required', False),
                    disabled=f.get('disabled', False),
                    options=f.get('options', []),
                ))
            
            forms.append(FormInfo(
                id=form_data.get('id'),
                action=form_data.get('action'),
                method=form_data.get('method', 'GET'),
                fields=fields,
                submit_buttons=form_data.get('buttons', []),
            ))
        
        return forms
    
    def extract_errors(self, snapshot: DOMSnapshot) -> List[ErrorMessage]:
        """
        Extrait les messages d'erreur visibles dans le DOM.
        
        Args:
            snapshot: Le snapshot à analyser
            
        Returns:
            Liste des messages d'erreur trouvés
        """
        parser = HTMLElementExtractor()
        try:
            parser.feed(snapshot.html)
        except Exception as e:
            logger.error(f"Error: {e}", exc_info=True)
        errors = []
        for err_data in parser.errors:
            if not err_data.get('text'):
                continue
            
            # Determine severity
            classes = set(err_data.get('classes', []))
            if classes & {'warning', 'warn'}:
                severity = 'warning'
            elif classes & {'info', 'notice'}:
                severity = 'info'
            else:
                severity = 'error'
            
            errors.append(ErrorMessage(
                text=err_data['text'],
                element_type=err_data['tag'],
                css_classes=err_data.get('classes', []),
                severity=severity,
            ))
        
        return errors
    
    def extract_text_content(self, snapshot: DOMSnapshot) -> str:
        """
        Extrait le texte visible du DOM (sans HTML).
        
        Args:
            snapshot: Le snapshot
            
        Returns:
            Texte extrait
        """
        # Remove script and style content
        html = snapshot.html
        html = re.sub(r'<script[^>]*>.*?</script>', '', html, flags=re.DOTALL | re.IGNORECASE)
        html = re.sub(r'<style[^>]*>.*?</style>', '', html, flags=re.DOTALL | re.IGNORECASE)
        html = re.sub(r'<!--.*?-->', '', html, flags=re.DOTALL)
        
        # Remove all tags
        text = re.sub(r'<[^>]+>', ' ', html)
        
        # Clean up whitespace
        text = re.sub(r'\s+', ' ', text)
        text = text.strip()
        
        return text
    
    def find_elements_by_text(
        self,
        snapshot: DOMSnapshot,
        search_text: str,
        case_sensitive: bool = False
    ) -> List[Dict[str, Any]]:
        """
        Recherche des éléments contenant un texte spécifique.
        
        Args:
            snapshot: Le snapshot
            search_text: Texte à rechercher
            case_sensitive: Recherche sensible à la casse
            
        Returns:
            Liste des éléments trouvés avec leur contexte
        """
        html = snapshot.html
        flags = 0 if case_sensitive else re.IGNORECASE
        
        # Search pattern: element containing the text
        pattern = rf'<(\w+)[^>]*>([^<]*{re.escape(search_text)}[^<]*)</\1>'
        matches = re.finditer(pattern, html, flags)
        
        results = []
        for match in matches:
            tag = match.group(1)
            content = match.group(2).strip()
            
            results.append({
                "tag": tag,
                "text": content[:200],
                "position": match.start(),
            })
        
        return results
    
    async def capture_and_compare(
        self,
        page: Any,
        reference_name: str
    ) -> Optional[DOMComparison]:
        """
        Capture le DOM actuel et le compare avec un snapshot de référence.
        
        Args:
            page: Page Playwright
            reference_name: Nom du snapshot de référence
            
        Returns:
            Comparaison ou None si référence non trouvée
        """
        if reference_name not in self.snapshots:
            return None
        
        current = await self.capture(page, save=False)
        reference = self.snapshots[reference_name]
        
        return self.compare(reference, current)
    
    def load_snapshot(self, snapshot_id: str) -> Optional[DOMSnapshot]:
        """
        Charge un snapshot depuis le disque.
        
        Args:
            snapshot_id: Identifiant du snapshot
            
        Returns:
            Le snapshot ou None si non trouvé
        """
        html_path = self.output_dir / f"{snapshot_id}.html"
        meta_path = self.output_dir / f"{snapshot_id}.meta.json"
        
        if not html_path.exists():
            return None
        
        html = html_path.read_text(encoding='utf-8')
        
        # Load metadata if available
        meta = {}
        if meta_path.exists():
            meta = json.loads(meta_path.read_text(encoding='utf-8'))
        
        snapshot = DOMSnapshot(
            html=html,
            url=meta.get('url', ''),
            title=meta.get('title', ''),
            timestamp=datetime.fromisoformat(meta['timestamp']) if 'timestamp' in meta else datetime.now(),
            checksum=meta.get('checksum', self._compute_checksum(html)),
            metadata=meta.get('metadata', {}),
        )
        
        self.snapshots[snapshot_id] = snapshot
        return snapshot

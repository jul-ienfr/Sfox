
logger = logging.getLogger("addon-card-checker.screenshot_manager")
"""
Screenshot Manager - Gestion avancée des captures d'écran.

Fonctionnalités :
- Capture pleine page
- Capture d'éléments spécifiques
- Comparaison différentielle
- Génération de thumbnails
- Annotations
"""

import asyncio
import hashlib
import io
import os
from pathlib import Path
from typing import Optional, Dict, Any, Tuple, List, Union
from dataclasses import dataclass
from datetime import datetime

# Attempt to import PIL for image processing
try:
    from PIL import Image, ImageDraw, ImageFont, ImageChops, ImageFilter
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False

import logging


@dataclass
class ScreenshotInfo:
    """Informations sur une capture d'écran."""
    path: Path
    width: int
    height: int
    size_bytes: int
    timestamp: datetime
    checksum: str
    metadata: Dict[str, Any]


@dataclass
class DiffResult:
    """Résultat d'une comparaison de screenshots."""
    are_identical: bool
    diff_percentage: float
    diff_image_path: Optional[Path]
    changed_regions: List[Tuple[int, int, int, int]]  # (x, y, w, h)
    metadata: Dict[str, Any]


class ScreenshotManager:
    """
    Gestionnaire avancé de captures d'écran.
    
    Améliore les fonctionnalités de base avec :
    - Captures pleine page avec scroll
    - Capture d'éléments isolés
    - Comparaison visuelle
    - Thumbnails et annotations
    """
    
    def __init__(self, output_dir: Optional[str] = None, default_format: str = "png"):
        """
        Initialise le manager.
        
        Args:
            output_dir: Répertoire de sortie par défaut
            default_format: Format par défaut (png, jpeg, webp)
        """
        self.output_dir = Path(output_dir) if output_dir else Path.cwd() / "screenshots"
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.default_format = default_format
        self.screenshots: Dict[str, ScreenshotInfo] = {}
    
    def _get_unique_path(self, prefix: str = "screenshot") -> Path:
        """Génère un chemin unique pour une capture."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        return self.output_dir / f"{prefix}_{timestamp}.{self.default_format}"
    
    def _compute_checksum(self, data: bytes) -> str:
        """Calcule le checksum MD5 des données."""
        return hashlib.md5(data).hexdigest()
    
    async def capture_full_page(
        self,
        page: Any,
        output_path: Optional[str] = None,
        quality: int = 90
    ) -> ScreenshotInfo:
        """
        Capture une page complète avec scroll.
        
        Args:
            page: Page Playwright
            output_path: Chemin de sortie (optionnel)
            quality: Qualité JPEG/WebP (0-100)
            
        Returns:
            Informations sur la capture
        """
        path = Path(output_path) if output_path else self._get_unique_path("fullpage")
        path.parent.mkdir(parents=True, exist_ok=True)
        
        # Get page dimensions
        dimensions = await page.evaluate("""
            () => ({
                width: Math.max(
                    document.body.scrollWidth,
                    document.documentElement.scrollWidth
                ),
                height: Math.max(
                    document.body.scrollHeight,
                    document.documentElement.scrollHeight
                ),
                viewportHeight: window.innerHeight
            })
        """)
        
        # Capture full page screenshot
        screenshot_options = {
            "path": str(path),
            "full_page": True,
        }
        
        if self.default_format == "jpeg":
            screenshot_options["type"] = "jpeg"
            screenshot_options["quality"] = quality
        
        await page.screenshot(**screenshot_options)
        
        # Get file info
        stat = path.stat()
        data = path.read_bytes()
        
        # Get actual image dimensions
        width, height = dimensions["width"], dimensions["height"]
        if PIL_AVAILABLE:
            with Image.open(path) as img:
                width, height = img.size
        
        info = ScreenshotInfo(
            path=path,
            width=width,
            height=height,
            size_bytes=stat.st_size,
            timestamp=datetime.now(),
            checksum=self._compute_checksum(data),
            metadata={
                "type": "full_page",
                "format": self.default_format,
                "quality": quality,
            }
        )
        
        self.screenshots[str(path)] = info
        return info
    
    async def capture_element(
        self,
        page: Any,
        selector: str,
        output_path: Optional[str] = None,
        padding: int = 0
    ) -> Optional[ScreenshotInfo]:
        """
        Capture un élément spécifique de la page.
        
        Args:
            page: Page Playwright
            selector: Sélecteur CSS de l'élément
            output_path: Chemin de sortie (optionnel)
            padding: Padding autour de l'élément en pixels
            
        Returns:
            Informations sur la capture ou None si élément non trouvé
        """
        path = Path(output_path) if output_path else self._get_unique_path("element")
        path.parent.mkdir(parents=True, exist_ok=True)
        
        try:
            # Wait for element and get handle
            element = await page.wait_for_selector(selector, timeout=5000)
            if not element:
                return None
            
            # Get element bounding box
            box = await element.bounding_box()
            if not box:
                return None
            
            # Apply padding
            clip = {
                "x": max(0, box["x"] - padding),
                "y": max(0, box["y"] - padding),
                "width": box["width"] + padding * 2,
                "height": box["height"] + padding * 2,
            }
            
            # Capture with clip
            await page.screenshot(path=str(path), clip=clip)
            
            # Get file info
            stat = path.stat()
            data = path.read_bytes()
            
            info = ScreenshotInfo(
                path=path,
                width=int(clip["width"]),
                height=int(clip["height"]),
                size_bytes=stat.st_size,
                timestamp=datetime.now(),
                checksum=self._compute_checksum(data),
                metadata={
                    "type": "element",
                    "selector": selector,
                    "padding": padding,
                    "original_box": box,
                }
            )
            
            self.screenshots[str(path)] = info
            return info
            
        except Exception as e:
            return None
    
    def capture_diff(
        self,
        before: Union[str, Path],
        after: Union[str, Path],
        output_path: Optional[str] = None,
        threshold: int = 30
    ) -> DiffResult:
        """
        Compare deux screenshots et génère une image différentielle.
        
        Args:
            before: Chemin de l'image "avant"
            after: Chemin de l'image "après"
            output_path: Chemin pour l'image diff (optionnel)
            threshold: Seuil de différence (0-255)
            
        Returns:
            Résultat de la comparaison
        """
        before_path = Path(before)
        after_path = Path(after)
        diff_path = Path(output_path) if output_path else self._get_unique_path("diff")
        
        if not PIL_AVAILABLE:
            # Fallback: simple byte comparison
            before_data = before_path.read_bytes()
            after_data = after_path.read_bytes()
            
            are_identical = before_data == after_data
            return DiffResult(
                are_identical=are_identical,
                diff_percentage=0.0 if are_identical else 100.0,
                diff_image_path=None,
                changed_regions=[],
                metadata={"error": "PIL not available for visual diff"}
            )
        
        # Load images
        img1 = Image.open(before_path).convert("RGB")
        img2 = Image.open(after_path).convert("RGB")
        
        # Resize if different sizes
        if img1.size != img2.size:
            # Resize to larger dimensions
            max_w = max(img1.width, img2.width)
            max_h = max(img1.height, img2.height)
            img1 = img1.resize((max_w, max_h), Image.Resampling.LANCZOS)
            img2 = img2.resize((max_w, max_h), Image.Resampling.LANCZOS)
        
        # Compute difference
        diff = ImageChops.difference(img1, img2)
        
        # Calculate diff percentage
        diff_pixels = list(diff.getdata())
        total_diff = sum(
            1 for p in diff_pixels 
            if any(c > threshold for c in p)
        )
        diff_percentage = (total_diff / len(diff_pixels)) * 100
        
        are_identical = diff_percentage == 0
        
        # Create visual diff image
        if not are_identical:
            # Enhance diff visibility
            diff_enhanced = diff.point(lambda x: min(255, x * 3))
            
            # Create composite showing changes in red
            composite = img2.copy()
            mask = diff.convert("L").point(lambda x: 255 if x > threshold else 0)
            red_overlay = Image.new("RGB", img2.size, (255, 0, 0))
            composite = Image.composite(red_overlay, composite, mask)
            
            # Blend with original
            final_diff = Image.blend(img2, composite, 0.5)
            final_diff.save(diff_path)
        else:
            diff_path = None
        
        # Find changed regions (simplified bounding boxes)
        changed_regions = []
        if not are_identical:
            gray_diff = diff.convert("L").point(lambda x: 255 if x > threshold else 0)
            # Find bounding box of changes
            bbox = gray_diff.getbbox()
            if bbox:
                changed_regions.append(bbox)
        
        return DiffResult(
            are_identical=are_identical,
            diff_percentage=round(diff_percentage, 2),
            diff_image_path=diff_path,
            changed_regions=changed_regions,
            metadata={
                "before": str(before_path),
                "after": str(after_path),
                "threshold": threshold,
                "image_size": img1.size,
            }
        )
    
    def generate_thumbnail(
        self,
        image_path: Union[str, Path],
        size: int = 200,
        output_path: Optional[str] = None
    ) -> Optional[Path]:
        """
        Génère un thumbnail d'une image.
        
        Args:
            image_path: Chemin de l'image source
            size: Taille maximale (largeur ou hauteur)
            output_path: Chemin de sortie (optionnel)
            
        Returns:
            Chemin du thumbnail ou None si erreur
        """
        src_path = Path(image_path)
        thumb_path = Path(output_path) if output_path else src_path.with_stem(f"{src_path.stem}_thumb")
        
        if not PIL_AVAILABLE:
            return None
        
        try:
            with Image.open(src_path) as img:
                # Calculate new size maintaining aspect ratio
                ratio = min(size / img.width, size / img.height)
                new_size = (int(img.width * ratio), int(img.height * ratio))
                
                # Create thumbnail with high quality resampling
                thumb = img.resize(new_size, Image.Resampling.LANCZOS)
                thumb.save(thumb_path, optimize=True)
                
                return thumb_path
                
        except Exception as e:
            return None
    
    def add_annotation(
        self,
        image_path: Union[str, Path],
        text: str,
        position: Tuple[int, int],
        output_path: Optional[str] = None,
        font_size: int = 16,
        color: Tuple[int, int, int] = (255, 0, 0),
        background: Optional[Tuple[int, int, int, int]] = (0, 0, 0, 180)
    ) -> Optional[Path]:
        """
        Ajoute une annotation textuelle à une image.
        
        Args:
            image_path: Chemin de l'image source
            text: Texte de l'annotation
            position: Position (x, y) de l'annotation
            output_path: Chemin de sortie (optionnel)
            font_size: Taille de la police
            color: Couleur du texte RGB
            background: Couleur de fond RGBA (None = pas de fond)
            
        Returns:
            Chemin de l'image annotée ou None si erreur
        """
        src_path = Path(image_path)
        out_path = Path(output_path) if output_path else src_path.with_stem(f"{src_path.stem}_annotated")
        
        if not PIL_AVAILABLE:
            return None
        
        try:
            with Image.open(src_path) as img:
                img = img.convert("RGBA")
                draw = ImageDraw.Draw(img)
                
                # Try to use a system font, fall back to default
                try:
                    font = ImageFont.truetype("arial.ttf", font_size)
                except (OSError, IOError):
                    try:
                        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", font_size)
                    except (OSError, IOError):
                        font = ImageFont.load_default()
                
                # Get text bounding box
                bbox = draw.textbbox(position, text, font=font)
                padding = 4
                
                # Draw background if specified
                if background:
                    bg_box = (
                        bbox[0] - padding,
                        bbox[1] - padding,
                        bbox[2] + padding,
                        bbox[3] + padding
                    )
                    draw.rectangle(bg_box, fill=background)
                
                # Draw text
                draw.text(position, text, fill=color + (255,), font=font)
                
                # Save
                if out_path.suffix.lower() in ('.jpg', '.jpeg'):
                    img = img.convert("RGB")
                img.save(out_path)
                
                return out_path
                
        except Exception as e:
            return None
    
    def add_box_annotation(
        self,
        image_path: Union[str, Path],
        box: Tuple[int, int, int, int],
        label: Optional[str] = None,
        output_path: Optional[str] = None,
        color: Tuple[int, int, int] = (255, 0, 0),
        line_width: int = 2
    ) -> Optional[Path]:
        """
        Ajoute un rectangle d'annotation à une image.
        
        Args:
            image_path: Chemin de l'image source
            box: Rectangle (x1, y1, x2, y2)
            label: Étiquette optionnelle
            output_path: Chemin de sortie
            color: Couleur du rectangle
            line_width: Épaisseur du trait
            
        Returns:
            Chemin de l'image annotée
        """
        src_path = Path(image_path)
        out_path = Path(output_path) if output_path else src_path.with_stem(f"{src_path.stem}_boxed")
        
        if not PIL_AVAILABLE:
            return None
        
        try:
            with Image.open(src_path) as img:
                img = img.convert("RGBA")
                draw = ImageDraw.Draw(img)
                
                # Draw rectangle
                draw.rectangle(box, outline=color + (255,), width=line_width)
                
                # Add label if provided
                if label:
                    try:
                        font = ImageFont.truetype("arial.ttf", 12)
                    except (OSError, IOError):
                        font = ImageFont.load_default()
                    
                    label_pos = (box[0], box[1] - 16)
                    draw.text(label_pos, label, fill=color + (255,), font=font)
                
                if out_path.suffix.lower() in ('.jpg', '.jpeg'):
                    img = img.convert("RGB")
                img.save(out_path)
                
                return out_path
                
        except Exception:
            return None
    
    async def capture_and_compare(
        self,
        page: Any,
        reference_path: Union[str, Path],
        threshold: int = 30
    ) -> DiffResult:
        """
        Capture la page actuelle et compare avec une référence.
        
        Args:
            page: Page Playwright
            reference_path: Chemin de l'image de référence
            threshold: Seuil de différence
            
        Returns:
            Résultat de la comparaison
        """
        # Capture current state
        current = await self.capture_full_page(page)
        
        # Compare with reference
        return self.capture_diff(reference_path, current.path, threshold=threshold)
    
    def cleanup(self, older_than_hours: int = 24):
        """
        Nettoie les anciennes captures.
        
        Args:
            older_than_hours: Supprimer les fichiers plus vieux que X heures
        """
        cutoff = datetime.now().timestamp() - (older_than_hours * 3600)
        
        for path_str, info in list(self.screenshots.items()):
            if info.timestamp.timestamp() < cutoff:
                try:
                    info.path.unlink(missing_ok=True)
                    del self.screenshots[path_str]
                except Exception as e:
                    logger.error(f"Error: {e}", exc_info=True)

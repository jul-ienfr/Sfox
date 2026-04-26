import logging

logger = logging.getLogger("addon-card-checker.video_recorder")
"""
Video Recorder - Enregistrement vidéo des sessions browser.

Utilise Playwright's screencast ou ffmpeg pour l'enregistrement.
"""

import asyncio
import os
import time
import json
import tempfile
import shutil
from pathlib import Path
from typing import Optional, List, Dict, Any
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum


class RecordingState(Enum):
    """État de l'enregistrement."""
    IDLE = "idle"
    RECORDING = "recording"
    PAUSED = "paused"
    STOPPED = "stopped"


class VideoFormat(Enum):
    """Formats vidéo supportés."""
    WEBM = "webm"
    MP4 = "mp4"


@dataclass
class RecordingMarker:
    """Marqueur dans l'enregistrement."""
    label: str
    timestamp: float
    frame_number: Optional[int] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class RecordingConfig:
    """Configuration de l'enregistrement."""
    format: VideoFormat = VideoFormat.WEBM
    fps: int = 30
    quality: int = 80  # 0-100
    width: Optional[int] = None  # None = auto
    height: Optional[int] = None
    include_audio: bool = False
    scale_factor: float = 1.0


class VideoRecorder:
    """
    Enregistreur vidéo pour sessions browser.
    
    Supporte l'enregistrement via Playwright screencast avec
    conversion optionnelle en MP4 via ffmpeg.
    """
    
    def __init__(self, config: Optional[RecordingConfig] = None):
        """
        Initialise le recorder.
        
        Args:
            config: Configuration de l'enregistrement
        """
        self.config = config or RecordingConfig()
        self.state = RecordingState.IDLE
        self.markers: List[RecordingMarker] = []
        self.start_time: Optional[float] = None
        self.pause_time: Optional[float] = None
        self.total_pause_duration: float = 0.0
        
        self._page = None
        self._output_path: Optional[Path] = None
        self._temp_dir: Optional[Path] = None
        self._frames: List[bytes] = []
        self._frame_count: int = 0
        self._video_context = None
        self._recording_task: Optional[asyncio.Task] = None
        
        # Check ffmpeg availability
        self._ffmpeg_available = self._check_ffmpeg()
    
    def _check_ffmpeg(self) -> bool:
        """Vérifie si ffmpeg est disponible."""
        return shutil.which("ffmpeg") is not None
    
    @property
    def elapsed_time(self) -> float:
        """Temps écoulé depuis le début (excluant les pauses)."""
        if self.start_time is None:
            return 0.0
        
        if self.state == RecordingState.PAUSED and self.pause_time:
            return self.pause_time - self.start_time - self.total_pause_duration
        elif self.state == RecordingState.RECORDING:
            return time.time() - self.start_time - self.total_pause_duration
        else:
            return 0.0
    
    async def start_recording(self, page: Any, output_path: str) -> bool:
        """
        Démarre l'enregistrement vidéo.
        
        Args:
            page: Page Playwright à enregistrer
            output_path: Chemin du fichier de sortie
            
        Returns:
            True si démarré avec succès
        """
        if self.state == RecordingState.RECORDING:
            raise RuntimeError("Recording already in progress")
        
        self._page = page
        self._output_path = Path(output_path)
        self._output_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Determine output format from extension
        ext = self._output_path.suffix.lower()
        if ext == ".mp4":
            self.config.format = VideoFormat.MP4
        elif ext == ".webm":
            self.config.format = VideoFormat.WEBM
        
        # Create temp directory for frames
        self._temp_dir = Path(tempfile.mkdtemp(prefix="video_recording_"))
        
        # Reset state
        self.markers = []
        self._frames = []
        self._frame_count = 0
        self.total_pause_duration = 0.0
        self.start_time = time.time()
        self.state = RecordingState.RECORDING
        
        # Start frame capture loop
        self._recording_task = asyncio.create_task(self._capture_frames())
        
        return True
    
    async def _capture_frames(self):
        """Boucle de capture des frames."""
        frame_interval = 1.0 / self.config.fps
        
        while self.state in (RecordingState.RECORDING, RecordingState.PAUSED):
            if self.state == RecordingState.RECORDING and self._page:
                try:
                    # Capture screenshot as frame
                    frame_data = await self._page.screenshot(
                        type="png",
                        scale="css" if self.config.scale_factor == 1.0 else "device"
                    )
                    
                    # Save frame to temp file
                    frame_path = self._temp_dir / f"frame_{self._frame_count:08d}.png"
                    frame_path.write_bytes(frame_data)
                    self._frame_count += 1
                    
                except Exception as e:
                    logger.error(f"Error in exception handler: {e}", exc_info=True)
                    # Page might be closed or navigating
                    pass
            
            await asyncio.sleep(frame_interval)
    
    async def stop_recording(self) -> Optional[str]:
        """
        Arrête l'enregistrement et génère le fichier vidéo.
        
        Returns:
            Chemin du fichier vidéo généré ou None si erreur
        """
        if self.state not in (RecordingState.RECORDING, RecordingState.PAUSED):
            return None
        
        self.state = RecordingState.STOPPED
        
        # Wait for capture task to finish
        if self._recording_task:
            self._recording_task.cancel()
            try:
                await self._recording_task
            except asyncio.CancelledError:
                pass
        
        # Generate video from frames
        output_file = await self._generate_video()
        
        # Save markers metadata
        await self._save_markers()
        
        # Cleanup temp files
        if self._temp_dir and self._temp_dir.exists():
            shutil.rmtree(self._temp_dir, ignore_errors=True)
        
        return str(output_file) if output_file else None
    
    async def _generate_video(self) -> Optional[Path]:
        """Génère la vidéo à partir des frames capturées."""
        if not self._temp_dir or not self._output_path:
            return None
        
        if self._frame_count == 0:
            return None
        
        # Check if we can use ffmpeg
        if self._ffmpeg_available:
            return await self._generate_with_ffmpeg()
        else:
            # Fallback: create animated webp or keep frames
            return await self._generate_fallback()
    
    async def _generate_with_ffmpeg(self) -> Optional[Path]:
        """Génère la vidéo avec ffmpeg."""
        input_pattern = str(self._temp_dir / "frame_%08d.png")
        
        # Build ffmpeg command
        cmd = [
            "ffmpeg",
            "-y",  # Overwrite output
            "-framerate", str(self.config.fps),
            "-i", input_pattern,
        ]
        
        # Video codec based on format
        if self.config.format == VideoFormat.MP4:
            cmd.extend([
                "-c:v", "libx264",
                "-preset", "medium",
                "-crf", str(int(51 - (self.config.quality / 100) * 51)),
                "-pix_fmt", "yuv420p",
            ])
        else:  # WebM
            cmd.extend([
                "-c:v", "libvpx-vp9",
                "-crf", str(int(63 - (self.config.quality / 100) * 63)),
                "-b:v", "0",
            ])
        
        # Optional resize
        if self.config.width and self.config.height:
            cmd.extend(["-vf", f"scale={self.config.width}:{self.config.height}"])
        
        cmd.append(str(self._output_path))
        
        # Run ffmpeg
        process = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
        stdout, stderr = await process.communicate()
        
        if process.returncode == 0 and self._output_path.exists():
            return self._output_path
        
        return None
    
    async def _generate_fallback(self) -> Optional[Path]:
        """Génère une vidéo sans ffmpeg (archive de frames)."""
        # Create a ZIP archive of frames as fallback
        archive_path = self._output_path.with_suffix(".frames.zip")

        import zipfile
        with zipfile.ZipFile(archive_path, 'w', zipfile.ZIP_DEFLATED) as zf:
            for i in range(self._frame_count):
                frame_path = self._temp_dir / f"frame_{i:08d}.png"
                if frame_path.exists():
                    zf.write(frame_path, f"frame_{i:08d}.png")
            
            # Include metadata
            metadata = {
                "fps": self.config.fps,
                "frame_count": self._frame_count,
                "duration": self.elapsed_time,
                "markers": [
                    {
                        "label": m.label,
                        "timestamp": m.timestamp,
                        "frame": m.frame_number,
                    }
                    for m in self.markers
                ]
            }
            zf.writestr("metadata.json", json.dumps(metadata, indent=2))
        
        return archive_path
    
    async def _save_markers(self):
        """Sauvegarde les marqueurs dans un fichier JSON."""
        if not self._output_path:
            return
        
        markers_path = self._output_path.with_suffix(".markers.json")
        markers_data = {
            "recording": {
                "start_time": datetime.fromtimestamp(self.start_time).isoformat() if self.start_time else None,
                "duration": self.elapsed_time,
                "frame_count": self._frame_count,
                "fps": self.config.fps,
                "format": self.config.format.value,
            },
            "markers": [
                {
                    "label": m.label,
                    "timestamp": m.timestamp,
                    "frame_number": m.frame_number,
                    "metadata": m.metadata,
                }
                for m in self.markers
            ]
        }
        
        markers_path.write_text(json.dumps(markers_data, indent=2), encoding='utf-8')
    
    def pause(self) -> bool:
        """
        Met en pause l'enregistrement.
        
        Returns:
            True si mis en pause avec succès
        """
        if self.state != RecordingState.RECORDING:
            return False
        
        self.pause_time = time.time()
        self.state = RecordingState.PAUSED
        return True
    
    def resume(self) -> bool:
        """
        Reprend l'enregistrement après une pause.
        
        Returns:
            True si repris avec succès
        """
        if self.state != RecordingState.PAUSED:
            return False
        
        if self.pause_time:
            self.total_pause_duration += time.time() - self.pause_time
            self.pause_time = None
        
        self.state = RecordingState.RECORDING
        return True
    
    def add_marker(self, label: str, metadata: Optional[Dict[str, Any]] = None) -> RecordingMarker:
        """
        Ajoute un marqueur au moment actuel.
        
        Args:
            label: Libellé du marqueur
            metadata: Métadonnées additionnelles
            
        Returns:
            Le marqueur créé
        """
        marker = RecordingMarker(
            label=label,
            timestamp=self.elapsed_time,
            frame_number=self._frame_count,
            metadata=metadata or {}
        )
        self.markers.append(marker)
        return marker
    
    def get_markers(self) -> List[RecordingMarker]:
        """Retourne tous les marqueurs."""
        return self.markers.copy()
    
    async def capture_snapshot(self) -> Optional[bytes]:
        """
        Capture un snapshot instantané.
        
        Returns:
            Données PNG du snapshot
        """
        if self._page and self.state == RecordingState.RECORDING:
            return await self._page.screenshot(type="png")
        return None

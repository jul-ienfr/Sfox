"""
Compressed File Handler - Handle ZIP, GZ, and BZ2 compressed archives.
Extracts and processes card files from compressed archives safely.
"""

import os
import logging
import zipfile
import gzip
import bz2
import tarfile
from pathlib import Path
from typing import List, Iterator, Optional, Tuple, Dict, Any, Callable
from dataclasses import dataclass
from tempfile import TemporaryDirectory
import shutil

logger = logging.getLogger("addon-card-checker.compressed_handler")


@dataclass
class ExtractedFile:
    """Information about an extracted file."""
    path: str
    original_name: str
    size: int
    compressed_size: int = 0


@dataclass
class ArchiveInfo:
    """Information about a compressed archive."""
    path: str
    format: str
    total_files: int
    total_size: int
    compressed_size: int
    files: List[str]


class CompressedFileHandler:
    """
    Handler for compressed file archives.
    
    Features:
    - Supports ZIP, GZ, BZ2, TAR formats
    - Safe extraction with path traversal protection
    - Memory-efficient extraction
    - Format detection
    """

    # Maximum size for extracted files (50MB)
    MAX_EXTRACTED_SIZE = 50 * 1024 * 1024

    # Maximum size for archive itself (100MB)
    MAX_ARCHIVE_SIZE = 100 * 1024 * 1024

    # Allowed file extensions for extraction
    ALLOWED_EXTENSIONS = {
        '.txt', '.csv', '.json', '.xml', '.yaml', '.yml',
        '.xlsx', '.xls'
    }

    # Dangerous extensions to reject
    BLOCKED_EXTENSIONS = {
        '.exe', '.bat', '.cmd', '.sh', '.ps1', '.dll', '.so',
        '.dylib', '.app', '.deb', '.rpm', '.dmg', '.iso'
    }

    def __init__(
        self,
        max_extracted_size: int = MAX_EXTRACTED_SIZE,
        max_archive_size: int = MAX_ARCHIVE_SIZE,
        temp_dir: Optional[str] = None
    ):
        """
        Initialize CompressedFileHandler.
        
        Args:
            max_extracted_size: Maximum size of extracted files in bytes
            max_archive_size: Maximum archive size in bytes
            temp_dir: Temporary directory for extraction (uses system temp if None)
        """
        self.max_extracted_size = max_extracted_size
        self.max_archive_size = max_archive_size
        self.temp_dir = temp_dir

    def detect_format(self, file_path: str) -> Optional[str]:
        """
        Detect the compression format of a file.
        
        Args:
            file_path: Path to the file
            
        Returns:
            Format string ('zip', 'gz', 'bz2', 'tar', 'tar.gz', 'tar.bz2') or None
        """
        path = Path(file_path)
        ext = path.suffix.lower()
        name = path.name.lower()

        # Check by extension
        if ext == '.zip':
            return 'zip'
        elif ext == '.gz':
            if name.endswith('.tar.gz'):
                return 'tar.gz'
            return 'gz'
        elif ext == '.bz2':
            if name.endswith('.tar.bz2'):
                return 'tar.bz2'
            return 'bz2'
        elif ext in ['.tar', '.tgz']:
            return 'tar'

        # Try to detect by magic bytes
        try:
            with open(file_path, 'rb') as f:
                magic = f.read(10)
                
                if magic[:2] == b'PK\x03\x04':
                    return 'zip'
                elif magic[:2] == b'\x1f\x8b':
                    return 'gz'
                elif magic[:3] == b'BZh':
                    return 'bz2'
        except Exception as e:
            logger.error(f"Error: {e}", exc_info=True)
        return None

    def is_compressed(self, file_path: str) -> bool:
        """
        Check if a file is compressed.
        
        Args:
            file_path: Path to the file
            
        Returns:
            True if file appears to be compressed
        """
        return self.detect_format(file_path) is not None

    def validate_archive(self, file_path: str) -> Tuple[bool, Optional[str]]:
        """
        Validate an archive file.
        
        Args:
            file_path: Path to the archive
            
        Returns:
            Tuple of (is_valid, error_message)
        """
        path = Path(file_path)

        if not path.exists():
            return False, f"File not found: {file_path}"

        file_size = path.stat().st_size
        if file_size > self.max_archive_size:
            return False, f"Archive too large: {file_size / 1024 / 1024:.1f}MB"

        format_type = self.detect_format(file_path)
        if not format_type:
            return False, "Not a recognized compressed format"

        return True, None

    def list_contents(self, file_path: str) -> ArchiveInfo:
        """
        List contents of an archive without extracting.
        
        Args:
            file_path: Path to the archive
            
        Returns:
            ArchiveInfo with file list and metadata
        """
        format_type = self.detect_format(file_path)
        if not format_type:
            raise ValueError(f"Not a compressed file: {file_path}")

        files = []
        total_size = 0

        if format_type == 'zip':
            files, total_size = self._list_zip_contents(file_path)
        elif format_type in ['gz', 'bz2']:
            # Single file archives
            files, total_size = self._list_single_contents(file_path)
        elif format_type in ['tar', 'tar.gz', 'tar.bz2']:
            files, total_size = self._list_tar_contents(file_path)

        path = Path(file_path)
        return ArchiveInfo(
            path=file_path,
            format=format_type,
            total_files=len(files),
            total_size=total_size,
            compressed_size=path.stat().st_size,
            files=files
        )

    def extract_all(
        self,
        file_path: str,
        extract_to: Optional[str] = None,
        progress_callback: Optional[Callable[[int, int], None]] = None
    ) -> List[ExtractedFile]:
        """
        Extract all files from an archive.
        
        Args:
            file_path: Path to the archive
            extract_to: Directory to extract to (uses temp dir if None)
            progress_callback: Optional callback(current, total) for progress
            
        Returns:
            List of ExtractedFile objects
            
        Raises:
            ValueError: If archive is invalid or extraction fails
        """
        is_valid, error = self.validate_archive(file_path)
        if not is_valid:
            raise ValueError(error)

        format_type = self.detect_format(file_path)
        
        # Use temp directory if none provided
        if extract_to is None:
            temp = TemporaryDirectory(prefix='card_extract_')
            extract_to = temp.name
        else:
            temp = None
            os.makedirs(extract_to, exist_ok=True)

        try:
            if format_type == 'zip':
                extracted = self._extract_zip(file_path, extract_to, progress_callback)
            elif format_type == 'gz':
                extracted = self._extract_gz(file_path, extract_to)
            elif format_type == 'bz2':
                extracted = self._extract_bz2(file_path, extract_to)
            elif format_type in ['tar', 'tar.gz', 'tar.bz2']:
                extracted = self._extract_tar(file_path, extract_to, progress_callback)
            else:
                raise ValueError(f"Unsupported format: {format_type}")

            return extracted

        except Exception as e:
            logger.error(f"Error extracting {file_path}: {e}")
            if temp:
                temp.cleanup()
            raise

    def extract_and_detect(
        self,
        file_path: str,
        format_detector,
        extract_to: Optional[str] = None
    ) -> List[Tuple[str, Any]]:
        """
        Extract files and detect their formats.
        
        Args:
            file_path: Path to the archive
            format_detector: FormatDetector instance
            extract_to: Directory to extract to
            
        Returns:
            List of tuples (extracted_path, FormatDetectionResult)
        """
        extracted = self.extract_all(file_path, extract_to)
        results = []

        for file_info in extracted:
            # Only process allowed file types
            if Path(file_info.original_name).suffix.lower() in self.ALLOWED_EXTENSIONS:
                try:
                    detection = format_detector.detect_format(file_info.path)
                    results.append((file_info.path, detection))
                except Exception as e:
                    logger.warning(f"Detection failed for {file_info.path}: {e}")

        return results

    def extract_single(
        self,
        file_path: str,
        file_name: str,
        extract_to: Optional[str] = None
    ) -> ExtractedFile:
        """
        Extract a single file from an archive.
        
        Args:
            file_path: Path to the archive
            file_name: Name of file to extract
            extract_to: Directory to extract to
            
        Returns:
            ExtractedFile object
        """
        format_type = self.detect_format(file_path)
        
        if extract_to is None:
            temp = TemporaryDirectory(prefix='card_extract_')
            extract_to = temp.name
            cleanup = True
        else:
            os.makedirs(extract_to, exist_ok=True)
            cleanup = False

        try:
            if format_type == 'zip':
                result = self._extract_single_zip(file_path, file_name, extract_to)
            else:
                # For other formats, extract all and return the requested file
                extracted = self.extract_all(file_path, extract_to)
                for ext in extracted:
                    if Path(ext.original_name).name == file_name:
                        return ext
                raise ValueError(f"File not found in archive: {file_name}")

            return result

        finally:
            if cleanup:
                shutil.rmtree(extract_to, ignore_errors=True)

    def _extract_zip(
        self,
        file_path: str,
        extract_to: str,
        progress_callback: Optional[Callable[[int, int], None]] = None
    ) -> List[ExtractedFile]:
        """Extract ZIP archive."""
        extracted = []
        
        with zipfile.ZipFile(file_path, 'r') as zf:
            # Validate contents
            for info in zf.infolist():
                # Check for path traversal
                if self._is_path_traversal(info.filename):
                    raise ValueError(f"Path traversal detected: {info.filename}")
                
                # Check file size
                if info.file_size > self.max_extracted_size:
                    raise ValueError(
                        f"File too large: {info.filename} ({info.file_size} bytes)"
                    )

            # Extract files
            total = len(zf.infolist())
            for i, info in enumerate(zf.infolist()):
                if info.is_dir():
                    continue
                
                # Skip blocked extensions
                ext = Path(info.filename).suffix.lower()
                if ext in self.BLOCKED_EXTENSIONS:
                    logger.warning(f"Skipping blocked file: {info.filename}")
                    continue
                
                # Extract
                target_path = zf.extract(info, extract_to)
                
                extracted.append(ExtractedFile(
                    path=target_path,
                    original_name=info.filename,
                    size=info.file_size,
                    compressed_size=info.compress_size
                ))

                if progress_callback:
                    progress_callback(i + 1, total)

        return extracted

    def _extract_single_zip(
        self,
        file_path: str,
        file_name: str,
        extract_to: str
    ) -> ExtractedFile:
        """Extract a single file from ZIP archive."""
        with zipfile.ZipFile(file_path, 'r') as zf:
            # Find the file
            for info in zf.infolist():
                if info.filename == file_name or Path(info.filename).name == file_name:
                    # Check for path traversal
                    if self._is_path_traversal(info.filename):
                        raise ValueError(f"Path traversal detected: {info.filename}")
                    
                    # Extract
                    target_path = zf.extract(info, extract_to)
                    return ExtractedFile(
                        path=target_path,
                        original_name=info.filename,
                        size=info.file_size,
                        compressed_size=info.compress_size
                    )
            
            raise ValueError(f"File not found in archive: {file_name}")

    def _extract_gz(self, file_path: str, extract_to: str) -> List[ExtractedFile]:
        """Extract GZ archive (single file)."""
        output_name = Path(file_path).stem
        output_path = os.path.join(extract_to, output_name)
        
        with gzip.open(file_path, 'rb') as gz_file:
            with open(output_path, 'wb') as out_file:
                # Read and write in chunks
                while True:
                    chunk = gz_file.read(8192)
                    if not chunk:
                        break
                    out_file.write(chunk)
        
        return [ExtractedFile(
            path=output_path,
            original_name=output_name,
            size=Path(output_path).stat().st_size,
            compressed_size=Path(file_path).stat().st_size
        )]

    def _extract_bz2(self, file_path: str, extract_to: str) -> List[ExtractedFile]:
        """Extract BZ2 archive (single file)."""
        output_name = Path(file_path).stem
        output_path = os.path.join(extract_to, output_name)
        
        with bz2.open(file_path, 'rb') as bz2_file:
            with open(output_path, 'wb') as out_file:
                while True:
                    chunk = bz2_file.read(8192)
                    if not chunk:
                        break
                    out_file.write(chunk)
        
        return [ExtractedFile(
            path=output_path,
            original_name=output_name,
            size=Path(output_path).stat().st_size,
            compressed_size=Path(file_path).stat().st_size
        )]

    def _extract_tar(
        self,
        file_path: str,
        extract_to: str,
        progress_callback: Optional[Callable[[int, int], None]] = None
    ) -> List[ExtractedFile]:
        """Extract TAR archive (including tar.gz, tar.bz2)."""
        extracted = []
        
        mode = 'r'
        if file_path.endswith('.gz'):
            mode = 'r:gz'
        elif file_path.endswith('.bz2'):
            mode = 'r:bz2'
        
        with tarfile.open(file_path, mode) as tf:
            # Get list of members
            members = [m for m in tf.getmembers() if m.isfile()]
            total = len(members)
            
            for i, member in enumerate(members):
                # Check for path traversal
                if self._is_path_traversal(member.name):
                    raise ValueError(f"Path traversal detected: {member.name}")
                
                # Check file size
                if member.size > self.max_extracted_size:
                    raise ValueError(
                        f"File too large: {member.name} ({member.size} bytes)"
                    )
                
                # Skip blocked extensions
                ext = Path(member.name).suffix.lower()
                if ext in self.BLOCKED_EXTENSIONS:
                    logger.warning(f"Skipping blocked file: {member.name}")
                    continue
                
                # Extract
                target_path = tf.extract(member, extract_to)
                
                extracted.append(ExtractedFile(
                    path=target_path,
                    original_name=member.name,
                    size=member.size
                ))

                if progress_callback:
                    progress_callback(i + 1, total)

        return extracted

    def _list_zip_contents(self, file_path: str) -> Tuple[List[str], int]:
        """List contents of ZIP archive."""
        files = []
        total_size = 0
        
        with zipfile.ZipFile(file_path, 'r') as zf:
            for info in zf.infolist():
                if not info.is_dir():
                    files.append(info.filename)
                    total_size += info.file_size
        
        return files, total_size

    def _list_single_contents(self, file_path: str) -> Tuple[List[str], int]:
        """List contents of single-file archive (GZ/BZ2)."""
        name = Path(file_path).stem
        size = Path(file_path).stat().st_size  # Approximate
        return [name], size

    def _list_tar_contents(self, file_path: str) -> Tuple[List[str], int]:
        """List contents of TAR archive."""
        files = []
        total_size = 0
        
        mode = 'r'
        if file_path.endswith('.gz'):
            mode = 'r:gz'
        elif file_path.endswith('.bz2'):
            mode = 'r:bz2'
        
        with tarfile.open(file_path, mode) as tf:
            for member in tf.getmembers():
                if member.isfile():
                    files.append(member.name)
                    total_size += member.size
        
        return files, total_size

    def _is_path_traversal(self, filename: str) -> bool:
        """
        Check for path traversal attempts in archive filenames.
        
        Args:
            filename: Filename from archive
            
        Returns:
            True if path traversal detected
        """
        # Check for .. in path
        if '..' in filename.replace('\\', '/'):
            return True
        
        # Check for absolute paths
        if filename.startswith('/') or filename.startswith('\\'):
            return True
        
        # Check for drive letters (Windows)
        if len(filename) >= 2 and filename[1] == ':':
            return True
        
        return False


# Convenience functions
def is_compressed_file(file_path: str) -> bool:
    """Check if a file is compressed."""
    handler = CompressedFileHandler()
    return handler.is_compressed(file_path)


def extract_archive(
    file_path: str,
    extract_to: Optional[str] = None
) -> List[ExtractedFile]:
    """
    Convenience function to extract an archive.
    
    Args:
        file_path: Path to the archive
        extract_to: Directory to extract to
        
    Returns:
        List of extracted files
    """
    handler = CompressedFileHandler()
    return handler.extract_all(file_path, extract_to)


def list_archive_contents(file_path: str) -> ArchiveInfo:
    """
    Convenience function to list archive contents.
    
    Args:
        file_path: Path to the archive
        
    Returns:
        ArchiveInfo object
    """
    handler = CompressedFileHandler()
    return handler.list_contents(file_path)


def extract_and_detect_cards(
    file_path: str,
    format_detector,
    extract_to: Optional[str] = None
) -> List[Tuple[str, Any]]:
    """
    Extract archive and detect card file formats.
    
    Args:
        file_path: Path to the archive
        format_detector: FormatDetector instance
        extract_to: Directory to extract to
        
    Returns:
        List of (path, FormatDetectionResult) tuples
    """
    handler = CompressedFileHandler()
    return handler.extract_and_detect(file_path, format_detector, extract_to)

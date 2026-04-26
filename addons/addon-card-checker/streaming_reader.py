"""
Streaming File Reader - Memory-efficient file reading for large imports.
Reads files in chunks and provides streaming line access.
"""

import logging
from pathlib import Path
from typing import Iterator, Optional, Tuple
from contextlib import contextmanager

logger = logging.getLogger("addon-card-checker.streaming_reader")


class StreamingFileReader:
    """
    Memory-efficient file reader for large imports.
    
    Features:
    - Reads files in 8KB chunks
    - Supports multiple encodings with fallbacks
    - Streams lines to avoid loading entire file into memory
    - Tracks read position and bytes processed
    """

    DEFAULT_CHUNK_SIZE = 8192  # 8KB
    MAX_FILE_SIZE = 100 * 1024 * 1024  # 100MB
    MAX_LINE_LENGTH = 10 * 1024  # 10KB max per line
    
    ENCODING_FALLBACKS = ['utf-8', 'latin-1', 'cp1252', 'iso-8859-1']

    def __init__(
        self,
        chunk_size: int = DEFAULT_CHUNK_SIZE,
        max_file_size: int = MAX_FILE_SIZE,
        max_line_length: int = MAX_LINE_LENGTH
    ):
        """
        Initialize StreamingFileReader.
        
        Args:
            chunk_size: Size of read chunks in bytes
            max_file_size: Maximum file size to process in bytes
            max_line_length: Maximum line length in bytes
        """
        self.chunk_size = chunk_size
        self.max_file_size = max_file_size
        self.max_line_length = max_line_length
        self.bytes_read = 0
        self.lines_read = 0

    def validate_file(self, file_path: str) -> Tuple[bool, Optional[str]]:
        """
        Validate file before processing.
        
        Args:
            file_path: Path to the file
            
        Returns:
            Tuple of (is_valid, error_message)
        """
        path = Path(file_path)
        
        if not path.exists():
            return False, f"File not found: {file_path}"
        
        if not path.is_file():
            return False, f"Not a file: {file_path}"
        
        file_size = path.stat().st_size
        if file_size > self.max_file_size:
            return False, f"File too large: {file_size / 1024 / 1024:.1f}MB (max: {self.max_file_size / 1024 / 1024:.1f}MB)"
        
        if file_size == 0:
            return False, "File is empty"
        
        return True, None

    def detect_encoding(self, file_path: str) -> str:
        """
        Detect file encoding with fallbacks.
        
        Args:
            file_path: Path to the file
            
        Returns:
            Detected encoding string
        """
        # Try chardet first
        try:
            import chardet
            with open(file_path, 'rb') as f:
                raw_data = f.read(4096)
                result = chardet.detect(raw_data)
                if result and result.get('encoding'):
                    encoding = result['encoding']
                    # Verify by actually reading
                    try:
                        with open(file_path, 'r', encoding=encoding) as f:
                            f.read(1024)
                        return encoding
                    except (UnicodeDecodeError, UnicodeError):
                        pass
        except (ImportError, ModuleNotFoundError) as e:
            logger.warning(f"Module import failed: {e}")
        except Exception as e:
            logger.debug(f"chardet detection failed: {e}")
        
        # Fallback: try encodings
        for enc in self.ENCODING_FALLBACKS:
            try:
                with open(file_path, 'r', encoding=enc) as f:
                    f.read(1024)
                return enc
            except (UnicodeDecodeError, UnicodeError):
                continue
        
        return 'utf-8'  # Last resort

    @contextmanager
    def open_streaming(
        self,
        file_path: str,
        encoding: Optional[str] = None
    ):
        """
        Context manager for streaming file access.
        
        Args:
            file_path: Path to the file
            encoding: File encoding (auto-detected if None)
            
        Yields:
            StreamingFileReader instance with lines() method
        """
        # Reset counters
        self.bytes_read = 0
        self.lines_read = 0
        
        # Validate file
        is_valid, error = self.validate_file(file_path)
        if not is_valid:
            raise ValueError(error)
        
        # Detect encoding if not provided
        if encoding is None:
            encoding = self.detect_encoding(file_path)
        
        file_handle = None
        try:
            file_handle = open(file_path, 'r', encoding=encoding, errors='replace')
            yield self
        finally:
            if file_handle:
                file_handle.close()

    def read_lines_streaming(
        self,
        file_path: str,
        encoding: Optional[str] = None,
        skip_empty: bool = True,
        strip_comments: bool = True,
        comment_char: str = '#'
    ) -> Iterator[str]:
        """
        Generator that yields lines from file one at a time.
        
        Args:
            file_path: Path to the file
            encoding: File encoding (auto-detected if None)
            skip_empty: Skip empty lines
            strip_comments: Skip comment lines
            comment_char: Character that starts a comment
            
        Yields:
            Lines from the file (without newlines)
        """
        # Validate file
        is_valid, error = self.validate_file(file_path)
        if not is_valid:
            raise ValueError(error)
        
        # Detect encoding if not provided
        if encoding is None:
            encoding = self.detect_encoding(file_path)
        
        with open(file_path, 'r', encoding=encoding, errors='replace') as f:
            for line in f:
                self.bytes_read += len(line.encode(encoding))
                self.lines_read += 1
                
                line = line.rstrip('\n\r')
                
                # Skip empty lines
                if skip_empty and not line.strip():
                    continue
                
                # Skip comments
                if strip_comments and line.strip().startswith(comment_char):
                    continue
                
                yield line

    def read_lines_batched(
        self,
        file_path: str,
        batch_size: int = 1000,
        encoding: Optional[str] = None
    ) -> Iterator[list[str]]:
        """
        Generator that yields batches of lines from file.
        
        Args:
            file_path: Path to the file
            batch_size: Number of lines per batch
            encoding: File encoding (auto-detected if None)
            
        Yields:
            Lists of lines (batches)
        """
        batch = []
        
        for line in self.read_lines_streaming(file_path, encoding):
            batch.append(line)
            
            if len(batch) >= batch_size:
                yield batch
                batch = []
        
        # Yield remaining lines
        if batch:
            yield batch

    def count_lines(self, file_path: str, encoding: Optional[str] = None) -> int:
        """
        Count total lines in file efficiently.
        
        Args:
            file_path: Path to the file
            encoding: File encoding (auto-detected if None)
            
        Returns:
            Number of lines in file
        """
        count = 0
        for _ in self.read_lines_streaming(file_path, encoding):
            count += 1
        return count

    def read_sample(
        self,
        file_path: str,
        num_lines: int = 100,
        encoding: Optional[str] = None
    ) -> list[str]:
        """
        Read a sample of lines from the beginning of the file.
        
        Args:
            file_path: Path to the file
            num_lines: Number of lines to read
            encoding: File encoding (auto-detected if None)
            
        Returns:
            List of sample lines
        """
        sample = []
        for i, line in enumerate(self.read_lines_streaming(file_path, encoding)):
            if i >= num_lines:
                break
            sample.append(line)
        return sample

    def get_progress(self) -> dict:
        """
        Get current progress statistics.
        
        Returns:
            Dictionary with bytes_read and lines_read
        """
        return {
            'bytes_read': self.bytes_read,
            'lines_read': self.lines_read,
            'bytes_mb': self.bytes_read / 1024 / 1024,
        }

    def reset_progress(self):
        """Reset progress counters."""
        self.bytes_read = 0
        self.lines_read = 0


class ChunkedFileReader:
    """
    Low-level chunked file reader for binary data.
    Useful for compressed file handling.
    """

    def __init__(self, chunk_size: int = 8192):
        """
        Initialize ChunkedFileReader.
        
        Args:
            chunk_size: Size of read chunks in bytes
        """
        self.chunk_size = chunk_size

    def read_chunks(self, file_path: str) -> Iterator[bytes]:
        """
        Generator that yields file chunks.
        
        Args:
            file_path: Path to the file
            
        Yields:
            Chunks of bytes
        """
        path = Path(file_path)
        
        if not path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")
        
        with open(file_path, 'rb') as f:
            while True:
                chunk = f.read(self.chunk_size)
                if not chunk:
                    break
                yield chunk

    def read_all(self, file_path: str, max_size: int = 50 * 1024 * 1024) -> bytes:
        """
        Read entire file into memory (with size limit).
        
        Args:
            file_path: Path to the file
            max_size: Maximum file size in bytes
            
        Returns:
            File content as bytes
        """
        path = Path(file_path)
        
        file_size = path.stat().st_size
        if file_size > max_size:
            raise ValueError(f"File too large: {file_size} bytes (max: {max_size})")
        
        with open(file_path, 'rb') as f:
            return f.read()


# Convenience functions
def read_streaming_lines(
    file_path: str,
    encoding: Optional[str] = None,
    skip_empty: bool = True,
    skip_comments: bool = True
) -> Iterator[str]:
    """
    Convenience function for streaming line reads.
    
    Args:
        file_path: Path to the file
        encoding: File encoding (auto-detected if None)
        skip_empty: Skip empty lines
        skip_comments: Skip comment lines
        
    Yields:
        Lines from the file
    """
    reader = StreamingFileReader()
    yield from reader.read_lines_streaming(
        file_path,
        encoding=encoding,
        skip_empty=skip_empty,
        strip_comments=skip_comments
    )


def count_file_lines(file_path: str) -> int:
    """
    Convenience function for counting file lines.
    
    Args:
        file_path: Path to the file
        
    Returns:
        Number of lines in file
    """
    reader = StreamingFileReader()
    return reader.count_lines(file_path)


def read_file_sample(file_path: str, num_lines: int = 100) -> list[str]:
    """
    Convenience function for reading a file sample.
    
    Args:
        file_path: Path to the file
        num_lines: Number of lines to read
        
    Returns:
        List of sample lines
    """
    reader = StreamingFileReader()
    return reader.read_sample(file_path, num_lines)

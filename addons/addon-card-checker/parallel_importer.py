"""
Parallel Importer - Multi-threaded card import for large files.
Processes cards in parallel chunks for improved performance.
"""

import logging
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import List, Dict, Any, Optional, Callable, Tuple
from dataclasses import dataclass, field
from pathlib import Path
from datetime import datetime

logger = logging.getLogger("addon-card-checker.parallel_importer")


@dataclass
class ImportResult:
    """Result of a card import operation."""
    imported: int = 0
    skipped: int = 0
    failed: int = 0
    errors: List[str] = field(default_factory=list)
    duration_ms: int = 0
    cards: List[Dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'imported': self.imported,
            'skipped': self.skipped,
            'failed': self.failed,
            'errors': self.errors,
            'duration_ms': self.duration_ms,
            'total': self.imported + self.skipped + self.failed
        }

    def merge(self, other: 'ImportResult') -> 'ImportResult':
        """Merge another ImportResult into this one."""
        self.imported += other.imported
        self.skipped += other.skipped
        self.failed += other.failed
        self.errors.extend(other.errors)
        self.cards.extend(other.cards)
        self.duration_ms += other.duration_ms
        return self


@dataclass
class ImportChunk:
    """A chunk of cards to import."""
    cards: List[Dict[str, Any]]
    chunk_id: int
    total_chunks: int


class ParallelImporter:
    """
    Parallel card importer using ThreadPoolExecutor.
    
    Features:
    - Configurable worker threads (default: 4)
    - Processes cards in chunks (default: 500)
    - Aggregates results from all workers
    - Progress tracking via callbacks
    - Error handling per chunk
    """

    DEFAULT_WORKERS = 4
    DEFAULT_CHUNK_SIZE = 500
    MAX_WORKERS = 16
    MIN_CHUNK_SIZE = 50
    MAX_CHUNK_SIZE = 5000

    def __init__(
        self,
        workers: int = DEFAULT_WORKERS,
        chunk_size: int = DEFAULT_CHUNK_SIZE,
        progress_callback: Optional[Callable[[int, int], None]] = None
    ):
        """
        Initialize ParallelImporter.
        
        Args:
            workers: Number of worker threads (1-16)
            chunk_size: Cards per chunk (50-5000)
            progress_callback: Optional callback(current, total) for progress updates
        """
        self.workers = max(1, min(workers, self.MAX_WORKERS))
        self.chunk_size = max(self.MIN_CHUNK_SIZE, min(chunk_size, self.MAX_CHUNK_SIZE))
        self.progress_callback = progress_callback

    def import_cards(
        self,
        cards: List[Dict[str, Any]],
        import_func: Callable[[List[Dict[str, Any]]], ImportResult],
        card_manager: Optional[Any] = None
    ) -> ImportResult:
        """
        Import cards in parallel chunks.
        
        Args:
            cards: List of card dictionaries to import
            import_func: Function that processes a chunk and returns ImportResult
            card_manager: Optional CardManager instance for deduplication
            
        Returns:
            Aggregated ImportResult
        """
        if not cards:
            return ImportResult()

        start_time = datetime.now()
        total_cards = len(cards)

        # Split cards into chunks
        chunks = self._create_chunks(cards, total_cards)

        # Process chunks in parallel
        results = self._process_chunks(chunks, import_func, card_manager)

        # Aggregate results
        final_result = self._aggregate_results(results)
        
        end_time = datetime.now()
        final_result.duration_ms = int((end_time - start_time).total_seconds() * 1000)

        logger.info(
            f"Parallel import completed: {final_result.imported} imported, "
            f"{final_result.skipped} skipped, {final_result.failed} failed "
            f"in {final_result.duration_ms}ms"
        )

        return final_result

    def import_from_file(
        self,
        file_path: str,
        parse_func: Callable[[str], Tuple[List[Dict[str, Any]], Dict[str, Any]]],
        import_func: Callable[[List[Dict[str, Any]]], ImportResult],
        card_manager: Optional[Any] = None
    ) -> ImportResult:
        """
        Import cards from file in parallel.
        
        Args:
            file_path: Path to the file to import
            parse_func: Function that parses file and returns (cards, metadata)
            import_func: Function that processes a chunk and returns ImportResult
            card_manager: Optional CardManager instance
            
        Returns:
            Aggregated ImportResult
        """
        start_time = datetime.now()

        # Parse file
        try:
            cards, metadata = parse_func(file_path)
        except Exception as e:
            logger.error(f"Error parsing file {file_path}: {e}")
            return ImportResult(
                failed=0,
                errors=[f"Parse error: {str(e)}"]
            )

        if not cards:
            return ImportResult(
                imported=0,
                errors=["No cards found in file"]
            )

        # Import cards in parallel
        result = self.import_cards(cards, import_func, card_manager)
        result.metadata = metadata

        return result

    def _create_chunks(self, cards: List[Dict[str, Any]], total: int) -> List[ImportChunk]:
        """Split cards into chunks."""
        chunks = []
        num_chunks = (total + self.chunk_size - 1) // self.chunk_size

        for i in range(num_chunks):
            start = i * self.chunk_size
            end = min(start + self.chunk_size, total)
            chunk_cards = cards[start:end]
            
            chunks.append(ImportChunk(
                cards=chunk_cards,
                chunk_id=i,
                total_chunks=num_chunks
            ))

        return chunks

    def _process_chunks(
        self,
        chunks: List[ImportChunk],
        import_func: Callable[[List[Dict[str, Any]]], ImportResult],
        card_manager: Optional[Any]
    ) -> List[ImportResult]:
        """Process chunks in parallel using ThreadPoolExecutor."""
        results = []
        processed = 0

        with ThreadPoolExecutor(max_workers=self.workers) as executor:
            # Submit all chunks
            future_to_chunk = {
                executor.submit(self._process_chunk, chunk, import_func, card_manager): chunk
                for chunk in chunks
            }

            # Collect results as they complete
            for future in as_completed(future_to_chunk):
                chunk = future_to_chunk[future]
                try:
                    result = future.result()
                    results.append(result)
                    processed += len(chunk.cards)

                    # Progress callback
                    if self.progress_callback:
                        total_cards = sum(len(c.cards) for c in chunks)
                        self.progress_callback(processed, total_cards)

                except Exception as e:
                    logger.error(f"Error processing chunk {chunk.chunk_id}: {e}")
                    results.append(ImportResult(
                        failed=len(chunk.cards),
                        errors=[f"Chunk {chunk.chunk_id} error: {str(e)}"]
                    ))

        return results

    def _process_chunk(
        self,
        chunk: ImportChunk,
        import_func: Callable[[List[Dict[str, Any]]], ImportResult],
        card_manager: Optional[Any]
    ) -> ImportResult:
        """Process a single chunk of cards."""
        logger.debug(f"Processing chunk {chunk.chunk_id}/{chunk.total_chunks} ({len(chunk.cards)} cards)")

        try:
            result = import_func(chunk.cards)
            result.metadata = {
                'chunk_id': chunk.chunk_id,
                'total_chunks': chunk.total_chunks,
                'chunk_size': len(chunk.cards)
            }
            return result

        except Exception as e:
            logger.error(f"Error in chunk {chunk.chunk_id}: {e}", exc_info=True)
            return ImportResult(
                failed=len(chunk.cards),
                errors=[f"Chunk {chunk.chunk_id}: {str(e)}"]
            )

    def _aggregate_results(self, results: List[ImportResult]) -> ImportResult:
        """Aggregate results from all chunks."""
        final = ImportResult()

        for result in results:
            final.imported += result.imported
            final.skipped += result.skipped
            final.failed += result.failed
            final.errors.extend(result.errors)
            final.cards.extend(result.cards)

        return final


class BatchImportManager:
    """
    Manages batch imports of multiple files.
    
    Features:
    - Queue multiple files for import
    - Process files sequentially or in parallel
    - Track progress per file
    - Aggregate batch results
    """

    def __init__(
        self,
        parallel_importer: Optional[ParallelImporter] = None,
        parallel_files: bool = False
    ):
        """
        Initialize BatchImportManager.
        
        Args:
            parallel_importer: ParallelImporter instance (creates default if None)
            parallel_files: Whether to process multiple files in parallel
        """
        self.parallel_importer = parallel_importer or ParallelImporter()
        self.parallel_files = parallel_files
        self.import_queue: List[Dict[str, Any]] = []
        self.results: Dict[str, ImportResult] = {}

    def add_file(
        self,
        file_path: str,
        parse_func: Callable,
        import_func: Callable,
        metadata: Optional[Dict[str, Any]] = None
    ) -> str:
        """
        Add a file to the import queue.
        
        Args:
            file_path: Path to the file
            parse_func: Function to parse the file
            import_func: Function to import cards
            metadata: Optional metadata for this import
            
        Returns:
            Import ID for this file
        """
        import_id = f"import_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{Path(file_path).name}"

        self.import_queue.append({
            'import_id': import_id,
            'file_path': file_path,
            'parse_func': parse_func,
            'import_func': import_func,
            'metadata': metadata or {}
        })

        return import_id

    def process_all(
        self,
        card_manager: Optional[Any] = None,
        progress_callback: Optional[Callable[[str, int, int], None]] = None
    ) -> Dict[str, ImportResult]:
        """
        Process all queued imports.
        
        Args:
            card_manager: Optional CardManager instance
            progress_callback: Optional callback(import_id, current, total)
            
        Returns:
            Dictionary mapping import_id to ImportResult
        """
        if not self.import_queue:
            return {}

        self.results = {}
        total = len(self.import_queue)
        current = 0

        if self.parallel_files and len(self.import_queue) > 1:
            # Process files in parallel
            self.results = self._process_parallel(card_manager, progress_callback, total)
        else:
            # Process files sequentially
            for item in self.import_queue:
                current += 1
                import_id = item['import_id']

                if progress_callback:
                    progress_callback(import_id, current, total)

                result = self.parallel_importer.import_from_file(
                    item['file_path'],
                    item['parse_func'],
                    item['import_func'],
                    card_manager
                )

                result.metadata.update(item['metadata'])
                self.results[import_id] = result

        # Clear queue
        self.import_queue = []

        return self.results

    def _process_parallel(
        self,
        card_manager: Optional[Any],
        progress_callback: Optional[Callable[[str, int, int], None]],
        total: int
    ) -> Dict[str, ImportResult]:
        """Process multiple files in parallel."""
        results = {}
        current = 0

        with ThreadPoolExecutor(max_workers=min(4, len(self.import_queue))) as executor:
            future_to_item = {}

            for item in self.import_queue:
                future = executor.submit(
                    self.parallel_importer.import_from_file,
                    item['file_path'],
                    item['parse_func'],
                    item['import_func'],
                    card_manager
                )
                future_to_item[future] = item

            for future in as_completed(future_to_item):
                item = future_to_item[future]
                current += 1
                import_id = item['import_id']

                if progress_callback:
                    progress_callback(import_id, current, total)

                try:
                    result = future.result()
                    result.metadata.update(item['metadata'])
                    results[import_id] = result
                except Exception as e:
                    logger.error(f"Error processing {item['file_path']}: {e}")
                    results[import_id] = ImportResult(
                        failed=0,
                        errors=[f"Import error: {str(e)}"],
                        metadata=item['metadata']
                    )

        return results

    def get_result(self, import_id: str) -> Optional[ImportResult]:
        """Get result for a specific import."""
        return self.results.get(import_id)

    def get_summary(self) -> Dict[str, Any]:
        """Get summary of all imports."""
        total_imported = sum(r.imported for r in self.results.values())
        total_skipped = sum(r.skipped for r in self.results.values())
        total_failed = sum(r.failed for r in self.results.values())
        total_duration = sum(r.duration_ms for r in self.results.values())

        return {
            'total_files': len(self.results),
            'imported': total_imported,
            'skipped': total_skipped,
            'failed': total_failed,
            'duration_ms': total_duration,
            'results': {k: v.to_dict() for k, v in self.results.items()}
        }


# Convenience functions
def import_cards_parallel(
    cards: List[Dict[str, Any]],
    import_func: Callable,
    workers: int = 4,
    chunk_size: int = 500
) -> ImportResult:
    """
    Convenience function for parallel card import.
    
    Args:
        cards: List of card dictionaries
        import_func: Function to import a chunk
        workers: Number of worker threads
        chunk_size: Cards per chunk
        
    Returns:
        ImportResult with aggregated results
    """
    importer = ParallelImporter(workers=workers, chunk_size=chunk_size)
    return importer.import_cards(cards, import_func)


def import_file_parallel(
    file_path: str,
    parse_func: Callable,
    import_func: Callable,
    workers: int = 4,
    chunk_size: int = 500
) -> ImportResult:
    """
    Convenience function for parallel file import.
    
    Args:
        file_path: Path to the file
        parse_func: Function to parse the file
        import_func: Function to import a chunk
        workers: Number of worker threads
        chunk_size: Cards per chunk
        
    Returns:
        ImportResult with aggregated results
    """
    importer = ParallelImporter(workers=workers, chunk_size=chunk_size)
    return importer.import_from_file(file_path, parse_func, import_func)

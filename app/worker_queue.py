"""Background worker queue for async topic generation.

Design:
- Unknown topics are queued for background generation
- /facts endpoint returns immediately with empty result
- Worker processes queue and generates facts
- Next fetch will have facts ready

For production: Use Celery + Redis, RQ, or cloud task queues.
This implementation uses a simple in-memory queue for demo.
"""
import queue
import threading
import logging
from typing import Optional


class WorkerQueue:
    """Simple background worker queue."""
    
    def __init__(self):
        self.queue = queue.Queue()
        self.worker_thread = None
        self.running = False
    
    def start(self):
        """Start the background worker thread."""
        if self.running:
            return
        
        self.running = True
        self.worker_thread = threading.Thread(target=self._worker_loop, daemon=True)
        self.worker_thread.start()
        logging.info("Background worker started")
    
    def stop(self):
        """Stop the background worker thread."""
        self.running = False
        if self.worker_thread:
            self.worker_thread.join(timeout=5)
        logging.info("Background worker stopped")
    
    def enqueue_topic(self, topic: str, version: str):
        """Queue a topic for background generation."""
        self.queue.put((topic, version))
        logging.info(f"Queued topic for background generation: {topic}")
    
    def _worker_loop(self):
        """Worker loop that processes queued topics."""
        from . import store
        from .pipeline import generate, resolve, SOURCES
        from .retrieval import retrieve
        from .expansion import expand
        from .editor import select
        import os
        
        while self.running:
            try:
                # Get next topic from queue (with timeout to allow checking self.running)
                try:
                    topic, version = self.queue.get(timeout=1)
                except queue.Empty:
                    continue
                
                logging.info(f"Background worker processing: {topic}")
                
                # Generate facts for this topic
                try:
                    topic = resolve(topic)
                    enriched = bool(os.getenv("GROQ_API_KEY"))
                    source = SOURCES.get(topic)
                    
                    if not source and os.getenv("OPEN_DOMAIN", "1") == "1":
                        _, source, _ = retrieve(topic)
                    
                    expanded_source = source
                    if enriched and os.getenv("OPEN_DOMAIN", "1") == "1":
                        _, overview, _ = retrieve(topic)
                        expanded_source = overview or source
                    
                    extras, _ = expand(topic, expanded_source)
                    model = os.getenv("VERIFIER", "deberta")
                    records = generate(topic, model, source, extras, editorial=enriched)
                    
                    if enriched:
                        records, _ = select(records, topic)
                    
                    if records:
                        store.save(topic, version, records)
                        logging.info(f"Background worker completed: {topic} ({len([r for r in records if r['decision']=='kept'])} facts)")
                    else:
                        logging.warning(f"Background worker found no facts for: {topic}")
                
                except Exception as e:
                    logging.error(f"Background worker error for {topic}: {e}")
                
                finally:
                    self.queue.task_done()
                    
            except Exception as e:
                logging.error(f"Worker loop error: {e}")


# Global worker instance
_worker = None


def get_worker() -> WorkerQueue:
    """Get or create the global worker instance."""
    global _worker
    if _worker is None:
        _worker = WorkerQueue()
    return _worker

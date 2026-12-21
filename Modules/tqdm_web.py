import threading
import queue
import uuid
import requests
import time
import json
import os

# V2.1

class TqdmWebManager:
    """Manages a background worker for HTTP updates and a 10s heartbeat thread."""
    def __init__(self, url):
        self.url = url.rstrip('/')
        self.update_url = f"{self.url}/api/update" if not self.url.endswith('/api/update') else self.url
        self.base_url = self.update_url.rsplit('/api/update', 1)[0]
        self.heartbeat_url = f"{self.base_url}/api/heartbeat"
        
        self.queue = queue.Queue()
        self.running = True
        self.active_tasks = set()
        self.lock = threading.Lock()

        # Worker thread for sending updates
        self.worker_thread = threading.Thread(target=self._worker, daemon=True)
        self.worker_thread.start()

        # Heartbeat thread (pings every 10 seconds)
        self.heartbeat_thread = threading.Thread(target=self._heartbeat, daemon=True)
        self.heartbeat_thread.start()

    def register_task(self, task_id):
        with self.lock:
            self.active_tasks.add(task_id)

    def unregister_task(self, task_id):
        with self.lock:
            self.active_tasks.discard(task_id)

    def _worker(self):
        session = requests.Session()
        while self.running or not self.queue.empty():
            try:
                item = self.queue.get(timeout=0.1)
                try:
                    session.post(self.update_url, json=item, timeout=2.0)
                except Exception:
                    pass  # Silently drop or log network glitches
                self.queue.task_done()
            except queue.Empty:
                continue

    def _heartbeat(self):
        session = requests.Session()
        while self.running:
            time.sleep(10)
            with self.lock:
                active_ids = list(self.active_tasks)

            if active_ids:
                try:
                    session.post(
                        self.heartbeat_url, 
                        json={"ids": active_ids}, 
                        timeout=2.0
                    )
                except Exception:
                    pass

    def send(self, data):
        if self.running:
            self.queue.put(data)


# Shared manager instance
_shared_manager = TqdmWebManager("https://lachlan.wantuh.com/tqdm")


class TqdmWeb:
    def __init__(self, desc="Processing", units="it", min=0, max=100, parent_id=None, task_id=None, state_file=None, update_interval=0.25):
        """
        :param task_id: Custom unique ID. If provided, allows resuming existing tasks on restart.
        :param state_file: Path to local JSON file for persisting progress.
        :param update_interval: Minimum time in seconds between sending step update requests.
        """
        self.id = str(task_id) if task_id else str(uuid.uuid4())
        self.parent_id = parent_id
        self.manager = _shared_manager
        self.is_active = True
        self.min = min
        self.max = max
        self.current = min
        
        # Throttling configuration
        self.update_interval = update_interval
        self.last_update_time = 0.0

        # Set up state file path
        if state_file:
            self.state_file = state_file
        else:
            safe_id = "".join(c for c in self.id if c.isalnum() or c in ("-", "_"))
            self.state_file = f".tqdm_progress_{safe_id}.json"

        # Try resuming progress from local JSON file
        self._load_state()

        # Register task for heartbeats
        self.manager.register_task(self.id)

        # Notify server of initialization/resumption
        self.manager.send({
            "type": "init",
            "id": self.id,
            "parent_id": self.parent_id,
            "desc": desc,
            "units": units,
            "min": self.min,
            "max": self.max,
            "current": self.current,
            "status": "running"
        })

    def _load_state(self):
        """Loads previous step value from local JSON file if available."""
        if os.path.exists(self.state_file):
            try:
                with open(self.state_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if "current" in data:
                        self.current = data["current"]
            except Exception:
                pass

    def _save_state(self):
        """Saves current state to local JSON file."""
        try:
            with open(self.state_file, "w", encoding="utf-8") as f:
                json.dump({"id": self.id, "current": self.current, "max": self.max}, f)
        except Exception:
            pass

    def step(self, value=1, force=False):
        """
        Updates the current progress value.
        :param force: If True or if value reaches max, bypasses the throttling interval.
        """
        if self.is_active:
            self.current = value
            self._save_state()

            now = time.time()
            # Send update only if interval elapsed, if max reached, or if forced
            if force or (self.current >= self.max) or (now - self.last_update_time >= self.update_interval):
                self.last_update_time = now
                self.manager.send({"type": "update", "id": self.id, "value": self.current})

    def end(self):
        if self.is_active:
            # Ensure the final progress state reaches the server before completion
            self.step(self.current, force=True)
            self.manager.send({"type": "complete", "id": self.id, "status": "finished"})
            self.is_active = False
            self.manager.unregister_task(self.id)
            self._cleanup_state()

    def cancel(self):
        if self.is_active:
            self.manager.send({"type": "complete", "id": self.id, "status": "cancelled"})
            self.is_active = False
            self.manager.unregister_task(self.id)
            self._cleanup_state()

    def _cleanup_state(self):
        """Removes the temporary JSON state file upon completion."""
        if os.path.exists(self.state_file):
            try:
                os.remove(self.state_file)
            except Exception:
                pass

    def spawn_subprocess(self, desc="Subprocess", units="it", min=0, max=100, task_id=None):
        return TqdmWeb(desc=desc, units=units, min=min, max=max, parent_id=self.id, task_id=task_id, update_interval=self.update_interval)
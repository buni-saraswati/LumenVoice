"""Every step is an event. The future evaluator subscribes here (live) or reads the JSONL (offline)."""
import json, logging, time, uuid

class EventLog:
    def __init__(self, log_dir):
        self.session_id = uuid.uuid4().hex[:12]
        log_dir.mkdir(parents=True, exist_ok=True)
        self._file = open(log_dir / f"{self.session_id}.jsonl", "a", encoding="utf-8")
        self._listeners = []

    def subscribe(self, listener):
        """listener(record: dict). Keep it fast; hand slow judging to a queue."""
        self._listeners.append(listener)

    def emit(self, kind, turn=0, **data):
        record = {"v": 1, "session": self.session_id, "ts": time.time(), "turn": turn, "kind": kind, **data}
        self._file.write(json.dumps(record, default=str) + "\n")
        self._file.flush()
        for listener in self._listeners:
            try:
                listener(record)
            except Exception:
                logging.exception("event listener failed")

    def close(self):
        self._file.close()

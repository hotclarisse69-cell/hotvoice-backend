"""
WebSocket connection manager.
Allows real-time alert tracking (e.g., police dashboard, family member tracking page).
"""
from typing import Dict, List
from fastapi import WebSocket
import json
import logging

logger = logging.getLogger(__name__)


class ConnectionManager:
    def __init__(self):
        # alert_id → list of connected WebSockets
        self.active: Dict[int, List[WebSocket]] = {}

    async def connect(self, alert_id: int, ws: WebSocket):
        await ws.accept()
        self.active.setdefault(alert_id, []).append(ws)
        logger.info(f"WS connecté pour alerte {alert_id}")

    def disconnect(self, alert_id: int, ws: WebSocket):
        if alert_id in self.active:
            self.active[alert_id].discard(ws) if hasattr(self.active[alert_id], 'discard') \
                else self.active[alert_id].remove(ws) if ws in self.active[alert_id] else None

    async def broadcast(self, alert_id: int, data: dict):
        connections = self.active.get(alert_id, [])
        dead = []
        for ws in connections:
            try:
                await ws.send_text(json.dumps(data))
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(alert_id, ws)


ws_manager = ConnectionManager()

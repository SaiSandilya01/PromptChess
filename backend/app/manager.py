from typing import Dict, Optional, List
from fastapi import WebSocket
from .game.game import Game
from .game.state import GamePublicState

class ConnectionManager:
    def __init__(self):
        self.active_connections: Dict[str, List[WebSocket]] = {}
        self.games: Dict[str, Game] = {}
        self.waiting_game_id: Optional[str] = None

    async def connect(self, websocket: WebSocket, game_id: str):
        await websocket.accept()
        if game_id not in self.active_connections:
            self.active_connections[game_id] = []
        self.active_connections[game_id].append(websocket)

    def disconnect(self, websocket: WebSocket, game_id: str):
        if game_id in self.active_connections:
            if websocket in self.active_connections[game_id]:
                self.active_connections[game_id].remove(websocket)

    async def send_personal_message(self, message: dict, websocket: WebSocket):
        await websocket.send_json(message)

    async def broadcast(self, game_id: str, state: GamePublicState):
        if game_id in self.active_connections:
            msg = {"type": "state_update", "payload": state.model_dump(mode='json')}
            dead_connections = []
            for connection in self.active_connections[game_id]:
                try:
                    await connection.send_json(msg)
                except Exception:
                    dead_connections.append(connection)
            
            for dc in dead_connections:
                self.disconnect(dc, game_id)

    async def find_match(self) -> str:
        if self.waiting_game_id:
            game_id = self.waiting_game_id
            self.waiting_game_id = None
            return game_id
        else:
            game = Game(broadcast_callback=self.broadcast)
            self.games[game.id] = game
            self.waiting_game_id = game.id
            return game.id

manager = ConnectionManager()

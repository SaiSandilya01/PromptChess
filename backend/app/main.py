from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from app.manager import manager
from app.game.state import GameState
import json

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.websocket("/ws/matchmake/{client_id}")
async def websocket_matchmake(websocket: WebSocket, client_id: str):
    game_id = await manager.find_match()
    await websocket.accept()
    await websocket.send_json({"type": "match_found", "payload": {"game_id": game_id}})
    await websocket.close()

@app.websocket("/ws/game/{game_id}/{client_id}")
async def websocket_game(websocket: WebSocket, game_id: str, client_id: str):
    await manager.connect(websocket, game_id)
    
    game = manager.games.get(game_id)
    if not game:
        await websocket.close()
        return
        
    color = game.add_player(client_id)
    
    try:
        if color:
            await manager.send_personal_message({"type": "role_assigned", "payload": {"color": color.value}}, websocket)
            
        await manager.broadcast(game_id, game.get_public_state())

        while True:
            data = await websocket.receive_text()
            event = json.loads(data)
            
            if event.get("type") == "submit_prompt":
                prompt = event.get("payload", {}).get("prompt", "")
                game.submit_prompt(client_id, prompt)
                
            elif event.get("type") == "start_simulation":
                pgn = event.get("payload", {}).get("pgn", "")
                if pgn:
                    game.set_pgn(pgn)
                    # Force start playing if we were in prompt phase
                    game._start_playing()
                
    except WebSocketDisconnect:
        manager.disconnect(websocket, game_id)
        if game.state != GameState.FINISHED:
            game.end_reason = "Player Disconnected"
            game.state = GameState.FINISHED 
            await manager.broadcast(game_id, game.get_public_state())

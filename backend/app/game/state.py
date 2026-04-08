from enum import Enum
from pydantic import BaseModel
from typing import Optional, Dict, Any, List

class PlayerColor(str, Enum):
    WHITE = "white"
    BLACK = "black"

class GamePhase(str, Enum):
    OPENING = "opening"
    MIDDLEGAME = "middlegame"
    ENDGAME = "endgame"

class GameState(str, Enum):
    WAITING = "waiting" # Waiting for opponent
    PROMPTING = "prompting" # Timer ticking, waiting for prompts
    PLAYING = "playing" # LLM is making moves automatically
    FINISHED = "finished"

class WebSocketMessage(BaseModel):
    type: str
    payload: Dict[str, Any]

class PlayerState(BaseModel):
    id: str
    color: PlayerColor
    prompt: str = ""
    prompt_submitted: bool = False

class GamePublicState(BaseModel):
    id: str
    state: GameState
    phase: GamePhase
    fen: str
    turn: PlayerColor
    fullmove_number: int
    prompt_time_remaining: Optional[int] = None
    white_player: Optional[PlayerState] = None
    black_player: Optional[PlayerState] = None
    last_move: Optional[str] = None
    pgn: str = ""
    evaluation: Optional[float] = 0.0
    end_reason: Optional[str] = None
    valid_moves: List[str] = []
    move_history: List[str] = []

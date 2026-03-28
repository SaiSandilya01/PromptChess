import asyncio
import chess
import time
import uuid
from typing import Callable, Optional

from .state import GameState, GamePhase, PlayerColor, PlayerState, GamePublicState
from .rules import LegalMoveStore
from app.llm.gemini_selector import GeminiMoveSelector

class Game:
    def __init__(self, broadcast_callback: Callable):
        self.id = str(uuid.uuid4())
        self.board = chess.Board()
        self.legal_moves_store = LegalMoveStore()
        self.legal_moves_store.initialize(self.board)
        
        self.white_player: Optional[PlayerState] = None
        self.black_player: Optional[PlayerState] = None
        
        self.state = GameState.WAITING
        self.phase = GamePhase.OPENING
        
        self.prompt_deadline: Optional[float] = None
        self.broadcast_callback = broadcast_callback
        
        self._llm_selector = GeminiMoveSelector()
        self._loop_task: Optional[asyncio.Task] = None
        self.end_reason: Optional[str] = None
        self.pgn_headers = {}
        
    def add_player(self, player_id: str) -> Optional[PlayerColor]:
        if not self.white_player:
            self.white_player = PlayerState(id=player_id, color=PlayerColor.WHITE)
            return PlayerColor.WHITE
        elif not self.black_player:
            self.black_player = PlayerState(id=player_id, color=PlayerColor.BLACK)
            self._start_prompt_phase()
            return PlayerColor.BLACK
        return None
        
    def _start_prompt_phase(self, phase: GamePhase = GamePhase.OPENING):
        self.phase = phase
        self.state = GameState.PROMPTING
        self.prompt_deadline = time.time() + 180 # 3 minutes
        
        if self.white_player: self.white_player.prompt_submitted = False
        if self.black_player: self.black_player.prompt_submitted = False
        
        asyncio.create_task(self._wait_for_prompts())
        asyncio.create_task(self.broadcast())
        
    async def _wait_for_prompts(self):
        while self.state == GameState.PROMPTING:
            if time.time() >= self.prompt_deadline:
                self._start_playing()
                break
            await asyncio.sleep(1)
            
    def submit_prompt(self, player_id: str, prompt: str):
        if self.state != GameState.PROMPTING:
            return
            
        p = self._get_player(player_id)
        if p:
            p.prompt = prompt
            p.prompt_submitted = True
            
        if self.white_player and self.white_player.prompt_submitted and \
           self.black_player and self.black_player.prompt_submitted:
            self._start_playing()
        else:
            asyncio.create_task(self.broadcast())
            
    def _start_playing(self):
        if self.state != GameState.PROMPTING:
            return
        self.state = GameState.PLAYING
        self._loop_task = asyncio.create_task(self._play_loop())
        asyncio.create_task(self.broadcast())
        
    async def _play_loop(self):
        while self.state == GameState.PLAYING:
            fm = self.board.fullmove_number
            # Check boundaries
            if fm == 15 and self.phase == GamePhase.OPENING:
                self._start_prompt_phase(GamePhase.MIDDLEGAME)
                return
            elif fm == 30 and self.phase == GamePhase.MIDDLEGAME:
                self._start_prompt_phase(GamePhase.ENDGAME)
                return
                
            if self.board.is_game_over():
                self.state = GameState.FINISHED
                self.end_reason = self.board.result()
                await self.broadcast()
                return

            current_turn = PlayerColor.WHITE if self.board.turn == chess.WHITE else PlayerColor.BLACK
            current_player = self.white_player if current_turn == PlayerColor.WHITE else self.black_player
            prompt_strategy = current_player.prompt if current_player else ""
            
            valid_moves = self.legal_moves_store.get_moves_list()
            move_uci = await self._llm_selector.select_move(
                self.board.fen(), 
                valid_moves, 
                prompt_strategy
            )
            
            try:
                move = chess.Move.from_uci(move_uci)
                if move in self.board.legal_moves:
                    self.board.push(move)
                    self.legal_moves_store.update_moves(self.board)
                else:
                    move = next(iter(self.board.legal_moves))
                    self.board.push(move)
                    self.legal_moves_store.update_moves(self.board)
            except Exception as e:
                print(f"Error applying move {move_uci}: {e}")
                
            await self.broadcast()
            await asyncio.sleep(2) # Sleep for a bit so frontend can animate

    def _get_player(self, player_id: str) -> Optional[PlayerState]:
        if self.white_player and self.white_player.id == player_id:
            return self.white_player
        if self.black_player and self.black_player.id == player_id:
            return self.black_player
        return None
        
    def get_public_state(self) -> GamePublicState:
        turn = PlayerColor.WHITE if self.board.turn == chess.WHITE else PlayerColor.BLACK
        last_move = None
        if len(self.board.move_stack) > 0:
            last_move = self.board.move_stack[-1].uci()
            
        return GamePublicState(
            id=self.id,
            state=self.state,
            phase=self.phase,
            fen=self.board.fen(),
            turn=turn,
            fullmove_number=self.board.fullmove_number,
            prompt_time_remaining=max(0, int(self.prompt_deadline - time.time())) if self.prompt_deadline else None,
            white_player=self.white_player,
            black_player=self.black_player,
            last_move=last_move,
            end_reason=self.end_reason,
            valid_moves=self.legal_moves_store.get_moves_list()
        )
        
    async def broadcast(self):
        await self.broadcast_callback(self.id, self.get_public_state())

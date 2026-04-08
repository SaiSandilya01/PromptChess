import asyncio
import chess
import chess.engine
import chess.pgn
import time
import uuid
import os
from typing import Callable, Optional, List

from .state import GameState, GamePhase, PlayerColor, PlayerState, GamePublicState
from .rules import LegalMoveStore
from app.llm.gemini_selector import GeminiMoveSelector
from app.llm.local_selector import LocalMoveSelector
from app.llm.ollama_selector import OllamaMoveSelector
from .pgn_helper import parse_pgn_moves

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
        
        llm_mode = os.environ.get("LLM_MODE", "gemini")
        if llm_mode == "local":
            self._llm_selector = LocalMoveSelector(lambda: getattr(self, 'engine', None))
        elif llm_mode == "ollama":
            model = os.environ.get("OLLAMA_MODEL", "llama3")
            fallback = LocalMoveSelector(lambda: getattr(self, 'engine', None))
            self._llm_selector = OllamaMoveSelector(model=model, fallback_selector=fallback)
        else:
            self._llm_selector = GeminiMoveSelector()
            
        self._loop_task: Optional[asyncio.Task] = None
        self.end_reason: Optional[str] = None
        self.pgn_headers = {}
        
        self.evaluation = 0.0
        self.pgn_moves: List[str] = []
        self.current_move_index = 0
        self.move_history: List[str] = []
        
        # Initialize Stockfish engine (Async)
        self.engine = None
        asyncio.create_task(self._init_engine())

    async def _init_engine(self):
        try:
            # For async, we use popen_uci with await
            _, engine = await chess.engine.popen_uci("/opt/homebrew/bin/stockfish")
            self.engine = engine
        except Exception as e:
            print(f"Error starting Stockfish: {e}")
            self.engine = None
        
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
            await self.broadcast()
            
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
        if self.state == GameState.PLAYING or self.state == GameState.FINISHED:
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
            
            # --- Move Selection Logic ---
            if self.pgn_moves and self.current_move_index < len(self.pgn_moves):
                move_uci = self.pgn_moves[self.current_move_index]
                self.current_move_index += 1
            else:
                try:
                    move_uci = await self._llm_selector.select_move(
                        self.board, 
                        prompt_strategy
                    )
                except ValueError as e:
                    self.state = GameState.FINISHED
                    if str(e) == "RATE_LIMIT":
                        self.end_reason = "API Rate Limit Hit. Game aborted."
                    else:
                        self.end_reason = str(e)
                    await self.broadcast()
                    return
            
            try:
                move = chess.Move.from_uci(move_uci)
                if move in self.board.legal_moves:
                    self.board.push(move)
                    self.move_history.append(move.uci())
                    self.legal_moves_store.update_moves(self.board)
                else:
                    # Fallback to a legal move if PGN somehow fails or is invalid
                    move = next(iter(self.board.legal_moves))
                    self.board.push(move)
                    self.move_history.append(move.uci())
                    self.legal_moves_store.update_moves(self.board)
            except Exception as e:
                print(f"Error applying move {move_uci}: {e}")
            
            # Update Evaluation
            await self._evaluate()
            
            await self.broadcast()
            
            if not os.environ.get("SIMULATION_MODE"):
                await asyncio.sleep(2) # Sleep for a bit so frontend can animate
        
    async def _evaluate(self):
        """Update the board evaluation using Stockfish."""
        if not self.engine or self.board.is_game_over() or os.environ.get("SIMULATION_MODE"):
            return
            
        try:
            # With async engine, this is an awaitable call
            info = await self.engine.analyse(self.board, chess.engine.Limit(time=0.1))
            score = info["score"].white()
            
            if score.is_mate():
                # Mate score: mate in X moves (represented as a high/low number)
                self.evaluation = 10.0 if score.mate() > 0 else -10.0
            else:
                # Centipawn score: convert to float in pawns unit
                cp = score.score()
                # Normalize evaluation between -10 and 10 for the UI
                self.evaluation = max(-10.0, min(10.0, cp / 100.0))
        except Exception as e:
            print(f"Evaluation error: {e}")
            
    def set_pgn(self, pgn_str: str):
        """Pre-load a sequence of moves for simulation."""
        self.pgn_moves = parse_pgn_moves(pgn_str)
        self.current_move_index = 0

    def _get_player(self, player_id: str) -> Optional[PlayerState]:
        if self.white_player and self.white_player.id == player_id:
            return self.white_player
        if self.black_player and self.black_player.id == player_id:
            return self.black_player
        return None

    def _build_pgn(self) -> str:
        game = chess.pgn.Game()
        game.headers["Event"] = "PromptChess Match"
        game.headers["White"] = self.white_player.id if self.white_player else "White"
        game.headers["Black"] = self.black_player.id if self.black_player else "Black"
        game.headers["Result"] = self.board.result() if self.board.is_game_over() else "*"

        node = game
        for move in self.board.move_stack:
            node = node.add_variation(move)

        return str(game)
        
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
            pgn=self._build_pgn(),
            evaluation=self.evaluation,
            end_reason=self.end_reason,
            valid_moves=self.legal_moves_store.get_moves_list(),
            move_history=self.move_history
        )
        
    async def broadcast(self):
        await self.broadcast_callback(self.id, self.get_public_state())

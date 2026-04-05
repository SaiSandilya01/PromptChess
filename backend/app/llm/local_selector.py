import asyncio
import chess
import chess.engine
import random
from typing import Optional
from .move_selector import MoveSelector

# Center squares: d4, d5, e4, e5
CENTER_SQUARES = [chess.D4, chess.D5, chess.E4, chess.E5]

class LocalMoveSelector(MoveSelector):
    """
    A local testing move selector that maps text prompts to strategic heuristics
    and scores Stockfish top candidate moves deterministically.
    """
    def __init__(self, engine_getter):
        self.engine_getter = engine_getter

    def get_strategy(self, prompt: str) -> dict:
        prompt = prompt.lower()

        if "aggressive" in prompt:
            return {
                "aggression": 0.9,
                "risk": 0.8,
                "king_safety": 0.2,
                "center_control": 0.7
            }
        elif "defensive" in prompt:
            return {
                "aggression": 0.2,
                "risk": 0.1,
                "king_safety": 0.9,
                "center_control": 0.5
            }
        elif "control center" in prompt:
            return {
                "aggression": 0.5,
                "risk": 0.3,
                "king_safety": 0.6,
                "center_control": 0.9
            }

        # Fallback default
        return {
            "aggression": 0.5,
            "risk": 0.5,
            "king_safety": 0.5,
            "center_control": 0.5
        }

    def score_move(self, move: chess.Move, strategy: dict, board: chess.Board) -> float:
        score = 0.0

        if board.is_capture(move):
            score += strategy["aggression"] * 10.0

        if board.gives_check(move):
            score += strategy["aggression"] * 8.0

        if move.to_square in CENTER_SQUARES:
            score += strategy["center_control"] * 5.0

        # Proxy for king safety: moving the king when not castling is bad for safety
        piece = board.piece_at(move.from_square)
        if piece and piece.piece_type == chess.KING:
            if not board.is_castling(move):
                score -= strategy["king_safety"] * 10.0

        return score

    async def select_move(self, board: chess.Board, prompt: str) -> str:
        engine = self.engine_getter()
        if not engine:
            moves = list(board.legal_moves)
            return random.choice(moves).uci() if moves else ""

        strategy = self.get_strategy(prompt)
        
        # Ask Stockfish for the top 5 candidate moves to ensure we pick from strong, legal options
        try:
            info = await engine.analyse(board, chess.engine.Limit(time=0.1), multipv=5)
            candidate_moves = []
            
            # multipv > 1 returns a list of Response info dicts
            if isinstance(info, list):
                for i in info:
                    if "pv" in i and len(i["pv"]) > 0:
                        candidate_moves.append(i["pv"][0])
            else:
                if "pv" in info and len(info["pv"]) > 0:
                    candidate_moves.append(info["pv"][0])
        except Exception as e:
            print(f"[Local Selector] Engine failure: {e}")
            candidate_moves = list(board.legal_moves)

        if not candidate_moves:
            candidate_moves = list(board.legal_moves)
            
        if not candidate_moves:
            raise ValueError("No valid moves.")

        # Re-score candidates based on the local heuristic mapped from the prompt
        best_move = max(candidate_moves, key=lambda m: self.score_move(m, strategy, board))
        return best_move.uci()

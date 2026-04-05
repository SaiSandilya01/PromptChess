import httpx
import chess
from typing import Optional
from .move_selector import MoveSelector
from .local_selector import LocalMoveSelector

class OllamaMoveSelector(MoveSelector):
    """
    A local LLM move selector that connects to a locally running Ollama instance.
    """
    def __init__(self, model: str = "llama3", fallback_selector: Optional[LocalMoveSelector] = None):
        self.model = model
        self.base_url = os.environ.get("OLLAMA_HOST", "http://localhost:11434")
        self.fallback = fallback_selector

    async def select_move(self, board: chess.Board, prompt: str) -> str:
        legal_moves = list(board.legal_moves)
        if not legal_moves:
            raise ValueError("No valid moves.")
            
        # Map moves to SAN format
        san_to_uci = {board.san(move): move.uci() for move in legal_moves}
        san_list = list(san_to_uci.keys())
        
        system_instruction = f"""You are a chess engine.
You are given a board state in FEN: {board.fen()}
And a list of valid moves in Standard Algebraic Notation (SAN): {san_list}
Your player's strategic prompt is: "{prompt}"

Select EXACTLY ONE move from the valid moves list that best aligns with the strategy.
Output JUST the SAN move string (e.g., e4, Nf3, O-O). Nothing else.
"""

        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(
                    f"{self.base_url}/api/generate",
                    json={
                        "model": self.model,
                        "prompt": system_instruction,
                        "stream": False,
                        "options": {
                            "temperature": 0.1,  # Low temperature for deterministic chess moves
                            "num_predict": 10    # Short output since we only need the SAN
                        }
                    }
                )
                
                if response.status_code != 200:
                    raise Exception(f"Ollama API returned {response.status_code}: {response.text}")

                data = response.json()
                text = data.get("response", "").replace("\n", "").replace(".", "").strip()
                
                # Try exact match first
                if text in san_to_uci:
                    return san_to_uci[text]
                
                # Check if the LLM was chatty (common with local models)
                words = text.split()
                for word in words:
                    # Clean up common punctuation
                    clean_word = word.strip(",.!?\"'")
                    if clean_word in san_to_uci:
                        return san_to_uci[clean_word]

                raise ValueError(f"Ollama produced invalid response: {text[:20]}")

        except Exception as e:
            print(f"[Ollama Selector] Error: {e}")
            if self.fallback:
                print("[Ollama Selector] Falling back to Local Heuristic Selector...")
                return await self.fallback.select_move(board, prompt)
            raise e

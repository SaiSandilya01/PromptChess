import os
import asyncio
import random
from typing import List
import chess
from .move_selector import MoveSelector
from dotenv import load_dotenv

from google import genai

class GeminiMoveSelector(MoveSelector):
    def __init__(self):
        load_dotenv()
        api_key = os.environ.get("GEMINI_API_KEY", "")
        if api_key:
            self.client = genai.Client(api_key=api_key)
        else:
            self.client = genai.Client()
            
        # Model priority list for fallbacks
        self.models = ["gemini-2.0-flash", "gemini-flash-latest", "gemini-flash-lite-latest"]
        self.current_model_index = 0
        
    async def select_move(self, board: chess.Board, prompt: str) -> str:
        legal_moves = list(board.legal_moves)
        if not legal_moves:
            raise ValueError("No valid moves.")
            
        # Map moves to SAN format: e.g. "d4" -> "d2d4"
        san_to_uci = {board.san(move): move.uci() for move in legal_moves}
        san_list = list(san_to_uci.keys())
        
        system_instruction = f"""You are a chess engine.
You are given a board state in FEN: {board.fen()}
And a list of valid moves in Standard Algebraic Notation (SAN): {san_list}
Your player's strategic prompt is: "{prompt}"

Select EXACTLY ONE move from the valid moves list that best aligns with the strategy.
Output JUST the SAN move string (e.g., e4, Nf3, O-O). Nothing else.
"""
        
        max_retries = 3
        
        for retry_count in range(max_retries):
            model_to_use = self.models[self.current_model_index]
            try:
                response = await self.client.aio.models.generate_content(
                    model=model_to_use,
                    contents=system_instruction
                )
                text = response.text.replace("\n", "").replace(".", "").strip()
                
                # Exact match
                if text in san_to_uci:
                    return san_to_uci[text]
                    
                # If the LLM was chatty, look for the move in the text
                for san_move in san_list:
                    if san_move in text.split() or f"{san_move}," in text or f"{san_move} " in text:
                        return san_to_uci[san_move]
                
                # If we got a response but it's not a valid move, it's a hallucination, not an API error
                raise ValueError(f"LLM produced invalid response: {text[:20]}...")

            except Exception as e:
                error_str = str(e).lower()
                is_transient = any(msg in error_str for msg in ["503", "unavailable", "429", "resourceexhausted", "quota", "rate limit"])
                
                if is_transient and retry_count < max_retries - 1:
                    # Switch to next model and wait a bit
                    self.current_model_index = (self.current_model_index + 1) % len(self.models)
                    wait_time = (retry_count + 1) * 2
                    print(f"[Gemini Selector] Model {model_to_use} failed ({error_str[:30]}...). Retrying with {self.models[self.current_model_index]} in {wait_time}s...")
                    await asyncio.sleep(wait_time)
                    continue
                
                # If it's not transient or we've exhausted retries
                if "429" in error_str or "resourceexhausted" in error_str or "quota" in error_str or "rate limit" in error_str:
                    raise ValueError("RATE_LIMIT")

                print(f"[Gemini Selector] LLM Error on {model_to_use}: {e}")
                if isinstance(e, ValueError):
                    raise e
                raise ValueError(f"LLM Error: {str(e)[:30]}")

import google.generativeai as genai
import os
import random
from typing import List
from .move_selector import MoveSelector

from dotenv import load_dotenv

class GeminiMoveSelector(MoveSelector):
    def __init__(self):
        load_dotenv()
        # API requires GEMINI_API_KEY env var
        api_key = os.environ.get("GEMINI_API_KEY", "")
        if api_key:
            genai.configure(api_key=api_key)
        self.model = genai.GenerativeModel("gemini-1.5-flash") # Using flash for faster MVP responses
        
    async def select_move(self, fen: str, valid_moves: List[str], prompt: str) -> str:
        if not valid_moves:
            raise ValueError("No valid moves.")
            
        # Limit moves to top 15 (random subset for MVP)
        subset = valid_moves.copy()
        random.shuffle(subset)
        subset = subset[:15]
        
        system_instruction = f"""You are a chess engine.
You are given a board state in FEN: {fen}
And a list of valid moves in UCI format: {subset}
Your player's strategic prompt is: "{prompt}"

Select EXACTLY ONE move from the valid moves list that best aligns with the strategy.
Output JUST the move string (e.g., e2e4). Nothing else.
"""
        
        try:
            # Use generate_content_async if available, else run in executor
            response = await self.model.generate_content_async(system_instruction)
            text = response.text.replace("\n", "").replace(".", "").strip()
            
            # Exact match
            if text in subset:
                return text
                
            # If the LLM was chatty, look for the move in the text
            for move in subset:
                if move in text:
                    return move
                    
            print(f"[Gemini Selector] Invalid move response: {text}. Fallback to random.")
        except Exception as e:
            print(f"[Gemini Selector] LLM Error: {e}")
            
        # Fallback to random
        return random.choice(subset)

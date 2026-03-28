from abc import ABC, abstractmethod
from typing import List

class MoveSelector(ABC):
    @abstractmethod
    async def select_move(self, fen: str, valid_moves: List[str], prompt: str) -> str:
        """
        Selects a move based on the provided FEN, the valid moves, and the prompt strategy.
        Must return exactly one move string in UCI format.
        """
        pass

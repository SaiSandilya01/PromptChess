from abc import ABC, abstractmethod
from typing import List

class MoveSelector(ABC):
    @abstractmethod
    async def select_move(self, board: "chess.Board", prompt: str) -> str:
        """
        Selects a move based on the provided Board context and the prompt strategy.
        Must return exactly one move string in UCI format.
        """
        pass

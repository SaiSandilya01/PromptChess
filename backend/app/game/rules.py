import chess
from typing import Set, List

class LegalMoveStore:
    def __init__(self):
        """
        Maintains a data structure with all available legal moves for the current position.
        """
        self.legal_moves: Set[str] = set()
    
    def initialize(self, board: chess.Board):
        """Populate the initial data structure."""
        self.legal_moves = {move.uci() for move in board.legal_moves}
    
    def update_moves(self, board: chess.Board):
        """
        Updates the list of legal moves (deletes illegal potentials and adds new possibilities).
        Since standard chess involves complex pins, checks, and discovered attacks, 
        we use the engine's deterministic move generator to find the exact delta
        and update our state data structure.
        """
        new_valid_moves = {move.uci() for move in board.legal_moves}
        
        moves_to_remove = self.legal_moves - new_valid_moves
        moves_to_add = new_valid_moves - self.legal_moves
        
        # Apply the delta to our data structure
        for move in moves_to_remove:
            self.legal_moves.remove(move)
            
        for move in moves_to_add:
            self.legal_moves.add(move)
            
    def get_moves_list(self) -> List[str]:
        return list(self.legal_moves)

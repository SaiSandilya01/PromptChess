import chess.pgn
import io

def parse_pgn_moves(pgn_str: str) -> list[str]:
    """Parses a PGN string and handles move extraction into a list of UCI strings."""
    pgn_io = io.StringIO(pgn_str)
    game = chess.pgn.read_game(pgn_io)
    if not game:
        return []
        
    moves = []
    board = game.board()
    for move in game.mainline_moves():
        moves.append(move.uci())
        board.push(move)
        
    return moves

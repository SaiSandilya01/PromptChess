import asyncio
import os
import time

# Force local mode
os.environ["LLM_MODE"] = "local"
os.environ["SIMULATION_MODE"] = "1"

from app.game.game import Game
from app.game.state import GameState, GamePhase, PlayerColor

async def run_simulated_match(match_id: int, p1_prompt: str, p2_prompt: str) -> dict:
    """Runs a single headless match in isolation."""
    # We don't need a real WebSocket broadcast callback for bulk sim
    async def mock_broadcast(game_id, state):
        pass

    game = Game(mock_broadcast)
    
    # Wait briefly for Stockfish async init wrapper to finish
    await asyncio.sleep(0.1)

    p1_id = "player_1_white"
    p2_id = "player_2_black"

    game.add_player(p1_id)
    game.add_player(p2_id)

    # Submit Prompts
    game.submit_prompt(p1_id, p1_prompt)
    game.submit_prompt(p2_id, p2_prompt)

    start_time = time.time()
    
    # Actually wait for the game state to hit FINISHED
    while game.state != GameState.FINISHED:
        if game.state == GameState.PROMPTING:
            game.submit_prompt(p1_id, p1_prompt)
            game.submit_prompt(p2_id, p2_prompt)
            
        await asyncio.sleep(0.5)
        # safety abort if game goes endlessly
        if time.time() - start_time > 300: 
            break
            
    # Clean up the engine manually since we aren't tracking the process pool globally
    try:
        if game.engine:
            await game.engine.quit()
    except:
        pass

    result = game.end_reason if game.state == GameState.FINISHED else "Timeout"
    winner = "Draw/Unknown"
    
    # Naive decode winner (1-0 White, 0-1 Black, 1/2-1/2 Draw)
    if "1-0" in str(result):
        winner = "White"
    elif "0-1" in str(result):
         winner = "Black"
    else:
         winner = "Draw/Unknown"
         
    return {
        "match_id": match_id,
        "winner": winner,
        "moves": game.board.fullmove_number,
        "reason": result,
    }

async def bulk_simulate(total_games: int, white_strat: str, black_strat: str):
    print(f"--- Starting Bulk Simulation: {total_games} Games ---")
    print(f"White Strategy: '{white_strat}'")
    print(f"Black Strategy: '{black_strat}'")
    print("-------------------------------------------------")
    
    start = time.time()
    
    # Using asyncio.gather allows us to run ALL games in parallel!
    # Instead of taking total_games * 10 seconds, they all finish roughly at the same time.
    tasks = [
        run_simulated_match(i, white_strat, black_strat)
        for i in range(total_games)
    ]
    
    results = await asyncio.gather(*tasks)
    
    wins = {"White": 0, "Black": 0, "Draw/Unknown": 0}
    total_moves = 0
    
    for res in results:
        wins[res["winner"]] += 1
        total_moves += res["moves"]
        print(f"Game {res['match_id']:02d} | Winner: {res['winner']:5s} | Moves: {res['moves']:3d} | Reason: {res['reason']}")

    print("-------------------------------------------------")
    print(f"Total time   : {time.time() - start:.2f} seconds")
    print(f"White Wins   : {wins['White']}")
    print(f"Black Wins   : {wins['Black']}")
    print(f"Draws/Other  : {wins['Draw/Unknown']}")
    print(f"Avg Length   : {total_moves/total_games:.1f} moves")

if __name__ == "__main__":
    asyncio.run(bulk_simulate(10, "aggressive", "defensive"))

# PromptChess MVP Implementation Plan

The goal is to build a real-time multiplayer chess web application where players use natural language prompts to guide an LLM, which makes the actual chess moves.

## User Review Required

> [!IMPORTANT]  
> Are you fine with using **React + Vite + TypeScript** for the frontend, along with `react-chessboard` and `chess.js` (for frontend move validation and PGN handling)? Also, please verify if I should set up the backend with **Poetry** or a simple `requirements.txt`.

> [!NOTE]
> Since standard chess does not have strictly defined move boundaries for Opening, Middlegame, and Endgame, I am proposing the following simple heuristic for triggering prompt phases:
> - **Opening Phase:** Starts at the beginning of the game (Fullmove 1)
> - **Middlegame Phase:** Starts at Fullmove 15
> - **Endgame Phase:** Starts at Fullmove 30
> Please let me know if you would prefer different phase boundaries or logic.

## Proposed Architecture

Our tech stack consists of a Python FastAPI backend communicating via WebSockets and a React frontend.

### Backend Overview
- **FastAPI Core**: Serves the REST API (if any) and the primary WebSocket endpoint for real-time game state synchronization.
- **Game Engine**: A threaded/async game loop holding `python-chess` board state, managing turns, Phase states, and timers.
- **LLM/Move Selection Module**: A strategy-pattern based move selector (`MoveSelector` base class), with a `GeminiMoveSelector` implementation.

### Frontend Overview
- **Vite + React Core**: Simple and fast component rendering.
- **react-chessboard**: Beautiful, standard, and highly interactive chessboard UI component.
- **Vanilla CSS**: We will build visually appealing glassmorphism/dark-mode styles to make the application feel premium and responsive.

---

## Component Details

### Backend Components

#### 1. Game State & Logic (`backend/app/game/`)
- `game.py`: Contains the `Game` class. Manages players, `python-chess.Board`, current `GamePhase` (OPENING, MIDDLEGAME, ENDGAME), and `GameState` (PROMPTING, PLAYING, FINISHED).
- `manager.py`: Connection manager tracking active games and routing WebSocket messages.

#### 2. Move Selection Abstraction (`backend/app/llm/`)
- `move_selector.py`: Defines the `MoveSelector` abstract class.
- `gemini_selector.py`: Implements `GeminiMoveSelector`. Subsets legal moves, queries the Gemini API with a system prompt and the player's natural language strategy, enforces exactly one plain text UCI move (e.g., "e2e4"), and handles retries/fallbacks.

#### 3. Main Application (`backend/app/main.py`)
- FastAPI entry point containing WebSocket handlers (`/ws/{game_id}/{client_id}`).

### Frontend Components

#### 1. UI Components (`frontend/src/components/`)
- `ChessBoard.tsx`: Reusable wrapper around `react-chessboard` passing FEN from state.
- `PromptInterface.tsx`: Textarea and timer component displaying when it is time to input prompts.
- `GameOverlay.tsx`: Displays match status, who you are playing against, and current game phase.

#### 2. WebSocket Hook (`frontend/src/hooks/useGameWebSocket.ts`)
- Manages connection, handles incoming `GameStateUpdate` events, and sends `SubmitPrompt` events.

---

## Phase Loop Execution

1. **Matchmaking**: Players connect, wait for an opponent. Assigned White/Black.
2. **Phase Start**: Game enters `PROMPTING` state. Timer starts ticking (3 min).
3. **Player Action**: Players type prompts and hit "Submit" (locks text input).
4. **Gameplay**: Once both submit or timer expires, state shifts to `PLAYING`.
5. **Turn Handling**: 
    - The backend checks whose turn it is.
    - Retrieves top 15 legal moves using `python-chess` (for MVP, standard randomized or simple heuristic subset).
    - Asynchronously calls LLM.
    - Applies move, broadcasts new FEN to both clients.
    - Loop repeats until Fullmove threshold (e.g., 15) is hit.
6. **Middlegame**: Game pauses, goes back to step 2 for Middlegame phase.

---

## Open Questions

> [!WARNING]
> You mentioned "Limit moves to top 10-15 (for now: random subset or heuristic filtering)". To avoid sending terrible blunders to the LLM (which it might pick), we could do a shallow Stockfish evaluation (e.g. depth 1-5) and select the top 15 moves, OR we could just capture pieces if available and pad with random legal moves. Which MVP approach do you prefer? For pure simplicity, we can do entirely random subsets.

> [!WARNING]
> What should happen if a player disconnects? Does the game immediately end, or do we allow a reconnection window?

## Verification Plan

### Automated/Local Tests
- Ensure WebSocket connection accepts messages and broadcast game states.
- Unit test `GeminiMoveSelector` using mock API calls to ensure it correctly falls back to random selection if given malformed data.
- Unit test `GameLoop` logic to ensure phase transitions trigger correctly at specified fullmove counts.

### Manual Verification
- Start backend and frontend locally.
- Open two separate browser windows (Player A and Player B).
- Connect, verify role assignment.
- Submit two distinct prompts.
- Watch the game play out the first few moves automatically via Gemini.

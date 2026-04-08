export type PlayerColor = 'white' | 'black';
export type GamePhase = 'opening' | 'middlegame' | 'endgame';
export type GameStateEnum = 'waiting' | 'prompting' | 'playing' | 'finished';

export interface PlayerState {
  id: string;
  color: PlayerColor;
  prompt: string;
  prompt_submitted: boolean;
}

export interface GamePublicState {
  id: string;
  state: GameStateEnum;
  phase: GamePhase;
  fen: string;
  turn: PlayerColor;
  fullmove_number: number;
  prompt_time_remaining: number | null;
  white_player: PlayerState | null;
  black_player: PlayerState | null;
  pgn: string;
  evaluation: number;
  end_reason: string | null;
  valid_moves: string[];
  move_history: string[];
}

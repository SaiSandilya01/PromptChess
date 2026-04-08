import { useState } from 'react';
import { Chessboard } from 'react-chessboard';
import { useGameWebSocket } from './hooks/useGameWebSocket';
import { Sword, Loader2, Download, Clock } from 'lucide-react';
import { Chess } from 'chess.js';
import './index.css';

export default function App() {
  const { findMatch, gameState, myColor, status, submitPrompt, startSimulation, clientId } = useGameWebSocket();
  const [promptInput, setPromptInput] = useState('');

  const TEST_PGN = `1. e4 e5 2. Nf3 d6 3. d4 Bg4 4. dxe5 Bxf3 5. Qxf3 dxe5 6. Bc4 Nf6 7. Qb3 Qe7 8. Nc3 c6 9. Bg5 b5 10. Nxb5 cxb5 11. Bxb5+ Nbd7 12. O-O-O Rd8 13. Rxd7 Rxd7 14. Rd1 Qe6 15. Bxd7+ Nxd7 16. Qb8+ Nxb8 17. Rd8#`;

  if (status === 'idle') {
    return (
      <div className="app-container">
        <div className="matchmaking">
          <h1>PromptChess</h1>
          <p style={{ fontSize: '1.2rem', color: 'var(--text-secondary)', marginBottom: '2rem' }}>Control the board with your words.</p>
          <button className="btn" onClick={findMatch} style={{ display: 'flex', alignItems: 'center', margin: '0 auto' }}>
            <Sword className="mr-2" size={24} style={{ marginRight: '8px' }} />
            Enter Matchmaking
          </button>
        </div>
      </div>
    );
  }

  if (status === 'matchmaking') {
    return (
      <div className="app-container">
        <div className="matchmaking pulse-ani">
          <h1>Searching...</h1>
          <div style={{ display: 'flex', justifyContent: 'center', margin: '2rem 0' }}>
            <Loader2 size={48} color="var(--accent)" style={{ animation: 'spin 2s linear infinite' }} />
          </div>
          <p style={{ color: 'var(--text-secondary)' }}>Looking for a worthy opponent</p>
        </div>
      </div>
    );
  }

  if (!gameState || status === 'disconnected') {
    return (
      <div className="app-container">
        <div className="matchmaking">
          <h2>{status === 'disconnected' ? 'Disconnected from server.' : 'Loading Match...'}</h2>
        </div>
      </div>
    );
  }

  const isPrompting = gameState.state === 'prompting';
  const myPlayerState = myColor === 'white' ? gameState.white_player : gameState.black_player;
  const oppPlayerState = myColor === 'white' ? gameState.black_player : gameState.white_player;

  const handlePromptSubmit = () => {
    if (!promptInput.trim()) return;
    submitPrompt(promptInput);
  };

  const handleExportPGN = () => {
    let pgnText = gameState.pgn || '';
    if (!pgnText.trim()) {
      const chess = new Chess();
      for (const uci of gameState.move_history ?? []) {
        const from = uci.slice(0, 2);
        const to = uci.slice(2, 4);
        const promotion = uci.length > 4 ? uci[4] : undefined;
        chess.move({ from, to, promotion });
      }
      chess.header('White', gameState.white_player?.id || 'Player 1');
      chess.header('Black', gameState.black_player?.id || 'Player 2');
      chess.header('Event', 'PromptChess Match');
      pgnText = chess.pgn();
    }

    const blob = new Blob([pgnText], { type: 'text/plain' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `PromptChess_${gameState.id}.pgn`;
    a.click();
  };

  const EvalBar = ({ score }: { score: number }) => {
    // Clamp score between -10 and 10
    const clampedScore = Math.max(-10, Math.min(10, score));
    // Calculate percentage for black part (inverse of score)
    // 10 score -> 0% black
    // -10 score -> 100% black
    // 0 score -> 50% black
    const blackPercent = 50 - (clampedScore * 5);

    return (
      <div className="eval-bar-container">
        <div
          className="eval-bar-fill eval-bar-black"
          style={{ height: `${blackPercent}%` }}
        />
        <div className="eval-bar-fill eval-bar-white" />

        {clampedScore >= 0 ? (
          <div className="eval-score-text eval-score-white">
            {clampedScore === 0 ? '0.0' : `+${clampedScore.toFixed(1)}`}
          </div>
        ) : (
          <div className="eval-score-text eval-score-black">
            {clampedScore.toFixed(1)}
          </div>
        )}
      </div>
    );
  };

  return (
    <div className="app-container">
      <div className="game-layout">
        <div className="board-container">
          <EvalBar score={gameState.evaluation} />
          <div className="board-wrapper">
            <Chessboard
              options={{
                position: gameState.fen,
                boardOrientation: myColor === 'black' ? 'black' : 'white',
                allowDragging: false
              }}
            />
          </div>
        </div>

        <div className="sidebar">
          <div className="glass-panel">
            <div className="status-header">
              <span className="phase-badge">{gameState.phase} Phase</span>
              <span style={{ fontWeight: 'bold' }}>
                {gameState.state === 'finished' ? (
                  <span style={{ color: 'var(--danger)' }}>{gameState.end_reason || 'Game Over'}</span>
                ) : (
                  <span>Status: {gameState.state.toUpperCase()}</span>
                )}
              </span>
            </div>

            <div className="player-info" style={{ borderLeft: `4px solid ${myColor === 'white' ? 'white' : 'black'}` }}>
              <div>
                <strong>You ({myColor})</strong>
                <div style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>ID: {clientId}</div>
              </div>
            </div>

            <div className="player-info" style={{ borderLeft: `4px solid ${myColor === 'white' ? 'black' : 'white'}` }}>
              <div>
                <strong>Opponent</strong>
                <div style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>
                  {oppPlayerState ?
                    (oppPlayerState.prompt_submitted ? 'Strategy Locked' : 'Thinking...')
                    : 'Connecting...'}
                </div>
              </div>
            </div>

            <div style={{ fontSize: '0.9rem', color: '#94a3b8', marginTop: '1rem', textAlign: 'center' }}>
              Turn: {gameState.turn === myColor ? 'You' : 'Opponent'} (Move {gameState.fullmove_number})
            </div>
          </div>

          <div className="glass-panel" style={{ flex: 1, display: 'flex', flexDirection: 'column' }}>
            <h3 style={{ margin: '0 0 1rem 0' }}>Strategy Console</h3>

            {isPrompting ? (
              <div className="prompt-area" style={{ flex: 1 }}>
                <div className="timer">
                  <Clock size={28} style={{ verticalAlign: 'middle', marginRight: '8px' }} />
                  {gameState.prompt_time_remaining ?? '--'}s
                </div>
                <textarea
                  placeholder="Describe your strategy for this phase (e.g., 'Aggressively attack the kingside with my knights')..."
                  value={promptInput}
                  onChange={(e) => setPromptInput(e.target.value)}
                  disabled={myPlayerState?.prompt_submitted}
                />
                <button
                  className={`btn ${myPlayerState?.prompt_submitted ? 'btn-secondary' : ''}`}
                  onClick={handlePromptSubmit}
                  disabled={myPlayerState?.prompt_submitted || !promptInput.trim()}
                  style={{ marginTop: 'auto' }}
                >
                  {myPlayerState?.prompt_submitted ? 'Strategy Locked' : 'Lock Strategy'}
                </button>
              </div>
            ) : (
              <div className="prompt-area" style={{ flex: 1, justifyContent: 'center', textAlign: 'center' }}>
                <div style={{ fontSize: '1.2rem', color: 'var(--text-secondary)', marginBottom: '1rem' }}>
                  {gameState.state === 'finished' ? 'Match concluded.' : 'LLM is executing your strategy...'}
                </div>
                <div style={{ padding: '1rem', background: 'rgba(0,0,0,0.2)', borderRadius: '8px', fontStyle: 'italic', color: 'white' }}>
                  "{myPlayerState?.prompt || 'No specific strategy provided.'}"
                </div>
              </div>
            )}

            <button className="btn btn-secondary" style={{ marginTop: '1rem', display: 'flex', justifyContent: 'center', alignItems: 'center', borderColor: '#eab308', color: '#eab308' }} onClick={() => startSimulation(TEST_PGN)}>
              <Sword size={20} style={{ marginRight: '8px' }} />
              Simulate PGN (Morphy's Opera Game)
            </button>

            <button className="btn btn-secondary" style={{ marginTop: '1rem', display: 'flex', justifyContent: 'center', alignItems: 'center' }} onClick={handleExportPGN}>
              <Download size={20} style={{ marginRight: '8px' }} />
              Export PGN Snapshot
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}

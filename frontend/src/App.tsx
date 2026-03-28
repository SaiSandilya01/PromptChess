import { useState } from 'react';
import { Chessboard } from 'react-chessboard';
import { useGameWebSocket } from './hooks/useGameWebSocket';
import { Sword, Loader2, Download, Clock } from 'lucide-react';
import { Chess } from 'chess.js';
import './index.css';

export default function App() {
  const { findMatch, gameState, myColor, status, submitPrompt, clientId } = useGameWebSocket();
  const [promptInput, setPromptInput] = useState('');
  
  if (status === 'idle') {
    return (
      <div className="app-container">
        <div className="matchmaking">
          <h1>PromptChess</h1>
          <p style={{ fontSize: '1.2rem', color: 'var(--text-secondary)', marginBottom: '2rem' }}>Control the board with your words.</p>
          <button className="btn" onClick={findMatch} style={{ display: 'flex', alignItems: 'center', margin: '0 auto' }}>
            <Sword className="mr-2" size={24} style={{ marginRight: '8px' }}/>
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
    // Generate simple PGN locally using chess.js
    const chess = new Chess(gameState.fen);
    chess.header('White', gameState.white_player?.id || 'Player 1', 'Black', gameState.black_player?.id || 'Player 2', 'Event', 'PromptChess Match');
    const blob = new Blob([chess.pgn()], { type: 'text/plain' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `PromptChess_${gameState.id}.pgn`;
    a.click();
  };

  return (
    <div className="app-container">
      <div className="game-layout">
        <div className="board-container">
          <Chessboard
            options={{
              position: gameState.fen,
              boardOrientation: myColor === 'black' ? 'black' : 'white',
              allowDragging: false
            }}
          />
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

            <div className="player-info" style={{ borderLeft: `4px solid ${myColor === 'white' ? 'white' : 'black'}`}}>
              <div>
                <strong>You ({myColor})</strong>
                <div style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>ID: {clientId}</div>
              </div>
            </div>

            <div className="player-info" style={{ borderLeft: `4px solid ${myColor === 'white' ? 'black' : 'white'}`}}>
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
                  <Clock size={28} style={{ verticalAlign: 'middle', marginRight: '8px' }}/>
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
            
            <button className="btn btn-secondary" style={{ marginTop: '2rem', display: 'flex', justifyContent: 'center', alignItems: 'center' }} onClick={handleExportPGN}>
              <Download size={20} style={{ marginRight: '8px' }} />
              Export PGN Snapshot
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}

import { useState, useEffect, useCallback } from 'react';
import type { GamePublicState, PlayerColor } from '../types';

export function useGameWebSocket() {
  const [clientId, setClientId] = useState<string>('');
  const [socket, setSocket] = useState<WebSocket | null>(null);
  const [gameState, setGameState] = useState<GamePublicState | null>(null);
  const [myColor, setMyColor] = useState<PlayerColor | null>(null);
  const [status, setStatus] = useState<'idle' | 'matchmaking' | 'connected' | 'disconnected'>('idle');

  useEffect(() => {
    // Generate a simple ID
    setClientId(Math.random().toString(36).substring(2, 10));
  }, []);

  const findMatch = useCallback(() => {
    if (!clientId) return;
    setStatus('matchmaking');
    
    const ws = new WebSocket(`ws://localhost:8000/ws/matchmake/${clientId}`);
    ws.onmessage = (event) => {
      const data = JSON.parse(event.data);
      if (data.type === 'match_found') {
        connectToGame(data.payload.game_id);
      }
    };
  }, [clientId]);

  const connectToGame = useCallback((gameId: string) => {
    if (!clientId) return;
    
    const ws = new WebSocket(`ws://localhost:8000/ws/game/${gameId}/${clientId}`);
    
    ws.onopen = () => {
      setStatus('connected');
      setSocket(ws);
    };

    ws.onmessage = (event) => {
      const data = JSON.parse(event.data);
      if (data.type === 'state_update') {
        setGameState(data.payload as GamePublicState);
      } else if (data.type === 'role_assigned') {
        setMyColor(data.payload.color as PlayerColor);
      }
    };

    ws.onclose = () => {
      setStatus('disconnected');
    };
  }, [clientId]);

  const submitPrompt = useCallback((prompt: string) => {
    if (socket && socket.readyState === WebSocket.OPEN) {
      socket.send(JSON.stringify({
        type: 'submit_prompt',
        payload: { prompt }
      }));
    }
  }, [socket]);

  const startSimulation = useCallback((pgn: string) => {
    if (socket && socket.readyState === WebSocket.OPEN) {
      socket.send(JSON.stringify({
        type: 'start_simulation',
        payload: { pgn }
      }));
    }
  }, [socket]);

  return { findMatch, gameState, myColor, status, submitPrompt, startSimulation, clientId };
}

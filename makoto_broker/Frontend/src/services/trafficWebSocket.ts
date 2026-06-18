// Traffic monitoring WebSocket service
import type { WebSocketMessage, TrafficMetrics } from '../types/traffic';

export class TrafficWebSocketService {
  private ws: WebSocket | null = null;
  private reconnectTimeout: NodeJS.Timeout | null = null;
  private reconnectAttempts = 0;
  private maxReconnectAttempts = 10;
  private reconnectDelay = 1000; // Start with 1 second
  private listeners: Map<string, Set<(data: any) => void>> = new Map();
  private isConnecting = false;
  private url: string;
  
  constructor() {
    // Get WebSocket URL from environment or use default
    const isDev = import.meta.env.DEV;
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    
    if (isDev) {
      // Development: connect to FastAPI backend on port 8080
      this.url = 'ws://localhost:8080/ws/traffic';
    } else if (import.meta.env.VITE_WS_URL) {
      // Use environment variable if provided
      this.url = import.meta.env.VITE_WS_URL;
    } else {
      // Production: use current host with appropriate protocol
      this.url = `${protocol}//${window.location.host}/ws/traffic`;
    }
  }
  
  connect(): void {
    if (this.ws?.readyState === WebSocket.OPEN || this.isConnecting) {
      return;
    }
    
    this.isConnecting = true;
    console.log('Connecting to traffic WebSocket:', this.url);
    
    try {
      this.ws = new WebSocket(this.url);
      
      this.ws.onopen = () => {
        console.log('Traffic WebSocket connected');
        this.isConnecting = false;
        this.reconnectAttempts = 0;
        this.reconnectDelay = 1000;
        this.emit('connected', null);
      };
      
      this.ws.onmessage = (event) => {
        try {
          const message: WebSocketMessage = JSON.parse(event.data);
          this.handleMessage(message);
        } catch (error) {
          console.error('Failed to parse WebSocket message:', error);
        }
      };
      
      this.ws.onerror = (error) => {
        console.error('Traffic WebSocket error:', error);
        this.isConnecting = false;
        this.emit('error', error);
      };
      
      this.ws.onclose = () => {
        console.log('Traffic WebSocket disconnected');
        this.isConnecting = false;
        this.emit('disconnected', null);
        this.scheduleReconnect();
      };
    } catch (error) {
      console.error('Failed to create WebSocket:', error);
      this.isConnecting = false;
      this.scheduleReconnect();
    }
  }
  
  private handleMessage(message: WebSocketMessage): void {
    // Emit message based on type
    switch (message.type) {
      case 'connected':
        console.log('Traffic WebSocket connection confirmed by server');
        this.emit('server_connected', message.data);
        break;
      case 'metrics':
        this.emit('metrics', message.data as TrafficMetrics);
        break;
      case 'summary':
        this.emit('summary', message.data);
        break;
      case 'alert':
        this.emit('alert', message.data);
        break;
      case 'ping':
        // Server ping, respond with pong
        this.send({ type: 'pong', timestamp: new Date().toISOString() });
        break;
      case 'pong':
        // Server acknowledged our ping
        console.debug('Received pong from server');
        break;
      case 'subscribed':
        console.log('Subscribed to traffic metrics:', message.data);
        break;
      default:
        console.warn('Unknown message type:', message.type);
    }
    
    // Also emit a generic message event
    this.emit('message', message);
  }
  
  private scheduleReconnect(): void {
    if (this.reconnectAttempts >= this.maxReconnectAttempts) {
      console.error('Max reconnection attempts reached');
      this.emit('max_reconnect_reached', null);
      return;
    }
    
    if (this.reconnectTimeout) {
      clearTimeout(this.reconnectTimeout);
    }
    
    this.reconnectAttempts++;
    const delay = Math.min(this.reconnectDelay * Math.pow(1.5, this.reconnectAttempts - 1), 30000);
    
    console.log(`Reconnecting in ${delay}ms (attempt ${this.reconnectAttempts}/${this.maxReconnectAttempts})`);
    
    this.reconnectTimeout = setTimeout(() => {
      this.connect();
    }, delay);
  }
  
  disconnect(): void {
    if (this.reconnectTimeout) {
      clearTimeout(this.reconnectTimeout);
      this.reconnectTimeout = null;
    }
    
    if (this.ws) {
      this.ws.close();
      this.ws = null;
    }
    
    this.listeners.clear();
  }
  
  send(data: any): void {
    if (this.ws?.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify(data));
    } else {
      console.warn('WebSocket is not connected');
    }
  }
  
  on(event: string, callback: (data: any) => void): () => void {
    if (!this.listeners.has(event)) {
      this.listeners.set(event, new Set());
    }
    
    this.listeners.get(event)!.add(callback);
    
    // Return unsubscribe function
    return () => {
      const callbacks = this.listeners.get(event);
      if (callbacks) {
        callbacks.delete(callback);
        if (callbacks.size === 0) {
          this.listeners.delete(event);
        }
      }
    };
  }
  
  private emit(event: string, data: any): void {
    const callbacks = this.listeners.get(event);
    if (callbacks) {
      callbacks.forEach(callback => {
        try {
          callback(data);
        } catch (error) {
          console.error(`Error in ${event} listener:`, error);
        }
      });
    }
  }
  
  get isConnected(): boolean {
    return this.ws?.readyState === WebSocket.OPEN;
  }
  
  get connectionState(): string {
    if (!this.ws) return 'disconnected';
    
    switch (this.ws.readyState) {
      case WebSocket.CONNECTING:
        return 'connecting';
      case WebSocket.OPEN:
        return 'connected';
      case WebSocket.CLOSING:
        return 'closing';
      case WebSocket.CLOSED:
        return 'disconnected';
      default:
        return 'unknown';
    }
  }
}

// Create singleton instance
export const trafficWebSocket = new TrafficWebSocketService();
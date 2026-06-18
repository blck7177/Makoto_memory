import { useAdminAuthStore } from '../stores/adminAuthStore';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8080';

interface BroadcastCreateData {
  title: string;
  content: string;
  priority: 'low' | 'normal' | 'high' | 'urgent';
  target_audience: 'all' | 'agents' | 'users' | 'containers';
  target_ids?: string[];
  scheduled_at?: string;
  expires_at?: string;
  metadata?: Record<string, any>;
}

interface BroadcastSendRequest {
  immediate: boolean;
  test_mode: boolean;
}

// Admin API (HMAC protected)
export const broadcastAdminAPI = {
  async create(data: BroadcastCreateData) {
    const adminStore = useAdminAuthStore.getState();
    const headers = adminStore.getAuthHeaders('POST', '/admin/broadcasts', data);

    const response = await fetch(`${API_BASE_URL}/admin/broadcasts`, {
      method: 'POST',
      headers: {
        ...headers,
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(data),
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Failed to create broadcast');
    }

    return response.json();
  },

  async getList(status?: string, targetAudience?: string) {
    const adminStore = useAdminAuthStore.getState();
    const params = new URLSearchParams();
    if (status) params.append('status', status);
    if (targetAudience) params.append('target_audience', targetAudience);

    const path = `/admin/broadcasts${params.toString() ? `?${params.toString()}` : ''}`;
    const headers = adminStore.getAuthHeaders('GET', '/admin/broadcasts');

    const response = await fetch(`${API_BASE_URL}${path}`, {
      method: 'GET',
      headers,
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Failed to fetch broadcasts');
    }

    return response.json();
  },

  async get(broadcastId: string) {
    const adminStore = useAdminAuthStore.getState();
    const headers = adminStore.getAuthHeaders('GET', `/admin/broadcasts/${broadcastId}`);

    const response = await fetch(`${API_BASE_URL}/admin/broadcasts/${broadcastId}`, {
      method: 'GET',
      headers,
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Failed to fetch broadcast');
    }

    return response.json();
  },

  async update(broadcastId: string, data: Partial<BroadcastCreateData>) {
    const adminStore = useAdminAuthStore.getState();
    const headers = adminStore.getAuthHeaders('PUT', `/admin/broadcasts/${broadcastId}`, data);

    const response = await fetch(`${API_BASE_URL}/admin/broadcasts/${broadcastId}`, {
      method: 'PUT',
      headers: {
        ...headers,
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(data),
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Failed to update broadcast');
    }

    return response.json();
  },

  async delete(broadcastId: string) {
    const adminStore = useAdminAuthStore.getState();
    const headers = adminStore.getAuthHeaders('DELETE', `/admin/broadcasts/${broadcastId}`);

    const response = await fetch(`${API_BASE_URL}/admin/broadcasts/${broadcastId}`, {
      method: 'DELETE',
      headers,
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Failed to delete broadcast');
    }

    return response.json();
  },

  async send(broadcastId: string, request: BroadcastSendRequest) {
    const adminStore = useAdminAuthStore.getState();
    const headers = adminStore.getAuthHeaders('POST', `/admin/broadcasts/${broadcastId}/send`, request);

    const response = await fetch(`${API_BASE_URL}/admin/broadcasts/${broadcastId}/send`, {
      method: 'POST',
      headers: {
        ...headers,
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(request),
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Failed to send broadcast');
    }

    return response.json();
  },

  async getStats(broadcastId: string) {
    const adminStore = useAdminAuthStore.getState();
    const headers = adminStore.getAuthHeaders('GET', `/admin/broadcasts/${broadcastId}/stats`);

    const response = await fetch(`${API_BASE_URL}/admin/broadcasts/${broadcastId}/stats`, {
      method: 'GET',
      headers,
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Failed to fetch statistics');
    }

    return response.json();
  },
};

// Client API (JWT protected)
export const broadcastClientAPI = {
  async getMyBroadcasts(token: string, status?: 'delivered' | 'read') {
    const params = new URLSearchParams();
    if (status) params.append('status', status);

    const path = `/client/broadcasts${params.toString() ? `?${params.toString()}` : ''}`;

    const response = await fetch(`${API_BASE_URL}${path}`, {
      method: 'GET',
      headers: {
        'Authorization': `Bearer ${token}`,
      },
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Failed to fetch broadcasts');
    }

    return response.json();
  },

  async getBroadcast(token: string, broadcastId: string) {
    const response = await fetch(`${API_BASE_URL}/client/broadcasts/${broadcastId}`, {
      method: 'GET',
      headers: {
        'Authorization': `Bearer ${token}`,
      },
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Failed to fetch broadcast');
    }

    return response.json();
  },

  async markAsRead(token: string, broadcastId: string) {
    const response = await fetch(`${API_BASE_URL}/client/broadcasts/${broadcastId}/read`, {
      method: 'POST',
      headers: {
        'Authorization': `Bearer ${token}`,
      },
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Failed to mark broadcast as read');
    }

    return response.json();
  },

  async markAllAsRead(token: string) {
    const response = await fetch(`${API_BASE_URL}/client/broadcasts/mark-all-read`, {
      method: 'POST',
      headers: {
        'Authorization': `Bearer ${token}`,
      },
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Failed to mark all broadcasts as read');
    }

    return response.json();
  },

  async getUnreadCount(token: string) {
    const response = await fetch(`${API_BASE_URL}/client/broadcasts/unread/count`, {
      method: 'GET',
      headers: {
        'Authorization': `Bearer ${token}`,
      },
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Failed to fetch unread count');
    }

    return response.json();
  },
};

// WebSocket connection for real-time broadcasts
export class BroadcastWebSocket {
  private ws: WebSocket | null = null;
  private userId: string;
  private token: string;
  private reconnectAttempts = 0;
  private maxReconnectAttempts = 5;
  private reconnectDelay = 1000;
  private pingInterval: NodeJS.Timeout | null = null;

  constructor(userId: string, token: string) {
    this.userId = userId;
    this.token = token;
  }

  connect(
    onMessage: (data: any) => void,
    onConnected?: () => void,
    onDisconnected?: () => void
  ) {
    const wsUrl = `${API_BASE_URL.replace('http', 'ws')}/ws/broadcast/${this.userId}?token=${this.token}`;

    try {
      this.ws = new WebSocket(wsUrl);

      this.ws.onopen = () => {
        console.log('Broadcast WebSocket connected');
        this.reconnectAttempts = 0;
        onConnected?.();

        // Start ping interval
        this.pingInterval = setInterval(() => {
          this.send({ type: 'ping' });
        }, 30000);
      };

      this.ws.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data);
          onMessage(data);
        } catch (err) {
          console.error('Failed to parse WebSocket message:', err);
        }
      };

      this.ws.onerror = (error) => {
        console.error('Broadcast WebSocket error:', error);
      };

      this.ws.onclose = () => {
        console.log('Broadcast WebSocket disconnected');
        onDisconnected?.();

        if (this.pingInterval) {
          clearInterval(this.pingInterval);
          this.pingInterval = null;
        }

        // Attempt to reconnect
        if (this.reconnectAttempts < this.maxReconnectAttempts) {
          this.reconnectAttempts++;
          setTimeout(() => {
            console.log(`Attempting to reconnect... (${this.reconnectAttempts}/${this.maxReconnectAttempts})`);
            this.connect(onMessage, onConnected, onDisconnected);
          }, this.reconnectDelay * this.reconnectAttempts);
        }
      };
    } catch (err) {
      console.error('Failed to create WebSocket connection:', err);
    }
  }

  send(data: any) {
    if (this.ws && this.ws.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify(data));
    }
  }

  disconnect() {
    if (this.pingInterval) {
      clearInterval(this.pingInterval);
      this.pingInterval = null;
    }

    if (this.ws) {
      this.ws.close();
      this.ws = null;
    }
  }

  getUnreadBroadcasts() {
    this.send({ type: 'get_unread' });
  }

  markAsRead(broadcastId: string) {
    this.send({ type: 'mark_read', broadcast_id: broadcastId });
  }
}
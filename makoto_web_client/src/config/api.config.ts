const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8080'
const WS_BASE_URL = import.meta.env.VITE_WS_BASE_URL || API_BASE_URL.replace(/^http/, 'ws')

export const API_CONFIG = {
  BASE_URL: API_BASE_URL,
  WS_URL: WS_BASE_URL,

  AUTH: {
    CHECK_USER: `${API_BASE_URL}/auth/check-user`,
    LOGIN: `${API_BASE_URL}/auth/login`,
    REGISTER: `${API_BASE_URL}/auth/register`,
    LOGOUT: `${API_BASE_URL}/auth/logout`,
    VALIDATE: `${API_BASE_URL}/auth/validate`,
    REFRESH: `${API_BASE_URL}/auth/refresh`,
  },

  USER: {
    GET: (userId: string) => `${API_BASE_URL}/users/${userId}`,
    REGISTER: `${API_BASE_URL}/users/register`,
  },

  CONVERSATION: {
    HISTORY: (userId: string, limit: number, offset: number) =>
      `${API_BASE_URL}/conversation/history/${userId}?limit=${limit}&offset=${offset}`,
  },

  PODCAST: {
    GENERATE: `${API_BASE_URL}/client/podcast/generate`,
    KEYWORDS: (userId: string) => `${API_BASE_URL}/client/podcast/keywords/${userId}`,
    RECENT: (userId: string, limit: number) =>
      `${API_BASE_URL}/client/podcast/recent?user_id=${userId}&limit=${limit}`,
    TASK: (executionId: string, userId: string) =>
      `${API_BASE_URL}/client/podcast/task/${executionId}?user_id=${userId}&include_audio_url=false`,
    AUDIO: (objectId: string, token?: string) => {
      const baseUrl = `${API_BASE_URL}/client/podcast/audio/${objectId}`
      return token ? `${baseUrl}?token=${encodeURIComponent(token)}` : baseUrl
    },
  },

  TASK: {
    RECENT_RESULTS: (userId: string, limit: number = 5) =>
      `${API_BASE_URL}/task/results/recent?user_id=${userId}&limit=${limit}`,
  },

  BROADCAST: {
    BASE: API_BASE_URL,
  },

  FEEDBACK: {
    BASE: API_BASE_URL,
  },
}

export default API_CONFIG
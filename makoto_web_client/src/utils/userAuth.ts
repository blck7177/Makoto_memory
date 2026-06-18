// User authentication and management utilities
import { API_CONFIG } from '../config/api.config'

const USERNAME_KEY = 'makoto_username'
const USER_ID_KEY = 'makoto_user_id'
const SESSION_KEY = 'makoto_session_id'

export type UserInfo = {
  userId: string
  username: string
}

// Get stored username
export function getStoredUsername(): string | null {
  return localStorage.getItem(USERNAME_KEY)
}

// Store username
export function storeUsername(username: string): void {
  localStorage.setItem(USERNAME_KEY, username)
  // Dispatch custom event for same-tab updates
  window.dispatchEvent(new Event('auth-change'))
}

// Get or create user ID (now includes username)
export async function getOrCreateUserInfo(username?: string): Promise<UserInfo> {
  console.log('[Makoto] getOrCreateUserInfo called with username:', username)
  console.log('[Makoto] Current localStorage state:', {
    storedUserId: localStorage.getItem(USER_ID_KEY),
    storedUsername: localStorage.getItem(USERNAME_KEY)
  })
  
  // Priority 1: For existing users, validate stored ID with broker
  const storedUserId = localStorage.getItem(USER_ID_KEY)
  const storedUsername = getStoredUsername()
  
  if (storedUserId && storedUsername && !username) {
    console.log('[Makoto] Found stored user data, validating with broker...')
    // Validate existing user with broker
    try {
      // Import AuthService to get headers
      const { AuthService } = await import('./auth')
      
      const response = await fetch(API_CONFIG.USER.GET(storedUserId), {
        headers: {
          ...AuthService.getAuthHeaders()
        }
      })
      if (response.ok) {
        const validatedUser = { userId: storedUserId, username: storedUsername }
        console.log('[Makoto] ✓ Validated stored user info:', validatedUser)
        return validatedUser
      } else {
        console.log('[Makoto] ✗ Stored user ID not found in broker (status:', response.status, '), will re-register')
        // Clear invalid stored data
        localStorage.removeItem(USER_ID_KEY)
      }
    } catch (error) {
      console.error('[Makoto] ✗ Failed to validate user:', error)
    }
  }
  
  // Priority 2: Register with broker to get proper UUID
  const usernameToRegister = username || storedUsername
  if (!usernameToRegister) {
    console.error('[Makoto] ✗ No username available for registration')
    throw new Error('Username required to create new user')
  }
  
  console.log('[Makoto] Registering with broker using username:', usernameToRegister)
  try {
    // Register with broker (will return existing user if username exists)
    const response = await fetch(API_CONFIG.USER.REGISTER, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ username: usernameToRegister })
    })
    
    if (!response.ok) {
      const errorText = await response.text()
      console.error('[Makoto] ✗ Registration failed:', response.status, errorText)
      throw new Error(`Registration failed: ${response.statusText}`)
    }
    
    const userData = await response.json()
    console.log('[Makoto] ✓ Broker response:', userData)
    
    // Store the broker-provided UUID
    localStorage.setItem(USER_ID_KEY, userData.id)
    storeUsername(usernameToRegister)
    
    const result = { userId: userData.id, username: usernameToRegister }
    console.log('[Makoto] ✓ Successfully registered/retrieved from broker:', result)
    console.log('[Makoto] Updated localStorage state:', {
      storedUserId: localStorage.getItem(USER_ID_KEY),
      storedUsername: localStorage.getItem(USERNAME_KEY)
    })
    return result
    
  } catch (error) {
    console.error('[Makoto] ✗ Failed to register with broker:', error)
    throw error // Don't fallback to local ID generation
  }
}

// Check if user is authenticated (has both username and user ID)
export function isAuthenticated(): boolean {
  const username = getStoredUsername()
  const userId = localStorage.getItem(USER_ID_KEY)
  return !!(username && userId)
}

// Logout - clear all stored data
export async function logout(): Promise<void> {
  // Clear auth data
  localStorage.removeItem(USERNAME_KEY)
  localStorage.removeItem(USER_ID_KEY)
  localStorage.removeItem(SESSION_KEY)
  
  // Clear persisted chat store
  localStorage.removeItem('makoto-chat-store')
  
  // Disconnect WebSocket if connected
  const { default: { disconnect } } = await import('../api/makotoApi')
  disconnect()
  
  console.log('[Makoto] User logged out, cleared all data')
  
  // Dispatch custom event for same-tab updates
  window.dispatchEvent(new Event('auth-change'))
}

// Get current session ID
export function getCurrentSessionId(): string | null {
  return localStorage.getItem(SESSION_KEY)
}

// Create new session ID for user
export function createSessionId(userId: string): string {
  const sessionId = `${userId}_${Date.now()}`
  localStorage.setItem(SESSION_KEY, sessionId)
  return sessionId
}

// Get or create session ID
export function getOrCreateSessionId(userId: string): string {
  const existingSessionId = localStorage.getItem(SESSION_KEY)
  if (existingSessionId && existingSessionId.startsWith(userId)) {
    console.log('[Makoto] Using existing session:', existingSessionId)
    return existingSessionId
  }
  console.log('[Makoto] Creating new session for user:', userId)
  return createSessionId(userId)
}

// Clear session (for logout)
export function clearSession(): void {
  localStorage.removeItem(SESSION_KEY)
  console.log('[Makoto] Session cleared')
}

// Clear invalid stored data (for debugging)
export function clearInvalidData(): void {
  // This function was clearing valid UUIDs from the broker
  // Commenting out for now since broker uses UUID format for user IDs
  // const storedUserId = localStorage.getItem(USER_ID_KEY)
  // if (storedUserId && /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(storedUserId)) {
  //   console.log('[Makoto] Clearing old UUID format user ID:', storedUserId)
  //   localStorage.removeItem(USER_ID_KEY)
  //   localStorage.removeItem(SESSION_KEY)
  // }
}
// Authentication service for the new auth system
import { API_CONFIG } from '../config/api.config'

const SESSION_KEY = 'makoto_session'
const USER_KEY = 'makoto_user'

export interface AuthResponse {
  access_token: string
  refresh_token: string
  token_type: string
  expires_in: number  // seconds
  user_id: string
  username: string
  email?: string
  is_new_user: boolean
}

export interface StoredSession {
  user_id: string
  username: string
  email?: string
  access_token: string
  refresh_token: string
  expires_at: string
}

export class AuthService {
  /**
   * Check if a user exists (registered or unrecognized)
   */
  static async checkUserStatus(identifier: string) {
    const response = await fetch(API_CONFIG.AUTH.CHECK_USER, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ identifier: identifier.trim() })
    })
    
    if (!response.ok) {
      throw new Error('Failed to check user status')
    }
    
    return response.json()
  }
  
  /**
   * Login with identifier and password
   */
  static async login(identifier: string, password: string, rememberMe: boolean = false): Promise<AuthResponse> {
    const response = await fetch(API_CONFIG.AUTH.LOGIN, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ 
        identifier: identifier.trim(), 
        password,
        remember_me: rememberMe 
      })
    })
    
    if (!response.ok) {
      const error = await response.json()
      throw new Error(error.detail || 'Login failed')
    }
    
    const authData = await response.json()
    this.saveSession(authData)
    return authData
  }
  
  /**
   * Register new user with invite code
   */
  static async register(
    identifier: string, 
    password: string, 
    passwordConfirm: string, 
    inviteCode: string,
    privacyConsent: boolean = false
  ): Promise<AuthResponse> {
    const response = await fetch(API_CONFIG.AUTH.REGISTER, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ 
        identifier: identifier.trim(), 
        password, 
        password_confirm: passwordConfirm, 
        invite_code: inviteCode.trim().toUpperCase(),
        privacy_consent: privacyConsent
      })
    })
    
    if (!response.ok) {
      const error = await response.json()
      throw new Error(error.detail || 'Registration failed')
    }
    
    const authData = await response.json()
    this.saveSession(authData)
    return authData
  }
  
  /**
   * Logout and invalidate session
   */
  static async logout(): Promise<void> {
    const session = this.getSession()
    
    if (session?.access_token) {
      try {
        await fetch(API_CONFIG.AUTH.LOGOUT, {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'Authorization': `Bearer ${session.access_token}`
          }
        })
      } catch (error) {
        console.error('Failed to logout from server:', error)
      }
    }
    
    this.clearSession()
  }
  
  /**
   * Validate current session with server
   */
  static async validateSession(): Promise<boolean> {
    const session = this.getSession()
    
    if (!session?.access_token) {
      return false
    }
    
    try {
      const response = await fetch(API_CONFIG.AUTH.VALIDATE, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${session.access_token}`
        }
      })
      
      if (!response.ok) {
        // If validation fails, still return true if session hasn't expired locally
        console.warn('Session validation failed with status:', response.status)
        
        // Check local expiry
        if (new Date(session.expires_at) > new Date()) {
          console.log('Session still valid locally, keeping auth')
          return true
        }
        
        return false
      }
      
      const data = await response.json()
      
      // Update expiry time if provided
      if (data.expires_at) {
        session.expires_at = data.expires_at
        this.saveSession(session)
      }
      
      return data.valid === true
    } catch (error) {
      console.error('Session validation error (server might be unavailable):', error)
      
      // If server is unavailable, check local expiry
      if (new Date(session.expires_at) > new Date()) {
        console.log('Server unavailable but session valid locally, keeping auth')
        return true
      }
      
      return false
    }
  }
  
  /**
   * Refresh the access token using refresh token
   */
  static async refreshToken(): Promise<boolean> {
    const session = this.getSession()
    
    if (!session?.refresh_token) {
      return false
    }
    
    try {
      const response = await fetch(API_CONFIG.AUTH.REFRESH, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ refresh_token: session.refresh_token })
      })
      
      if (!response.ok) {
        console.error('Token refresh failed with status:', response.status)
        return false
      }
      
      const data = await response.json()
      
      // Update the session with new access token
      session.access_token = data.access_token
      session.expires_at = new Date(Date.now() + data.expires_in * 1000).toISOString()
      
      localStorage.setItem(SESSION_KEY, JSON.stringify(session))
      
      console.log('Token refreshed successfully')
      return true
    } catch (error) {
      console.error('Token refresh error:', error)
      return false
    }
  }
  
  /**
   * Save session to localStorage
   */
  static saveSession(authData: AuthResponse | StoredSession): void {
    // Calculate expiry time if needed
    let expiresAt: string
    if ('expires_in' in authData) {
      // From login response - calculate expiry
      expiresAt = new Date(Date.now() + authData.expires_in * 1000).toISOString()
    } else {
      // From stored session
      expiresAt = authData.expires_at
    }
    
    const session: StoredSession = {
      user_id: authData.user_id,
      username: authData.username,
      email: authData.email,
      access_token: 'access_token' in authData ? authData.access_token : (authData as StoredSession).access_token,
      refresh_token: 'refresh_token' in authData ? authData.refresh_token : (authData as StoredSession).refresh_token,
      expires_at: expiresAt
    }
    
    localStorage.setItem(SESSION_KEY, JSON.stringify(session))
    
    // Also store user info separately for quick access
    localStorage.setItem(USER_KEY, JSON.stringify({
      user_id: authData.user_id,
      username: authData.username,
      email: authData.email
    }))
    
    // Dispatch event for other components
    window.dispatchEvent(new Event('auth-change'))
  }
  
  /**
   * Get current session from localStorage
   */
  static getSession(): StoredSession | null {
    const data = localStorage.getItem(SESSION_KEY)
    if (!data) return null
    
    try {
      const session = JSON.parse(data) as StoredSession
      
      // Check if expired
      if (new Date(session.expires_at) < new Date()) {
        this.clearSession()
        return null
      }
      
      return session
    } catch (error) {
      console.error('Failed to parse session:', error)
      this.clearSession()
      return null
    }
  }
  
  /**
   * Get current user info
   */
  static getCurrentUser(): { user_id: string; username: string; email?: string } | null {
    const data = localStorage.getItem(USER_KEY)
    if (!data) return null
    
    try {
      return JSON.parse(data)
    } catch {
      return null
    }
  }
  
  /**
   * Get the current access token
   */
  static getAccessToken(): string | null {
    const session = this.getSession()
    return session?.access_token || null
  }

  /**
   * Clear session from localStorage
   */
  static clearSession(): void {
    localStorage.removeItem(SESSION_KEY)
    localStorage.removeItem(USER_KEY)

    // Clear old format data if exists
    localStorage.removeItem('makoto_username')
    localStorage.removeItem('makoto_user_id')
    localStorage.removeItem('makoto_session_id')
    
    // Clear chat store
    localStorage.removeItem('makoto-chat-store')
    
    // Dispatch event
    window.dispatchEvent(new Event('auth-change'))
  }
  
  /**
   * Check if user is authenticated
   */
  static isAuthenticated(): boolean {
    const session = this.getSession()
    return session !== null
  }
  
  /**
   * Get auth headers for API requests
   */
  static getAuthHeaders(): Record<string, string> {
    const session = this.getSession()
    
    if (!session?.access_token) {
      return {}
    }
    
    return {
      'Authorization': `Bearer ${session.access_token}`
    }
  }
  
  /**
   * Migrate from old auth system if needed
   */
  static migrateFromOldAuth(): void {
    // Check for old format data
    const oldUsername = localStorage.getItem('makoto_username')
    const oldUserId = localStorage.getItem('makoto_user_id')
    
    if (oldUsername && oldUserId) {
      console.log('[Auth] Found old auth data, migration needed')
      // Old users will need to login with new system
      // Clear old data
      localStorage.removeItem('makoto_username')
      localStorage.removeItem('makoto_user_id')
      localStorage.removeItem('makoto_session_id')
    }
  }
}
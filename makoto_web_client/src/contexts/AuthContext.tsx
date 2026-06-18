import React, { createContext, useContext, useEffect, useState, useCallback } from 'react'
import { AuthService } from '../utils/auth'

interface AuthUser {
  user_id: string
  username: string
  email?: string
}

interface AuthContextType {
  user: AuthUser | null
  isLoading: boolean
  isAuthenticated: boolean
  login: (authData: any) => Promise<void>
  logout: () => Promise<void>
  checkAuth: () => Promise<void>
}

const AuthContext = createContext<AuthContextType | undefined>(undefined)

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null)
  const [isLoading, setIsLoading] = useState(true)
  const [isInitialized, setIsInitialized] = useState(false)

  // Check and validate authentication
  const checkAuth = useCallback(async () => {
    try {
      console.log('[AuthContext] Checking authentication...')
      
      // Migrate from old auth if needed
      AuthService.migrateFromOldAuth()
      
      // Check if we have stored credentials
      const isAuth = AuthService.isAuthenticated()
      
      if (!isAuth) {
        console.log('[AuthContext] No stored authentication')
        setUser(null)
        return
      }
      
      // Try to validate session with server
      try {
        const isValid = await AuthService.validateSession()
        
        if (!isValid) {
          console.log('[AuthContext] Session validation failed, but keeping local auth for retry')
          // Don't clear session immediately - the server might be temporarily unavailable
          // Still try to get user info from local storage
        }
      } catch (error) {
        console.log('[AuthContext] Session validation error (server might be down):', error)
        // Don't clear session on network errors
      }
      
      // Get user info
      const currentUser = AuthService.getCurrentUser()
      if (currentUser) {
        console.log('[AuthContext] User authenticated:', currentUser.username)
        setUser(currentUser)
      } else {
        console.log('[AuthContext] No user info found')
        setUser(null)
      }
    } catch (error) {
      console.error('[AuthContext] Auth check failed:', error)
      setUser(null)
    } finally {
      setIsLoading(false)
      setIsInitialized(true)
    }
  }, [])

  // Initialize auth on mount
  useEffect(() => {
    if (!isInitialized) {
      checkAuth()
    }
  }, [isInitialized, checkAuth])

  // Listen for auth changes (from other tabs or same tab)
  useEffect(() => {
    const handleAuthChange = () => {
      console.log('[AuthContext] Auth change detected')
      const currentUser = AuthService.getCurrentUser()
      setUser(currentUser)
    }

    // Listen for storage events (changes from other tabs)
    window.addEventListener('storage', handleAuthChange)
    // Custom event for same-tab updates
    window.addEventListener('auth-change', handleAuthChange)

    return () => {
      window.removeEventListener('storage', handleAuthChange)
      window.removeEventListener('auth-change', handleAuthChange)
    }
  }, [])

  // Login function
  const login = useCallback(async (_authData: any) => {
    console.log('[AuthContext] Login successful, updating user')
    // AuthService already saved the session
    const currentUser = AuthService.getCurrentUser()
    if (currentUser) {
      setUser(currentUser)
    }
  }, [])

  // Logout function
  const logout = useCallback(async () => {
    console.log('[AuthContext] Logging out')
    await AuthService.logout()
    setUser(null)
  }, [])

  const value = {
    user,
    isLoading,
    isAuthenticated: !!user,
    login,
    logout,
    checkAuth
  }

  return (
    <AuthContext.Provider value={value}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  const context = useContext(AuthContext)
  if (context === undefined) {
    throw new Error('useAuth must be used within an AuthProvider')
  }
  return context
}
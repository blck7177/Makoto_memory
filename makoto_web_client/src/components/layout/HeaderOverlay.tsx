import { Link, useLocation } from 'react-router-dom'
import { useState, useRef, useEffect, useCallback } from 'react'
import { cn } from '../../utils/cn'
import { ThemeToggle } from '../ui/ThemeToggle'
import { LanguageToggle } from '../ui/LanguageToggle'
import { Button } from '../ui/Button'
import { LogOut, User, ChevronDown, Home, Bell, Settings } from 'lucide-react'
import { useAuth } from '../../contexts/AuthContext'
import { useTranslation } from 'react-i18next'
import { BroadcastBell } from '../broadcast/BroadcastBell'
import { BroadcastDropdown } from '../broadcast/BroadcastDropdown'
import { SettingsPanel } from '../chat/SettingsPanel'
import { useChatStore } from '../../store/chatStore'

export function HeaderOverlay() {
  const location = useLocation()
  const { user, logout: authLogout } = useAuth()
  const { t, i18n } = useTranslation()
  const streaming = useChatStore(state => state.streaming)
  const [showDropdown, setShowDropdown] = useState(false)
  const [showBroadcastDropdown, setShowBroadcastDropdown] = useState(false)
  const [showSettingsPanel, setShowSettingsPanel] = useState(false)
  const [streamEnabled, setStreamEnabled] = useState(() => {
    // Load from localStorage, default to true
    const saved = localStorage.getItem('streamingEnabled')
    return saved !== null ? saved === 'true' : true
  })
  const dropdownRef = useRef<HTMLDivElement>(null)
  const buttonRef = useRef<HTMLButtonElement>(null)
  const broadcastBellRef = useRef<HTMLDivElement>(null)

  // Save to localStorage when streamEnabled changes
  const handleStreamChange = (enabled: boolean) => {
    setStreamEnabled(enabled)
    localStorage.setItem('streamingEnabled', String(enabled))
  }

  // Only show overlay in chat mode
  const isInChatMode = location.pathname === '/chat'

  // Close dropdown when clicking outside
  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      const target = event.target as Node
      if (
        dropdownRef.current &&
        !dropdownRef.current.contains(target) &&
        buttonRef.current &&
        !buttonRef.current.contains(target)
      ) {
        setShowDropdown(false)
      }

      // Close broadcast dropdown if clicking outside
      if (broadcastBellRef.current && !broadcastBellRef.current.contains(target)) {
        setShowBroadcastDropdown(false)
      }
    }

    const handleEscape = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        setShowDropdown(false)
        setShowBroadcastDropdown(false)
      }
    }

    if (isInChatMode) {
      document.addEventListener('mousedown', handleClickOutside)
      document.addEventListener('keydown', handleEscape)
      return () => {
        document.removeEventListener('mousedown', handleClickOutside)
        document.removeEventListener('keydown', handleEscape)
      }
    }
  }, [isInChatMode])

  const handleLogout = useCallback(async () => {
    try {
      await authLogout()
      // Let React handle the re-render
    } catch (error) {
      console.error('Logout failed:', error)
    }
  }, [authLogout])

  if (!isInChatMode) {
    return null
  }

  return (
    <div className="fixed top-0 left-0 right-0 z-[60] h-16 bg-background border-b">
      <div className="h-full max-w-screen-2xl mx-auto px-4">
        <div className="flex h-full items-center justify-center relative">
          {/* Centered Makoto Logo or Typing Status */}
          <Link to="/" className="font-bold text-xl">
            {streaming.isStreaming ? t('chat.typing') : 'Makoto'}
          </Link>

          {/* Right side controls */}
          <div className="absolute right-4 flex items-center">
            <div className="relative">
              <Button
                ref={buttonRef}
                variant="ghost"
                size="icon"
                onClick={() => setShowDropdown(!showDropdown)}
                aria-label={t('nav.menu')}
                aria-expanded={showDropdown}
                aria-haspopup="true"
              >
                <ChevronDown className={cn(
                  "h-4 w-4 transition-transform duration-200",
                  showDropdown && "rotate-180"
                )} />
              </Button>

              {/* Dropdown Menu */}
              {showDropdown && (
                <div
                  ref={dropdownRef}
                  className="absolute right-0 mt-2 w-64 rounded-lg shadow-lg bg-popover border animate-fade-in"
                  role="menu"
                  aria-orientation="vertical"
                >
                  <div className="py-1">
                    {user && (
                      <>
                        <div className="px-4 py-3 border-b">
                          <div className="flex items-center space-x-2">
                            <User className="h-4 w-4 text-muted-foreground" />
                            <span className="text-sm font-medium">{user.username}</span>
                          </div>
                        </div>
                        <button
                          onClick={() => {
                            setShowBroadcastDropdown(true)
                            setShowDropdown(false)
                          }}
                          className="w-full px-4 py-2.5 text-left text-sm hover:bg-muted/50 transition-colors flex items-center space-x-3"
                          role="menuitem"
                        >
                          <Bell className="h-4 w-4 text-muted-foreground" />
                          <span>{t('nav.notifications')}</span>
                        </button>
                      </>
                    )}
                    <Link
                      to="/"
                      onClick={() => setShowDropdown(false)}
                      className="block px-4 py-2.5 text-sm hover:bg-muted/50 transition-colors flex items-center space-x-3"
                      role="menuitem"
                    >
                      <Home className="h-4 w-4 text-muted-foreground" />
                      <span>{t('nav.home')}</span>
                    </Link>
                    <button
                      onClick={() => {
                        setShowSettingsPanel(true)
                        setShowDropdown(false)
                      }}
                      className="w-full px-4 py-2.5 text-left text-sm hover:bg-muted/50 transition-colors flex items-center space-x-3"
                      role="menuitem"
                    >
                      <Settings className="h-4 w-4 text-muted-foreground" />
                      <span>{t('nav.settings')}</span>
                    </button>
                    <div className="border-t my-1" />
                    <div className="px-4 py-2.5 flex items-center justify-between hover:bg-muted/50 transition-colors">
                      <span className="text-sm">{t('settings.theme')}</span>
                      <ThemeToggle />
                    </div>
                    <div className="px-4 py-2.5 flex items-center justify-between hover:bg-muted/50 transition-colors">
                      <span className="text-sm">{t('settings.language')}</span>
                      <LanguageToggle />
                    </div>
                    {user && (
                      <>
                        <div className="border-t my-1" />
                        <button
                          onClick={handleLogout}
                          className="w-full px-4 py-2.5 text-left text-sm hover:bg-muted/50 transition-colors text-destructive flex items-center space-x-3"
                          role="menuitem"
                        >
                          <LogOut className="h-4 w-4" />
                          <span>{t('nav.logout')}</span>
                        </button>
                      </>
                    )}
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>
      </div>

      {/* Broadcast Dropdown */}
      <div ref={broadcastBellRef}>
        <BroadcastDropdown
          isOpen={showBroadcastDropdown}
          onClose={() => setShowBroadcastDropdown(false)}
          anchorRef={broadcastBellRef}
        />
      </div>

      {/* Settings Panel */}
      <SettingsPanel
        isOpen={showSettingsPanel}
        onClose={() => setShowSettingsPanel(false)}
        streamEnabled={streamEnabled}
        onStreamChange={handleStreamChange}
      />
    </div>
  )
}
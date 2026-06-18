import { Link, useLocation, useNavigate } from 'react-router-dom'
import { useState, useRef, useEffect } from 'react'
import { cn } from '../../utils/cn'
import { ThemeToggle } from '../ui/ThemeToggle'
import { LanguageToggle } from '../ui/LanguageToggle'
import { Button } from '../ui/Button'
import { LogOut, User, Menu, X } from 'lucide-react'
import { useAuth } from '../../contexts/AuthContext'
import { useTranslation } from 'react-i18next'
import { BroadcastBell } from '../broadcast/BroadcastBell'
import { BroadcastDropdown } from '../broadcast/BroadcastDropdown'

export function Header() {
  const location = useLocation()
  const navigate = useNavigate()
  const { user, logout: authLogout } = useAuth()
  const { t } = useTranslation()
  const [showBroadcastDropdown, setShowBroadcastDropdown] = useState(false)
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false)
  const broadcastBellRef = useRef<HTMLElement>(null)

  // Close mobile menu on route change
  useEffect(() => {
    setMobileMenuOpen(false)
  }, [location.pathname])

  const navItems = [
    { name: t('nav.home'), path: '/' },
    { name: t('nav.whyMakoto'), path: '/why-makoto' },
    { name: t('nav.tryNow'), path: '/chat' },
  ]


  const handleLogout = async () => {
    await authLogout()
    navigate('/')
    window.location.reload()
  }

  return (
    <header className="sticky top-0 z-50 w-full border-b bg-background/95 backdrop-blur supports-[backdrop-filter]:bg-background/60">
      <div className="container mx-auto px-4">
        <div className="flex h-16 items-center justify-between">
          {/* Logo and Desktop Nav */}
          <div className="flex items-center">
            <Link to="/" className="font-bold text-xl">
              Makoto
            </Link>
            {/* Desktop Navigation */}
            <nav className="hidden md:flex items-center ml-6">
              <ul className="flex items-center space-x-6">
                {navItems.map((item) => (
                  <li key={item.path}>
                    <Link
                      to={item.path}
                      className={cn(
                        'text-sm font-medium transition-colors hover:text-primary',
                        location.pathname === item.path
                          ? 'text-foreground'
                          : 'text-muted-foreground'
                      )}
                    >
                      {item.name}
                    </Link>
                  </li>
                ))}
              </ul>
            </nav>
          </div>

          {/* Desktop Right Controls */}
          <div className="hidden md:flex items-center space-x-4">
            {user && (
              <>
                <div ref={broadcastBellRef as React.RefObject<HTMLDivElement>}>
                  <BroadcastBell
                    onClick={() => setShowBroadcastDropdown(!showBroadcastDropdown)}
                  />
                </div>
                <div className="flex items-center space-x-2">
                  <User className="h-4 w-4 text-muted-foreground" />
                  <span className="text-sm font-medium">{user.username}</span>
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={handleLogout}
                    className="ml-2"
                    title={t('nav.logout')}
                  >
                    <LogOut className="h-4 w-4" />
                  </Button>
                </div>
              </>
            )}
            <LanguageToggle />
            <ThemeToggle />
          </div>

          {/* Mobile Menu Button */}
          <Button
            variant="ghost"
            size="icon"
            className="md:hidden"
            onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
          >
            {mobileMenuOpen ? (
              <X className="h-5 w-5" />
            ) : (
              <Menu className="h-5 w-5" />
            )}
          </Button>
        </div>
      </div>

      {/* Mobile Menu */}
      {mobileMenuOpen && (
        <div className="md:hidden border-t bg-background">
          <nav className="container mx-auto px-4 py-4">
            <ul className="space-y-3">
              {navItems.map((item) => (
                <li key={item.path}>
                  <Link
                    to={item.path}
                    className={cn(
                      'block py-2 text-sm font-medium transition-colors hover:text-primary',
                      location.pathname === item.path
                        ? 'text-foreground'
                        : 'text-muted-foreground'
                    )}
                  >
                    {item.name}
                  </Link>
                </li>
              ))}
            </ul>

            {/* Mobile User Section */}
            {user && (
              <div className="mt-4 pt-4 border-t space-y-3">
                <div className="flex items-center justify-between">
                  <div className="flex items-center space-x-2">
                    <User className="h-4 w-4 text-muted-foreground" />
                    <span className="text-sm font-medium">{user.username}</span>
                  </div>
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={handleLogout}
                    title={t('nav.logout')}
                  >
                    <LogOut className="h-4 w-4" />
                  </Button>
                </div>
              </div>
            )}

            {/* Mobile Controls */}
            <div className="mt-4 pt-4 border-t flex items-center justify-between">
              <span className="text-sm text-muted-foreground">{t('settings.theme')}</span>
              <ThemeToggle />
            </div>
            <div className="mt-3 flex items-center justify-between">
              <span className="text-sm text-muted-foreground">{t('settings.language')}</span>
              <LanguageToggle />
            </div>
          </nav>
        </div>
      )}

      {/* Broadcast Dropdown */}
      <BroadcastDropdown
        isOpen={showBroadcastDropdown}
        onClose={() => setShowBroadcastDropdown(false)}
        anchorRef={broadcastBellRef}
      />
    </header>
  )
}
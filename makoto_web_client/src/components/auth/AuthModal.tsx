import { useState, useEffect } from 'react'
import { CheckCircle, AlertCircle, Eye, EyeOff } from 'lucide-react'
import { Button } from '../ui/Button'
import { cn } from '../../utils/cn'
import { useTranslation } from 'react-i18next'
import { useAuth } from '../../contexts/AuthContext'
import { PrivacyPolicyModal } from '../privacy/PrivacyPolicyModal'
import { API_CONFIG } from '../../config/api.config'
import type { AuthResponse } from '../../utils/auth'

type AuthStep = 'identifier' | 'password' | 'register'
type IdentifierStatus = 'registered' | 'unrecognized' | null

interface AuthModalProps {
  isOpen: boolean
  onSuccess: (authData: AuthResponse) => void | Promise<void>
}

export function AuthModal({ isOpen, onSuccess }: AuthModalProps) {
  const { t } = useTranslation()
  const { login: authLogin } = useAuth()
  const [step, setStep] = useState<AuthStep>('identifier')
  const [identifier, setIdentifier] = useState('')
  // const [identifierType, setIdentifierType] = useState<'username' | 'email'>('username')
  const [identifierStatus, setIdentifierStatus] = useState<IdentifierStatus>(null)
  const [displayName, setDisplayName] = useState<string>('')
  
  const [password, setPassword] = useState('')
  const [passwordConfirm, setPasswordConfirm] = useState('')
  const [inviteCode, setInviteCode] = useState('')
  const [privacyConsent, setPrivacyConsent] = useState(false)
  const [showPrivacyPolicy, setShowPrivacyPolicy] = useState(false)
  
  const [showPassword, setShowPassword] = useState(false)
  const [showPasswordConfirm, setShowPasswordConfirm] = useState(false)
  
  const [error, setError] = useState('')
  const [isLoading, setIsLoading] = useState(false)

  useEffect(() => {
    if (isOpen) {
      // Reset form when modal opens
      setStep('identifier')
      setIdentifier('')
      setPassword('')
      setPasswordConfirm('')
      setInviteCode('')
      setPrivacyConsent(false)
      setError('')
      setIsLoading(false)
      setIdentifierStatus(null)
      setShowPassword(false)
      setShowPasswordConfirm(false)
    }
  }, [isOpen])

  const checkUser = async () => {
    if (!identifier.trim()) {
      setError(t('auth.enterUsernameOrEmail'))
      return
    }

    setIsLoading(true)
    setError('')
    
    try {
      const response = await fetch(API_CONFIG.AUTH.CHECK_USER, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ identifier: identifier.trim() })
      })
      
      const data = await response.json()
      
      setIdentifierStatus(data.status)
      // setIdentifierType(data.identifier_type)
      setDisplayName(data.display_name || identifier)
      
      // Move to next step based on status
      setStep(data.status === 'registered' ? 'password' : 'register')
    } catch (err) {
      setError(t('auth.checkUserError'))
      console.error('Check user error:', err)
    } finally {
      setIsLoading(false)
    }
  }

  const handleLogin = async () => {
    if (!password) {
      setError(t('auth.enterYourPassword'))
      return
    }

    setIsLoading(true)
    setError('')
    
    try {
      // Import AuthService at the top of the file
      const { AuthService } = await import('../../utils/auth')
      
      const authData = await AuthService.login(
        identifier.trim(),
        password,
        false // remember_me
      )
      
      // Update auth context
      await authLogin(authData)
      
      await onSuccess(authData)
    } catch (err: any) {
      setError(err.message || t('auth.loginFailed'))
      console.error('Login error:', err)
    } finally {
      setIsLoading(false)
    }
  }

  const handleRegister = async () => {
    // Validation
    if (!password || !passwordConfirm || !inviteCode) {
      setError(t('auth.fillAllFields'))
      return
    }
    
    if (!privacyConsent) {
      setError(t('auth.mustAcceptPrivacy'))
      return
    }
    
    if (password !== passwordConfirm) {
      setError(t('auth.passwordsNotMatch'))
      return
    }
    
    if (password.length < 8) {
      setError(t('auth.passwordTooShort'))
      return
    }
    
    // Format invite code
    const formattedCode = inviteCode.trim().toUpperCase()
    if (!/^MKTO-[A-Z0-9]{4}-[A-Z0-9]{4}$/.test(formattedCode)) {
      setError(t('auth.invalidInviteCode'))
      return
    }

    setIsLoading(true)
    setError('')
    
    try {
      // Import AuthService at the top of the file
      const { AuthService } = await import('../../utils/auth')
      
      const authData = await AuthService.register(
        identifier.trim(),
        password,
        passwordConfirm,
        formattedCode,
        privacyConsent
      )
      
      // Update auth context
      await authLogin(authData)
      
      await onSuccess(authData)
    } catch (err: any) {
      setError(err.message || t('auth.registrationFailed'))
      console.error('Registration error:', err)
    } finally {
      setIsLoading(false)
    }
  }

  const formatInviteCode = (value: string) => {
    // Remove all non-alphanumeric characters
    const cleaned = value.toUpperCase().replace(/[^A-Z0-9]/g, '')
    
    // Add hyphens at appropriate positions
    if (cleaned.length <= 4) {
      return cleaned
    } else if (cleaned.length <= 8) {
      return `${cleaned.slice(0, 4)}-${cleaned.slice(4)}`
    } else {
      return `${cleaned.slice(0, 4)}-${cleaned.slice(4, 8)}-${cleaned.slice(8, 12)}`
    }
  }

  if (!isOpen) return null

  return (
    <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50">
      <div className="bg-background rounded-lg p-6 w-full max-w-md">
        {/* Step 1: Enter Identifier */}
        {step === 'identifier' && (
          <>
            <h2 className="text-xl font-semibold mb-2">{t('auth.welcome')}</h2>
            <p className="text-sm text-muted-foreground mb-6">
              {t('auth.enterCredentials')}
            </p>
            
            <form onSubmit={(e) => { e.preventDefault(); checkUser() }} className="space-y-4">
              <div>
                <input
                  type="text"
                  value={identifier}
                  onChange={(e) => {
                    setIdentifier(e.target.value)
                    setError('')
                  }}
                  placeholder={t('auth.usernameOrEmail')}
                  className="w-full px-4 py-2 border rounded-lg bg-background focus:outline-none focus:ring-2 focus:ring-ring"
                  autoFocus
                  disabled={isLoading}
                />
                {error && (
                  <p className="text-sm text-red-500 mt-1 flex items-center gap-1">
                    <AlertCircle size={14} />
                    {error}
                  </p>
                )}
              </div>
              
              <Button
                type="submit"
                className="w-full"
                disabled={!identifier.trim() || isLoading}
              >
                {isLoading ? t('auth.checking') : t('auth.continue')}
              </Button>
            </form>
          </>
        )}

        {/* Step 2: Password for Existing User */}
        {step === 'password' && identifierStatus === 'registered' && (
          <>
            <h2 className="text-xl font-semibold mb-2">{t('auth.welcomeBack')}</h2>
            <p className="text-sm text-muted-foreground mb-6">
              {t('auth.enterPassword')} <span className="font-medium">{displayName}</span>
            </p>
            
            <form onSubmit={(e) => { e.preventDefault(); handleLogin() }} className="space-y-4">
              <div className="relative">
                <input
                  type={showPassword ? 'text' : 'password'}
                  value={password}
                  onChange={(e) => {
                    setPassword(e.target.value)
                    setError('')
                  }}
                  placeholder={t('auth.password')}
                  className="w-full px-4 py-2 pr-10 border rounded-lg bg-background focus:outline-none focus:ring-2 focus:ring-ring"
                  autoFocus
                  disabled={isLoading}
                />
                <button
                  type="button"
                  onClick={() => setShowPassword(!showPassword)}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-muted-foreground hover:text-foreground"
                >
                  {showPassword ? <EyeOff size={18} /> : <Eye size={18} />}
                </button>
                {error && (
                  <p className="text-sm text-red-500 mt-1 flex items-center gap-1">
                    <AlertCircle size={14} />
                    {error}
                  </p>
                )}
              </div>
              
              <div className="space-y-2">
                <Button
                  type="submit"
                  className="w-full"
                  disabled={!password || isLoading}
                >
                  {isLoading ? t('auth.signingIn') : t('auth.signIn')}
                </Button>
                
                <Button
                  type="button"
                  variant="ghost"
                  className="w-full"
                  onClick={() => {
                    setStep('identifier')
                    setPassword('')
                    setError('')
                  }}
                  disabled={isLoading}
                >
                  {t('auth.useDifferentAccount')}
                </Button>
              </div>
            </form>
          </>
        )}

        {/* Step 3: Register New User */}
        {step === 'register' && identifierStatus === 'unrecognized' && (
          <>
            <h2 className="text-xl font-semibold mb-2">{t('auth.createAccount')}</h2>
            <p className="text-sm text-muted-foreground mb-6">
              {t('auth.newAccountFor')} <span className="font-medium">{identifier}</span>
            </p>
            
            <form onSubmit={(e) => { e.preventDefault(); handleRegister() }} className="space-y-4">
              <div className="relative">
                <input
                  type={showPassword ? 'text' : 'password'}
                  value={password}
                  onChange={(e) => {
                    setPassword(e.target.value)
                    setError('')
                  }}
                  placeholder={t('auth.passwordMin')}
                  className="w-full px-4 py-2 pr-10 border rounded-lg bg-background focus:outline-none focus:ring-2 focus:ring-ring"
                  autoFocus
                  disabled={isLoading}
                />
                <button
                  type="button"
                  onClick={() => setShowPassword(!showPassword)}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-muted-foreground hover:text-foreground"
                >
                  {showPassword ? <EyeOff size={18} /> : <Eye size={18} />}
                </button>
              </div>
              
              <div className="relative">
                <input
                  type={showPasswordConfirm ? 'text' : 'password'}
                  value={passwordConfirm}
                  onChange={(e) => {
                    setPasswordConfirm(e.target.value)
                    setError('')
                  }}
                  placeholder={t('auth.confirmPassword')}
                  className={cn(
                    "w-full px-4 py-2 pr-10 border rounded-lg bg-background focus:outline-none focus:ring-2 focus:ring-ring",
                    passwordConfirm && password !== passwordConfirm && "border-red-500"
                  )}
                  disabled={isLoading}
                />
                <button
                  type="button"
                  onClick={() => setShowPasswordConfirm(!showPasswordConfirm)}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-muted-foreground hover:text-foreground"
                >
                  {showPasswordConfirm ? <EyeOff size={18} /> : <Eye size={18} />}
                </button>
                {passwordConfirm && password !== passwordConfirm && (
                  <p className="text-sm text-red-500 mt-1">{t('auth.passwordsNotMatch')}</p>
                )}
              </div>
              
              <div>
                <input
                  type="text"
                  value={inviteCode}
                  onChange={(e) => {
                    const formatted = formatInviteCode(e.target.value)
                    if (formatted.length <= 14) { // MKTO-XXXX-XXXX
                      setInviteCode(formatted)
                      setError('')
                    }
                  }}
                  placeholder={t('auth.inviteCode')}
                  className="w-full px-4 py-2 border rounded-lg bg-background focus:outline-none focus:ring-2 focus:ring-ring font-mono"
                  disabled={isLoading}
                />
                {inviteCode && inviteCode.length === 14 && (
                  <p className="text-sm text-green-500 mt-1 flex items-center gap-1">
                    <CheckCircle size={14} />
                    {t('auth.validFormat')}
                  </p>
                )}
              </div>
              
              <div className="flex items-start gap-2">
                <input
                  type="checkbox"
                  id="privacy-consent"
                  checked={privacyConsent}
                  onChange={(e) => {
                    setPrivacyConsent(e.target.checked)
                    setError('')
                  }}
                  className="mt-1 w-4 h-4 text-primary border-gray-300 rounded focus:ring-primary"
                  disabled={isLoading}
                />
                <label htmlFor="privacy-consent" className="text-sm text-muted-foreground">
                  {t('auth.privacyConsentText')}{' '}
                  <button
                    type="button"
                    onClick={() => setShowPrivacyPolicy(true)}
                    className="text-primary hover:underline"
                  >
                    {t('auth.privacyPolicy')}
                  </button>
                </label>
              </div>
              
              {error && (
                <p className="text-sm text-red-500 flex items-center gap-1">
                  <AlertCircle size={14} />
                  {error}
                </p>
              )}
              
              <div className="space-y-2">
                <Button
                  type="submit"
                  className="w-full"
                  disabled={
                    !password || 
                    !passwordConfirm || 
                    !inviteCode || 
                    !privacyConsent ||
                    password !== passwordConfirm ||
                    inviteCode.length !== 14 ||
                    isLoading
                  }
                >
                  {isLoading ? t('auth.creatingAccount') : t('auth.createAccount')}
                </Button>
                
                <Button
                  type="button"
                  variant="ghost"
                  className="w-full"
                  onClick={() => {
                    setStep('identifier')
                    setPassword('')
                    setPasswordConfirm('')
                    setInviteCode('')
                    setPrivacyConsent(false)
                    setError('')
                  }}
                  disabled={isLoading}
                >
                  {t('auth.back')}
                </Button>
              </div>
            </form>
          </>
        )}
      </div>
      
      <PrivacyPolicyModal 
        isOpen={showPrivacyPolicy}
        onClose={() => setShowPrivacyPolicy(false)}
      />
    </div>
  )
}
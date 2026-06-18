import { useState, useEffect } from 'react'
import { Button } from '../ui/Button'

interface UsernameModalProps {
  isOpen: boolean
  onSubmit: (username: string) => void | Promise<void>
}

export function UsernameModal({ isOpen, onSubmit }: UsernameModalProps) {
  const [username, setUsername] = useState('')
  const [error, setError] = useState('')
  const [isSubmitting, setIsSubmitting] = useState(false)

  useEffect(() => {
    if (isOpen) {
      setUsername('')
      setError('')
      setIsSubmitting(false)
    }
  }, [isOpen])

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    
    const trimmedUsername = username.trim()
    if (!trimmedUsername) {
      setError('Please enter a username')
      return
    }
    
    if (trimmedUsername.length < 3) {
      setError('Username must be at least 3 characters')
      return
    }
    
    if (trimmedUsername.length > 20) {
      setError('Username must be less than 20 characters')
      return
    }
    
    if (!/^[a-zA-Z0-9_-]+$/.test(trimmedUsername)) {
      setError('Username can only contain letters, numbers, underscores, and hyphens')
      return
    }
    
    setIsSubmitting(true)
    try {
      await onSubmit(trimmedUsername)
    } catch (err) {
      setError('Failed to register. Please try again.')
      setIsSubmitting(false)
    }
  }

  if (!isOpen) return null

  return (
    <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50">
      <div className="bg-background rounded-lg p-6 w-full max-w-md">
        <h2 className="text-xl font-semibold mb-4">Welcome to Makoto Chat</h2>
        <p className="text-sm text-muted-foreground mb-6">
          Please enter a username to continue
        </p>
        
        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <input
              type="text"
              value={username}
              onChange={(e) => {
                setUsername(e.target.value)
                setError('')
              }}
              placeholder="Enter your username"
              className="w-full px-4 py-2 border rounded-lg bg-background focus:outline-none focus:ring-2 focus:ring-ring"
              autoFocus
            />
            {error && (
              <p className="text-sm text-red-500 mt-1">{error}</p>
            )}
          </div>
          
          <Button
            type="submit"
            className="w-full"
            disabled={!username.trim() || isSubmitting}
          >
            {isSubmitting ? 'Registering...' : 'Continue'}
          </Button>
        </form>
      </div>
    </div>
  )
}
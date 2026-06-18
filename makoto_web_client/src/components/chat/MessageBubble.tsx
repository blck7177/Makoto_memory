import { cn } from '../../utils/cn'
import { type Message } from '../../store/chatStore'
import { Volume2, Pause } from 'lucide-react'
import { useState, useRef, useEffect } from 'react'
import { FeedbackButton } from './FeedbackButton'
import { FeedbackDialog } from './FeedbackDialog'
import { getAudioManager } from '../../lib/audio/AudioManager'

interface MessageBubbleProps {
  message: Message
  isAvatarActive?: boolean  // Whether AvatarOverlay or AvatarPanel is open
}

export function MessageBubble({ message, isAvatarActive = false }: MessageBubbleProps) {
  const isUser = message.role === 'user'
  const [isPlaying, setIsPlaying] = useState(false)
  const [showFeedbackDialog, setShowFeedbackDialog] = useState(false)
  const audioManager = getAudioManager()

  // Poll AudioManager playing state for this message
  useEffect(() => {
    const interval = setInterval(() => {
      const managerPlaying = audioManager.getIsPlaying()
      setIsPlaying(managerPlaying)
    }, 200) // Check every 200ms

    return () => clearInterval(interval)
  }, [audioManager])

  const handleAudioPlay = async () => {
    if (!message.audioUrl) {
      console.error('[MessageBubble] No audioUrl available for message:', message.id)
      return
    }

    // Parse the audio data - it's now a JSON array of sentences
    let audioSentences: Array<{idx: number, data: string}> = []
    try {
      // Check if it's the new format (JSON) or old format (data URL)
      if (message.audioUrl.startsWith('[')) {
        audioSentences = JSON.parse(message.audioUrl)
        console.log('[MessageBubble] Parsed', audioSentences.length, 'audio sentences')
      } else if (message.audioUrl.startsWith('data:')) {
        // Fallback for old format - single audio
        const base64Data = message.audioUrl.replace(/^data:audio\/[^;]+;base64,/, '')
        audioSentences = [{idx: 0, data: base64Data}]
        console.log('[MessageBubble] Using legacy single audio format')
      } else {
        console.error('[MessageBubble] Unknown audio format')
        return
      }
    } catch (e) {
      console.error('[MessageBubble] Failed to parse audio data:', e)
      return
    }

    if (audioSentences.length === 0) {
      console.error('[MessageBubble] No audio sentences found')
      return
    }

    if (isPlaying) {
      // Stop playback
      console.log('[MessageBubble] Stopping audio playback')
      audioManager.stop()
      setIsPlaying(false)
    } else {
      // Start playback using AudioManager
      console.log('[MessageBubble] Starting audio playback via AudioManager')
      setIsPlaying(true)
      await audioManager.playHistoryMessage(audioSentences, message.id)
    }
  }

  return (
    <div
      className={cn(
        'flex gap-3 animate-fade-in',
        isUser ? 'flex-row-reverse' : 'flex-row'
      )}
    >
      {/* Only show avatar for assistant messages */}
      {!isUser && (
        <div className="flex h-8 w-8 shrink-0 select-none items-center justify-center rounded-full overflow-hidden">
          <img
            src="/headshot.png"
            alt="AI Avatar"
            className="w-full h-full object-cover"
          />
        </div>
      )}
      <div
        className={cn(
          'flex max-w-[80%] flex-col gap-2 rounded-lg px-4 py-2',
          isUser
            ? 'bg-primary text-primary-foreground'
            : message.isTaskFollowup
              ? 'bg-accent border-l-4 border-primary'
              : 'bg-muted'
        )}
      >
        {/* Task completion indicator */}
        {message.isTaskFollowup && (
          <div className="flex items-center gap-1 text-xs text-muted-foreground mb-1">
            <span>✓</span>
            <span>任务完成</span>
          </div>
        )}

        <p className="text-sm whitespace-pre-wrap break-words">{message.content}</p>
        
        {/* Audio playback button for messages with TTS */}
        {message.audioUrl && message.voiceResponse && !isUser && (
          <div className="relative">
            <button
              onClick={handleAudioPlay}
              disabled={isAvatarActive}
              className={cn(
                "flex items-center gap-2 px-3 py-1.5 rounded-full transition-colors",
                isAvatarActive
                  ? "bg-background/10 opacity-50 cursor-not-allowed"
                  : "bg-background/20 hover:bg-background/30"
              )}
              aria-label={isPlaying ? "Pause audio" : "Play audio"}
              title={isAvatarActive ? "Avatar mode is using audio" : undefined}
            >
              {isPlaying ? (
                <Pause className="h-4 w-4" />
              ) : (
                <Volume2 className="h-4 w-4" />
              )}
              <span className="text-xs font-medium">
                {isPlaying ? 'Pause' : isAvatarActive ? 'Avatar Active' : 'Play Audio'}
              </span>
            </button>
          </div>
        )}
        
        <div className="flex items-center justify-between gap-2">
          <span className="text-xs opacity-70">
            {(() => {
              const date = message.timestamp instanceof Date ? message.timestamp : new Date(message.timestamp)
              // Use 12-hour format with AM/PM
              return date.toLocaleTimeString('en-US', {
                hour: 'numeric',
                minute: '2-digit',
                hour12: true
              })
            })()}
          </span>

          {/* Feedback button for assistant messages with conversation ID */}
          {!isUser && message.conversationId && (
            <FeedbackButton
              conversationId={message.conversationId}
              onDetailedFeedback={() => setShowFeedbackDialog(true)}
            />
          )}
        </div>
      </div>

      {/* Feedback Dialog */}
      {!isUser && message.conversationId && (
        <FeedbackDialog
          isOpen={showFeedbackDialog}
          onClose={() => setShowFeedbackDialog(false)}
          conversationId={message.conversationId}
        />
      )}
    </div>
  )
}
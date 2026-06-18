import { useTranslation } from 'react-i18next'
import { cn } from '../../utils/cn'

export function TypingBubble() {
  const { t } = useTranslation()

  return (
    <div className={cn('flex gap-3 animate-fade-in')}>
      {/* Avatar - same as MessageBubble */}
      <div className="flex h-8 w-8 shrink-0 select-none items-center justify-center rounded-full overflow-hidden">
        <img
          src="/headshot.png"
          alt="AI Avatar"
          className="w-full h-full object-cover"
        />
      </div>

      {/* Typing bubble - same style as assistant message */}
      <div className="flex max-w-[80%] flex-col gap-2 rounded-lg px-4 py-2 bg-muted">
        <div className="flex items-center gap-1">
          <span className="text-sm">
            {t('chat.typing')}
          </span>
          {/* Animated dots */}
          <span className="inline-flex gap-0.5">
            <span className="inline-block w-1.5 h-1.5 bg-current rounded-full animate-bounce opacity-60" style={{ animationDelay: '0ms' }}></span>
            <span className="inline-block w-1.5 h-1.5 bg-current rounded-full animate-bounce opacity-60" style={{ animationDelay: '150ms' }}></span>
            <span className="inline-block w-1.5 h-1.5 bg-current rounded-full animate-bounce opacity-60" style={{ animationDelay: '300ms' }}></span>
          </span>
        </div>
      </div>
    </div>
  )
}
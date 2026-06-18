import { useState } from 'react'
import { X } from 'lucide-react'
import { Button } from '../ui/Button'
import { useTranslation } from 'react-i18next'
import ReactMarkdown from 'react-markdown'
import { PRIVACY_POLICY_CONTENT } from './PrivacyPolicy'

interface PrivacyPolicyModalProps {
  isOpen: boolean
  onClose: () => void
}

export function PrivacyPolicyModal({ isOpen, onClose }: PrivacyPolicyModalProps) {
  const { t } = useTranslation()
  const [isAtBottom, setIsAtBottom] = useState(false)

  const handleScroll = (e: React.UIEvent<HTMLDivElement>) => {
    const element = e.currentTarget
    const threshold = 50
    const position = element.scrollHeight - element.scrollTop - element.clientHeight
    setIsAtBottom(position < threshold)
  }

  if (!isOpen) return null

  return (
    <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-[60]">
      <div className="bg-background rounded-lg w-full max-w-4xl max-h-[90vh] flex flex-col">
        <div className="flex items-center justify-between p-6 border-b">
          <h2 className="text-xl font-semibold">{t('privacy.title')}</h2>
          <button
            onClick={onClose}
            className="p-2 hover:bg-muted rounded-lg transition-colors"
            aria-label={t('common.close')}
          >
            <X size={20} />
          </button>
        </div>
        
        <div 
          className="flex-1 overflow-y-auto p-6"
          onScroll={handleScroll}
        >
          <div className="prose prose-sm dark:prose-invert max-w-none">
            <ReactMarkdown>{PRIVACY_POLICY_CONTENT}</ReactMarkdown>
          </div>
        </div>
        
        <div className="flex justify-between items-center p-6 border-t">
          <div className="text-sm text-muted-foreground">
            {!isAtBottom && t('privacy.scrollToRead')}
          </div>
          <Button onClick={onClose}>
            {t('common.close')}
          </Button>
        </div>
      </div>
    </div>
  )
}
import { cn } from '../../utils/cn'
import { X } from 'lucide-react'
import { Button } from '../ui/Button'
import { Switch } from '../ui/Switch'
import { createPortal } from 'react-dom'
import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'

interface SettingsPanelProps {
  isOpen: boolean
  onClose: () => void
  streamEnabled: boolean
  onStreamChange: (enabled: boolean) => void
  className?: string
}

export function SettingsPanel({
  isOpen,
  onClose,
  streamEnabled,
  onStreamChange,
  className
}: SettingsPanelProps) {
  const [mounted, setMounted] = useState(false)
  const { t } = useTranslation()

  useEffect(() => {
    setMounted(true)
    return () => setMounted(false)
  }, [])

  if (!mounted) return null

  const panel = (
    <div
      className={cn(
        'fixed z-[70] bg-card shadow-xl transition-transform duration-300',
        className
      )}
      style={{
        position: 'fixed',
        right: 0,
        top: 0,
        height: '100vh',
        width: window.innerWidth < 640 ? '100%' : '380px',
        transform: isOpen ? 'translateX(0)' : 'translateX(100%)',
        borderLeft: isOpen && window.innerWidth >= 640 ? '1px solid var(--border)' : 'none'
      }}
    >

      {/* Header */}
      <div className="p-4 border-b flex items-center justify-between">
        <h3 className="font-semibold">{t('nav.settings')}</h3>
        <Button
          variant="ghost"
          size="icon"
          onClick={onClose}
          className="h-8 w-8"
        >
          <X className="h-4 w-4" />
        </Button>
      </div>

      {/* Settings Content */}
      <div className="p-6 space-y-6">
        {/* Stream Setting */}
        <div className="space-y-4">
          <div className="flex items-center justify-between">
            <div className="space-y-1">
              <label htmlFor="stream-mode" className="text-sm font-medium">
                {t('settings.streamMode')}
              </label>
              <p className="text-xs text-muted-foreground">
                {t('settings.streamModeDesc')}
              </p>
            </div>
            <Switch
              id="stream-mode"
              checked={streamEnabled}
              onCheckedChange={onStreamChange}
            />
          </div>
        </div>

        {/* Divider */}
        <div className="border-t pt-4">
          <p className="text-xs text-muted-foreground">
            {t('settings.moreSettingsPlaceholder')}
          </p>
        </div>
      </div>
    </div>
  )

  return createPortal(panel, document.body)
}
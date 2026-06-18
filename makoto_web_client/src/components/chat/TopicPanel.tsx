import { cn } from '../../utils/cn'
import { X, TrendingUp, Heart, Podcast } from 'lucide-react'
import { Button } from '../ui/Button'
import { createPortal } from 'react-dom'
import { useEffect, useState } from 'react'

interface TopicPanelProps {
  isOpen: boolean
  onClose: () => void
  onTopicSelect: (topic: 'finance' | 'health' | 'podcast') => void
  className?: string
}

interface TopicCard {
  id: 'finance' | 'health' | 'podcast'
  title: string
  subtitle: string
  icon: React.ComponentType<{ className?: string }>
  gradient: string
  description: string
}

const topics: TopicCard[] = [
  {
    id: 'finance',
    title: '个人财物',
    subtitle: 'Personal Finance',
    icon: TrendingUp,
    gradient: 'from-emerald-500 to-teal-600',
    description: '智能分析您的消费习惯，管理预算，追踪投资收益'
  },
  {
    id: 'health',
    title: '个人健康',
    subtitle: 'Personal Health',
    icon: Heart,
    gradient: 'from-rose-500 to-pink-600',
    description: '监控健康指标，制定运动计划，营养分析与建议'
  },
  {
    id: 'podcast',
    title: '个人播客',
    subtitle: 'Personal Podcast',
    icon: Podcast,
    gradient: 'from-purple-500 to-indigo-600',
    description: '创建个性化播客内容，语音记录，智能剪辑'
  }
]

export function TopicPanel({ isOpen, onClose, onTopicSelect, className }: TopicPanelProps) {
  const [mounted, setMounted] = useState(false)
  const [selectedTopic, setSelectedTopic] = useState<string | null>(null)

  useEffect(() => {
    setMounted(true)
    return () => setMounted(false)
  }, [])

  const handleTopicClick = (topicId: 'finance' | 'health' | 'podcast') => {
    setSelectedTopic(topicId)
    // Add a small delay for visual feedback
    setTimeout(() => {
      onTopicSelect(topicId)
      setSelectedTopic(null)
    }, 150)
  }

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
        <h3 className="font-semibold">主题选择</h3>
        <Button
          variant="ghost"
          size="icon"
          onClick={onClose}
          className="h-8 w-8"
        >
          <X className="h-4 w-4" />
        </Button>
      </div>
      
      {/* Topic Cards */}
      <div className="p-6 space-y-4 overflow-y-auto" style={{ height: 'calc(100vh - 80px)' }}>
        {topics.map((topic) => {
          const IconComponent = topic.icon
          const isSelected = selectedTopic === topic.id
          
          return (
            <div
              key={topic.id}
              className={cn(
                'relative overflow-hidden rounded-xl border transition-all duration-200 cursor-pointer group',
                'hover:shadow-lg hover:shadow-primary/10 hover:-translate-y-1',
                isSelected && 'scale-95 shadow-inner'
              )}
              onClick={() => handleTopicClick(topic.id)}
            >
              {/* Gradient Background */}
              <div className={cn(
                'absolute inset-0 bg-gradient-to-br opacity-5 group-hover:opacity-10 transition-opacity',
                topic.gradient
              )} />
              
              {/* Content */}
              <div className="relative p-5">
                <div className="flex items-start gap-4">
                  <div className={cn(
                    'p-3 rounded-lg bg-gradient-to-br shadow-md',
                    topic.gradient
                  )}>
                    <IconComponent className="h-6 w-6 text-white" />
                  </div>
                  
                  <div className="flex-1 min-w-0">
                    <h4 className="font-semibold text-base group-hover:text-primary transition-colors">
                      {topic.title}
                    </h4>
                    <p className="text-xs text-muted-foreground mt-1 font-medium">
                      {topic.subtitle}
                    </p>
                    <p className="text-sm text-muted-foreground mt-2 leading-relaxed">
                      {topic.description}
                    </p>
                  </div>
                </div>
                
                {/* Hover indicator */}
                <div className="absolute inset-x-0 bottom-0 h-0.5 bg-gradient-to-r from-transparent via-primary to-transparent opacity-0 group-hover:opacity-100 transition-opacity" />
              </div>
            </div>
          )
        })}
        
        {/* Coming Soon section */}
        <div className="mt-8 pt-6 border-t border-dashed">
          <div className="text-center text-muted-foreground">
            <div className="inline-flex items-center gap-2 text-xs font-medium mb-2">
              <div className="w-2 h-2 bg-muted-foreground/50 rounded-full animate-pulse" />
              即将推出
            </div>
            <p className="text-xs">更多主题正在开发中，敬请期待...</p>
          </div>
        </div>
      </div>
    </div>
  )

  return createPortal(panel, document.body)
}
/**
 * FeedbackButton Component
 * Provides quick feedback options for assistant messages
 */

import { useState, useEffect } from 'react'
import { ThumbsUp, ThumbsDown, Star, MessageSquare, X } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { cn } from '../../utils/cn'
import { feedbackService, type FeedbackResponse } from '../../services/feedbackService'

interface FeedbackButtonProps {
  conversationId: string
  onDetailedFeedback?: () => void
}

export function FeedbackButton({ conversationId, onDetailedFeedback }: FeedbackButtonProps) {
  const { t } = useTranslation()
  const [isExpanded, setIsExpanded] = useState(false)
  const [rating, setRating] = useState<number | null>(null)
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [existingFeedback, setExistingFeedback] = useState<FeedbackResponse | null>(null)
  const [showSuccess, setShowSuccess] = useState(false)

  // Load existing feedback if any
  useEffect(() => {
    const loadExistingFeedback = async () => {
      try {
        const feedback = await feedbackService.getConversationFeedback(conversationId)
        if (feedback) {
          setExistingFeedback(feedback)
          setRating(feedback.rating)
        }
      } catch (error) {
        console.error('[Feedback] Failed to load existing feedback:', error)
      }
    }

    if (conversationId) {
      loadExistingFeedback()
    }
  }, [conversationId])

  const handleQuickRating = async (newRating: number) => {
    if (isSubmitting) return

    setIsSubmitting(true)
    setRating(newRating)

    try {
      const result = await feedbackService.submitFeedback({
        conversation_id: conversationId,
        rating: newRating,
        feedback_type: newRating >= 4 ? 'helpful' : newRating <= 2 ? 'not_helpful' : undefined
      })

      console.log('[Feedback] Submitted:', result)

      // Show success feedback
      setShowSuccess(true)
      setTimeout(() => {
        setShowSuccess(false)
        setIsExpanded(false)
      }, 2000)

      // Update existing feedback reference
      if (result.feedback_id) {
        const feedback = await feedbackService.getConversationFeedback(conversationId)
        setExistingFeedback(feedback)
      }
    } catch (error) {
      console.error('[Feedback] Failed to submit:', error)
      // Reset on error
      setRating(existingFeedback?.rating || null)
    } finally {
      setIsSubmitting(false)
    }
  }

  const handleDetailedClick = () => {
    setIsExpanded(false)
    onDetailedFeedback?.()
  }

  // Don't show if no conversation ID
  if (!conversationId) {
    return null
  }

  return (
    <div className="relative inline-flex items-center">
      {/* Main button */}
      {!isExpanded && (
        <button
          onClick={() => setIsExpanded(true)}
          className={cn(
            "p-1.5 rounded-lg transition-all duration-200",
            "hover:bg-gray-100 dark:hover:bg-gray-800",
            rating ? "text-blue-600 dark:text-blue-400" : "text-gray-400 dark:text-gray-600"
          )}
          title={rating ? `${t('chat.feedback.rated')} ${rating}/5` : t('chat.feedback.rateResponse')}
        >
          {rating ? (
            <div className="flex items-center gap-0.5">
              <Star className="w-4 h-4 fill-current" />
              <span className="text-xs font-medium">{rating}</span>
            </div>
          ) : (
            <ThumbsUp className="w-4 h-4" />
          )}
        </button>
      )}

      {/* Expanded rating panel */}
      {isExpanded && (
        <div className={cn(
          "absolute bottom-0 right-0 z-10",
          "bg-white dark:bg-gray-900 rounded-lg shadow-lg border border-gray-200 dark:border-gray-700",
          "p-2 min-w-[200px]",
          "animate-in fade-in slide-in-from-bottom-2 duration-200"
        )}>
          {/* Success message */}
          {showSuccess && (
            <div className="absolute inset-0 bg-white dark:bg-gray-900 rounded-lg flex items-center justify-center">
              <p className="text-sm text-green-600 dark:text-green-400 font-medium">
                {t('chat.feedback.thanksForFeedback')}
              </p>
            </div>
          )}

          {/* Rating section */}
          <div className={cn("space-y-2", showSuccess && "invisible")}>
            <div className="flex items-center justify-between">
              <span className="text-xs text-gray-600 dark:text-gray-400">{t('chat.feedback.rateResponse')}</span>
              <button
                onClick={() => setIsExpanded(false)}
                className="p-0.5 rounded hover:bg-gray-100 dark:hover:bg-gray-800"
              >
                <X className="w-3 h-3 text-gray-400" />
              </button>
            </div>

            {/* Star rating */}
            <div className="flex items-center gap-1">
              {[1, 2, 3, 4, 5].map((star) => (
                <button
                  key={star}
                  onClick={() => handleQuickRating(star)}
                  disabled={isSubmitting}
                  className={cn(
                    "p-1 rounded transition-all",
                    "hover:bg-gray-100 dark:hover:bg-gray-800",
                    "disabled:opacity-50 disabled:cursor-not-allowed"
                  )}
                  title={`${star} ${star > 1 ? 'stars' : 'star'}`}
                >
                  <Star
                    className={cn(
                      "w-5 h-5 transition-colors",
                      rating && star <= rating
                        ? "fill-yellow-400 text-yellow-400"
                        : "text-gray-300 dark:text-gray-600"
                    )}
                  />
                </button>
              ))}
            </div>

            {/* Quick feedback buttons */}
            <div className="flex items-center gap-1 pt-1 border-t border-gray-100 dark:border-gray-800">
              <button
                onClick={() => handleQuickRating(5)}
                disabled={isSubmitting}
                className={cn(
                  "flex-1 p-1.5 rounded text-xs",
                  "hover:bg-green-50 hover:text-green-600",
                  "dark:hover:bg-green-900/20 dark:hover:text-green-400",
                  "disabled:opacity-50 disabled:cursor-not-allowed",
                  "transition-colors"
                )}
                title={t('chat.feedback.helpful')}
              >
                <ThumbsUp className="w-3.5 h-3.5 mx-auto" />
              </button>
              <button
                onClick={() => handleQuickRating(1)}
                disabled={isSubmitting}
                className={cn(
                  "flex-1 p-1.5 rounded text-xs",
                  "hover:bg-red-50 hover:text-red-600",
                  "dark:hover:bg-red-900/20 dark:hover:text-red-400",
                  "disabled:opacity-50 disabled:cursor-not-allowed",
                  "transition-colors"
                )}
                title={t('chat.feedback.notHelpful')}
              >
                <ThumbsDown className="w-3.5 h-3.5 mx-auto" />
              </button>
              <button
                onClick={handleDetailedClick}
                disabled={isSubmitting}
                className={cn(
                  "flex-1 p-1.5 rounded text-xs",
                  "hover:bg-blue-50 hover:text-blue-600",
                  "dark:hover:bg-blue-900/20 dark:hover:text-blue-400",
                  "disabled:opacity-50 disabled:cursor-not-allowed",
                  "transition-colors"
                )}
                title={t('chat.feedback.addComment')}
              >
                <MessageSquare className="w-3.5 h-3.5 mx-auto" />
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
/**
 * FeedbackDialog Component
 * Modal dialog for detailed feedback submission
 */

import { useState, useEffect } from 'react'
import { X, Star } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { cn } from '../../utils/cn'
import { feedbackService, type FeedbackResponse } from '../../services/feedbackService'

interface FeedbackDialogProps {
  isOpen: boolean
  onClose: () => void
  conversationId: string
  initialRating?: number
}

interface FeedbackType {
  value: string
  labelKey: string
  color: string
}

const FEEDBACK_TYPES: FeedbackType[] = [
  { value: 'helpful', labelKey: 'chat.feedback.helpful', color: 'green' },
  { value: 'not_helpful', labelKey: 'chat.feedback.notHelpful', color: 'red' },
  { value: 'wrong', labelKey: 'chat.feedback.incorrect', color: 'orange' },
  { value: 'incomplete', labelKey: 'chat.feedback.incomplete', color: 'yellow' },
  { value: 'other', labelKey: 'chat.feedback.other', color: 'gray' }
]

export function FeedbackDialog({ isOpen, onClose, conversationId, initialRating = 0 }: FeedbackDialogProps) {
  const { t } = useTranslation()
  const [rating, setRating] = useState(initialRating)
  const [feedbackType, setFeedbackType] = useState<string>('')
  const [feedbackText, setFeedbackText] = useState('')
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [existingFeedback, setExistingFeedback] = useState<FeedbackResponse | null>(null)
  const [error, setError] = useState<string | null>(null)

  // Load existing feedback
  useEffect(() => {
    const loadExistingFeedback = async () => {
      if (!conversationId || !isOpen) return

      try {
        const feedback = await feedbackService.getConversationFeedback(conversationId)
        if (feedback) {
          setExistingFeedback(feedback)
          setRating(feedback.rating)
          setFeedbackType(feedback.feedback_type || '')
          setFeedbackText(feedback.feedback_text || '')
        }
      } catch (error) {
        console.error('[FeedbackDialog] Failed to load existing feedback:', error)
      }
    }

    loadExistingFeedback()
  }, [conversationId, isOpen])

  // Reset form when dialog opens with new conversation
  useEffect(() => {
    if (isOpen && !existingFeedback) {
      setRating(initialRating)
      setFeedbackType('')
      setFeedbackText('')
      setError(null)
    }
  }, [isOpen, initialRating, existingFeedback])

  const handleSubmit = async () => {
    if (!rating) {
      setError(t('chat.feedback.rateResponse'))
      return
    }

    setIsSubmitting(true)
    setError(null)

    try {
      const result = await feedbackService.submitFeedback({
        conversation_id: conversationId,
        rating,
        feedback_type: feedbackType as any || undefined,
        feedback_text: feedbackText.trim() || undefined
      })

      console.log('[FeedbackDialog] Submitted:', result)

      // Close dialog on success
      onClose()
    } catch (error) {
      console.error('[FeedbackDialog] Failed to submit:', error)
      setError(error instanceof Error ? error.message : 'Failed to submit feedback')
    } finally {
      setIsSubmitting(false)
    }
  }

  if (!isOpen) return null

  return (
    <>
      {/* Backdrop */}
      <div
        className="fixed inset-0 bg-black/50 z-50 animate-in fade-in duration-200"
        onClick={onClose}
      />

      {/* Dialog */}
      <div className="fixed inset-0 z-50 flex items-center justify-center p-4 pointer-events-none">
        <div className={cn(
          "relative bg-white dark:bg-gray-900 rounded-xl shadow-xl",
          "w-full max-w-md p-6 pointer-events-auto",
          "animate-in fade-in zoom-in-95 duration-200"
        )}>
          {/* Header */}
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-xl font-semibold text-gray-900 dark:text-gray-100">
              {t('chat.feedback.provideFeedback')}
            </h2>
            <button
              onClick={onClose}
              className="p-1 rounded-lg hover:bg-gray-100 dark:hover:bg-gray-800 transition-colors"
            >
              <X className="w-5 h-5 text-gray-500" />
            </button>
          </div>

          {/* Content */}
          <div className="space-y-4">
            {/* Rating */}
            <div>
              <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
                {t('chat.feedback.howWouldYouRate')}
              </label>
              <div className="flex items-center gap-2">
                {[1, 2, 3, 4, 5].map((star) => (
                  <button
                    key={star}
                    onClick={() => setRating(star)}
                    className="p-1 rounded transition-all hover:scale-110"
                    title={`${star} ${star > 1 ? 'stars' : 'star'}`}
                  >
                    <Star
                      className={cn(
                        "w-8 h-8 transition-colors",
                        rating >= star
                          ? "fill-yellow-400 text-yellow-400"
                          : "text-gray-300 dark:text-gray-600"
                      )}
                    />
                  </button>
                ))}
                {rating > 0 && (
                  <span className="ml-2 text-sm text-gray-600 dark:text-gray-400">
                    {rating === 1 && t('chat.feedback.poor')}
                    {rating === 2 && t('chat.feedback.fair')}
                    {rating === 3 && t('chat.feedback.good')}
                    {rating === 4 && t('chat.feedback.veryGood')}
                    {rating === 5 && t('chat.feedback.excellent')}
                  </span>
                )}
              </div>
            </div>

            {/* Feedback Type */}
            <div>
              <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
                {t('chat.feedback.whatDescribes')}
              </label>
              <div className="flex flex-wrap gap-2">
                {FEEDBACK_TYPES.map((type) => (
                  <button
                    key={type.value}
                    onClick={() => setFeedbackType(feedbackType === type.value ? '' : type.value)}
                    className={cn(
                      "px-3 py-1.5 rounded-lg text-sm font-medium transition-all",
                      "border border-gray-200 dark:border-gray-700",
                      feedbackType === type.value
                        ? "bg-blue-50 dark:bg-blue-900/20 text-blue-600 dark:text-blue-400 border-blue-300 dark:border-blue-700"
                        : "bg-white dark:bg-gray-800 text-gray-700 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-gray-750"
                    )}
                  >
                    {t(type.labelKey)}
                  </button>
                ))}
              </div>
            </div>

            {/* Feedback Text */}
            <div>
              <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
                {t('chat.feedback.additionalComments')}
              </label>
              <textarea
                value={feedbackText}
                onChange={(e) => setFeedbackText(e.target.value)}
                placeholder={t('chat.feedback.tellUsMore')}
                className={cn(
                  "w-full px-3 py-2 rounded-lg",
                  "border border-gray-200 dark:border-gray-700",
                  "bg-white dark:bg-gray-800",
                  "text-gray-900 dark:text-gray-100",
                  "placeholder-gray-400 dark:placeholder-gray-500",
                  "focus:outline-none focus:ring-2 focus:ring-blue-500 dark:focus:ring-blue-400",
                  "resize-none"
                )}
                rows={4}
                maxLength={1000}
              />
              <p className="mt-1 text-xs text-gray-500 dark:text-gray-400">
                {feedbackText.length}/1000 {t('chat.feedback.charactersRemaining')}
              </p>
            </div>

            {/* Error message */}
            {error && (
              <div className="p-3 rounded-lg bg-red-50 dark:bg-red-900/20 text-red-600 dark:text-red-400 text-sm">
                {error}
              </div>
            )}
          </div>

          {/* Footer */}
          <div className="flex items-center justify-end gap-3 mt-6">
            <button
              onClick={onClose}
              className={cn(
                "px-4 py-2 rounded-lg text-sm font-medium",
                "text-gray-700 dark:text-gray-300",
                "hover:bg-gray-100 dark:hover:bg-gray-800",
                "transition-colors"
              )}
            >
              {t('chat.feedback.cancel')}
            </button>
            <button
              onClick={handleSubmit}
              disabled={isSubmitting || !rating}
              className={cn(
                "px-4 py-2 rounded-lg text-sm font-medium",
                "bg-blue-600 hover:bg-blue-700 text-white",
                "dark:bg-blue-500 dark:hover:bg-blue-600",
                "disabled:opacity-50 disabled:cursor-not-allowed",
                "transition-colors"
              )}
            >
              {isSubmitting ? t('chat.feedback.submitting') : existingFeedback ? t('chat.feedback.update') : t('chat.feedback.submit')}
            </button>
          </div>
        </div>
      </div>
    </>
  )
}
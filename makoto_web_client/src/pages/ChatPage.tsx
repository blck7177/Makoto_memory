import { useState, useRef, useEffect, useCallback } from 'react'
import { Send, Loader2, Wrench, Video, Volume2, VolumeX, Layers, Plus, X, User } from 'lucide-react'
import { Button } from '../components/ui/Button'
import { useTranslation } from 'react-i18next'
import { MessageBubble } from '../components/chat/MessageBubble'
import { TypingBubble } from '../components/chat/TypingBubble'
import { ToolPanel } from '../components/chat/ToolPanel'
import { TopicPanel } from '../components/chat/TopicPanel'
import { PodcastOverlay } from '../components/chat/PodcastOverlay'
import { AuthModal } from '../components/auth/AuthModal'
import { useAuth } from '../contexts/AuthContext'
import { NodeProgressBadge } from '../components/chat/StreamingIndicator'
import { ImageUpload } from '../components/chat/ImageUpload'
import { ImagePreviewList } from '../components/chat/ImagePreview'
import { DropZone } from '../components/chat/DropZone'
// import { StoreDebugger } from '../components/debug/StoreDebugger'
import { AvatarOverlay } from '../components/chat/AvatarOverlay'
import { AvatarPanel } from '../components/chat/AvatarPanel'
import { useChatStore, useMessages } from '../store/chatStore'
import { streamChat, initializeWebSocket, fetchConversationHistory } from '../api/makotoApi'
import { v4 as uuidv4 } from 'uuid'
import { cn } from '../utils/cn'
import { getAudioManager } from '../lib/audio/AudioManager'
import type { CompressResult } from '../lib/imageCompressor'

// Feature flag: Set to true to enable token streaming, false for full response mode only
const ENABLE_STREAMING = true  // v5 streaming enabled

export function ChatPage() {
  const { t } = useTranslation()
  const [input, setInput] = useState('')
  const [isStreaming, setIsStreaming] = useState(false)
  const [isWaitingForResponse, setIsWaitingForResponse] = useState(false)
  const [showToolPanel, setShowToolPanel] = useState(false)
  const [showTopicPanel, setShowTopicPanel] = useState(false)
  const [showAuthModal, setShowAuthModal] = useState(false)
  const [showAvatarOverlay, setShowAvatarOverlay] = useState(false)
  const [showAvatarPanel, setShowAvatarPanel] = useState(false)
  const [showPodcastOverlay, setShowPodcastOverlay] = useState(false)
  const [voiceMode, setVoiceMode] = useState(false) // Voice response toggle
  const [showFeatureButtons, setShowFeatureButtons] = useState(false) // Feature buttons expand/collapse
  const { user: userInfo, isAuthenticated, isLoading: authLoading } = useAuth()
  const [, forceUpdate] = useState(0)
  const [uploadedImages, setUploadedImages] = useState<Array<{
    id: string;
    base64: string;
    blob: Blob;
    size: number;
    width: number;
    height: number;
  }>>([])
  const [uploadError, setUploadError] = useState<string | null>(null)
  const messagesEndRef = useRef<HTMLDivElement>(null)
  const inputRef = useRef<HTMLInputElement>(null)
  const scrollContainerRef = useRef<HTMLDivElement>(null)
  const chatContainerRef = useRef<HTMLDivElement>(null)
  const [avatarPanelWidth, setAvatarPanelWidth] = useState('420px')
  const [isMobile, setIsMobile] = useState(window.innerWidth < 640)

  // Token buffer for non-stream rendering
  const tokenBuffers = useRef<Map<string, string>>(new Map())

  // Response ID to Message ID mapping (for audio linking)
  const responseToMessageMap = useRef<Map<string, string>>(new Map())

  // Audio data collection: response_id -> { idx -> base64_data }
  const audioDataBuffer = useRef<Map<string, Map<number, string>>>(new Map())

  // Track if history has been loaded (to avoid re-fetching on userInfo changes)
  const hasLoadedHistory = useRef<boolean>(false)

  // Debounce timeout for saving audio (to handle multiple audio_end events)
  const saveAudioTimeoutRef = useRef<number | null>(null)

  const messages = useMessages()
  // const sessionMessages = useChatStore(state => state.sessionMessages)
  const historyMessages = useChatStore(state => state.historyMessages)

  // Log conversationId from messages for verification
  useEffect(() => {
    const messagesWithConversationId = messages.filter(m => m.conversationId)
    if (messagesWithConversationId.length > 0) {
      // Debug logging removed
    }
  }, [messages])
  
  // Debug logging
  const historyPagination = useChatStore(state => state.historyPagination)
  
  const {
    tasks,
    pendingTurn,
    sessionEnded,
    sessionId,
    dialogChain,
    streaming,
    addMessage,
    appendToMessage,
    updateMessageAudio,
    replaceMessage,
    updateTask,
    setPendingTurn,
    setSessionEnded,
    setSessionId,
    updateDialogChain,
    updateStreaming,
    loadHistory,
    appendHistory,
    setHistoryPagination,
    clearSession,
    // reset,
  } = useChatStore()

  // Load voice mode preference from localStorage
  useEffect(() => {
    const savedVoiceMode = localStorage.getItem('voiceMode')
    if (savedVoiceMode !== null) {
      setVoiceMode(savedVoiceMode === 'true')
    }
  }, [])

  // Auto-collapse feature buttons when voice mode is enabled
  useEffect(() => {
    if (voiceMode && showFeatureButtons) {
      setShowFeatureButtons(false)
    }
  }, [voiceMode])

  // Prevent default drag behavior on the entire page
  useEffect(() => {
    const preventDefault = (e: DragEvent) => {
      if (e.dataTransfer?.items && e.dataTransfer.items.length > 0) {
        const hasImages = Array.from(e.dataTransfer.items).some(
          item => item.type.startsWith('image/')
        )
        if (hasImages) {
          e.preventDefault()
          e.stopPropagation()
        }
      }
    }

    // Prevent default behavior for drag events on window
    window.addEventListener('dragover', preventDefault as any)
    window.addEventListener('drop', preventDefault as any)

    return () => {
      window.removeEventListener('dragover', preventDefault as any)
      window.removeEventListener('drop', preventDefault as any)
    }
  }, [])

  // Save voice mode preference when it changes
  useEffect(() => {
    localStorage.setItem('voiceMode', voiceMode.toString())
  }, [voiceMode])

  // Check authentication and initialize WebSocket
  useEffect(() => {
    if (!authLoading) {
      if (!isAuthenticated) {
        console.log('[Makoto] Not authenticated, showing auth modal')
        setShowAuthModal(true)
      } else if (userInfo) {
        console.log('[Makoto] User authenticated:', userInfo.username)
        console.log('[Makoto] Initializing WebSocket with userId:', userInfo.user_id, 'username:', userInfo.username)
        initializeWebSocket(userInfo.user_id, userInfo.username).connect()
      }
    }
  }, [authLoading, isAuthenticated, userInfo])

  const handleAuthSuccess = async (authData: any) => {
    console.log('[Makoto] Auth success:', authData)
    setShowAuthModal(false)
    
    // The auth context will be updated by the modal
    // WebSocket will be initialized via the useEffect above
    
    // Clear old messages if new user
    if (authData.is_new_user) {
      console.log('[Makoto] New user detected, clearing store')
      // Reset chat store for new user
      useChatStore.getState().reset()
      // Reset history loaded flag to allow fetching for new user
      hasLoadedHistory.current = false
    }
  }

  // Check if any tools are currently running
  const isToolRunning = Object.values(tasks).some(task => {
    // TaskProgress has 'progress' field, TaskDone has 'summary' field
    return 'progress' in task && task.progress < 1.0
  })

  // Initialize or restore session
  useEffect(() => {
    if (!sessionId && userInfo) {
      // Get existing session or create new one
      const persistentSessionId = `${userInfo.user_id}_${Date.now()}`
      setSessionId(persistentSessionId)
      
      // If we have an existing session, we should load messages from store
      // (they'll be in sessionMessages from before refresh)
    }
  }, [sessionId, userInfo, setSessionId])

  // Load chat history when component mounts
  useEffect(() => {
    async function fetchHistory() {
      // Only fetch if: user is authenticated, not already loading, and haven't loaded before
      if (userInfo && isAuthenticated && !historyPagination.isLoading && !hasLoadedHistory.current) {
        try {
          console.log('[Makoto] Fetching initial chat history for user:', userInfo.user_id)
          setHistoryPagination({ isLoading: true })

          const result = await fetchConversationHistory(userInfo.user_id, 20, 0)

          // Convert timestamps to Date objects
          const messagesWithDates = result.conversations.map(msg => ({
            ...msg,
            timestamp: new Date(msg.timestamp)
          }))

          loadHistory(messagesWithDates)

          // 🆕 Clear session messages after loading history (force refresh behavior)
          // This ensures the UI only shows authoritative data from database
          clearSession()
          console.log('[Makoto] Cleared session messages after loading history')

          setHistoryPagination({
            total: result.pagination.total,
            offset: result.conversations.length / 2, // Divide by 2 because each conversation becomes 2 messages
            hasMore: result.pagination.has_more,
            isLoading: false
          })

          // Mark as loaded to prevent re-fetching
          hasLoadedHistory.current = true
          console.log('[Makoto] Loaded', result.conversations.length, 'historical messages')
        } catch (error) {
          console.error('Failed to load chat history:', error)
          setHistoryPagination({ isLoading: false })
        }
      }
    }
    fetchHistory()
  }, [userInfo, isAuthenticated]) // Run when userInfo or auth status changes

  // Auto-scroll to bottom
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])
  
  // Force re-render when messages change
  useEffect(() => {
    const unsubscribe = useChatStore.subscribe((state) => {
      console.log('[Store Update] Session messages:', state.sessionMessages.length)
      forceUpdate(prev => prev + 1)
    })
    return unsubscribe
  }, [])
  
  // Cleanup audio manager on unmount
  useEffect(() => {
    return () => {
      const audioManager = getAudioManager()
      audioManager.stop()
    }
  }, [])

  // Calculate AvatarPanel width and detect mobile based on chat container position
  useEffect(() => {
    const updateLayoutParams = () => {
      // Update mobile detection
      setIsMobile(window.innerWidth < 640)

      // Update avatar panel width
      if (chatContainerRef.current) {
        const rect = chatContainerRef.current.getBoundingClientRect()
        const leftSpace = rect.left
        // Set width to fill all left space, min 320px (no max limit)
        const width = Math.max(320, leftSpace)
        setAvatarPanelWidth(`${width}px`)
      }
    }

    updateLayoutParams()
    window.addEventListener('resize', updateLayoutParams)
    return () => window.removeEventListener('resize', updateLayoutParams)
  }, [])
  
  // Handle topic selection
  const handleTopicSelect = (topic: 'finance' | 'health' | 'podcast') => {
    console.log('[TopicPanel] Topic selected:', topic)
    setShowTopicPanel(false)
    
    // TODO: Navigate to respective overlay
    switch (topic) {
      case 'finance':
        console.log('[TopicPanel] Navigating to Finance overlay')
        // TODO: Show finance overlay
        break
      case 'health':
        console.log('[TopicPanel] Navigating to Health overlay')
        // TODO: Show health overlay
        break
      case 'podcast':
        console.log('[TopicPanel] Navigating to Podcast overlay')
        setShowPodcastOverlay(true)
        break
    }
  }

  // Handle logout
  // const _handleLogout = async () => {
  //   // Clear the chat store
  //   reset()
  //   
  //   // Logout (clears auth and disconnects WebSocket)
  //   await clearAuthSession()
  //   
  //   // Navigate to home
  //   window.location.href = '/'
  // }

  // Handle load more history (pull-to-refresh)
  const handleLoadMoreHistory = async () => {
    if (!userInfo || historyPagination.isLoading || !historyPagination.hasMore) {
      return
    }

    try {
      console.log('[Makoto] Loading more history, current offset:', historyPagination.offset)
      setHistoryPagination({ isLoading: true })
      
      const result = await fetchConversationHistory(
        userInfo.user_id,
        20,
        historyPagination.offset
      )
      
      // Convert timestamps to Date objects
      const messagesWithDates = result.conversations.map(msg => ({
        ...msg,
        timestamp: new Date(msg.timestamp)
      }))
      
      // Prepend new messages to the beginning of history
      appendHistory(messagesWithDates)
      setHistoryPagination({
        offset: historyPagination.offset + (result.conversations.length / 2), // Divide by 2 because each conversation becomes 2 messages
        hasMore: result.pagination.has_more,
        isLoading: false
      })
      
      console.log('[Makoto] Loaded', result.conversations.length, 'more historical messages')
    } catch (error) {
      console.error('Failed to load more history:', error)
      setHistoryPagination({ isLoading: false })
    }
  }

  // Scroll handler for pull-to-refresh
  useEffect(() => {
    const container = scrollContainerRef.current
    if (!container) return

    const handleScroll = () => {
      // Check if scrolled to top
      if (container.scrollTop === 0 && historyPagination.hasMore && !historyPagination.isLoading) {
        handleLoadMoreHistory()
      }
    }

    container.addEventListener('scroll', handleScroll)
    return () => container.removeEventListener('scroll', handleScroll)
  }, [historyPagination.hasMore, historyPagination.isLoading, historyPagination.offset, userInfo])

  const handleSubmit = async (e?: React.FormEvent) => {
    e?.preventDefault()

    console.log('[handleSubmit] Called with:', {
      input: input.substring(0, 20),
      isStreaming,
      pendingTurn,
      sessionEnded,
      timestamp: Date.now()
    })

    if ((!input.trim() && uploadedImages.length === 0) || isStreaming || pendingTurn || sessionEnded || !userInfo) return

    const userMessage = input.trim()
    const hasImages = uploadedImages.length > 0
    
    // Clear input and images
    setInput('')
    const imagesToSend = [...uploadedImages]
    setUploadedImages([])
    setIsStreaming(true)
    setIsWaitingForResponse(true)

    // Generate conversation ID for this conversation turn
    const conversationId = uuidv4()
    console.log(`[ConversationID] Generated: ${conversationId}`)

    // Add user message with image indicator if images are attached
    // const userMsgId = uuidv4()
    const messageContent = hasImages
      ? `${userMessage}${userMessage ? '\n' : ''}[${imagesToSend.length} image${imagesToSend.length > 1 ? 's' : ''} attached]`
      : userMessage
    addMessage({ content: messageContent, role: 'user', conversationId })
    console.log(`[ConversationID] Saved to user message: ${conversationId}`)
    
    // Note: Image sending to backend would be handled here in the future
    // For now, we just clear them after "sending"

    // Message tracking - track both IDs and content hashes
    const processedMessages = new Set<string>()
    const messageContents = new Map<string, string>() // content hash -> message ID
    
    // Get audio manager instance
    const audioManager = getAudioManager()
    
    // Audio is now handled entirely by AudioManager
    // We'll export the processed audio at turn_done for replay capability

    try {
      // Stream via WebSocket
      console.log(`\n[UI] 🚀 STARTING STREAM - Session: ${sessionId}`)
      console.log(`[UI] 🔊 Voice mode: ${voiceMode}`)

      // Use global ref to track response_id -> message_id mapping (for audio linking)
      let lastResponseId: string | null = null
      let currentAssistantId: string | null = null  // Track current assistant message ID
      let eventCount = 0
      
      for await (const event of streamChat(userMessage, userInfo.user_id, sessionId!, userInfo.username, voiceMode, showAvatarPanel, imagesToSend, conversationId)) {
        eventCount++
        const timestamp = new Date().toISOString().split('T')[1].slice(0, -1)
        console.log(`\n[UI ${timestamp}] 📥 Event #${eventCount}: ${event.type}`)
        
        // Hide typing indicator once we start receiving content
        if (isWaitingForResponse && (event.type === 'token' || event.type === 'response')) {
          setIsWaitingForResponse(false)
        }
        
        switch (event.type) {
          case 'token': {
            if (!ENABLE_STREAMING) {
              console.log('[Token] Ignoring token event (full response mode)')
              break
            }

            // v5 token format with metadata
            const tokenContent = String(event.content || '')
            const responseId = (event as any)._response_id || (event as any).response_id
            const isFinal = (event as any)._is_final || (event as any).is_final || false
            const metadata = (event as any)._metadata || (event as any).metadata || {}
            const tokenIndex = metadata.token_index || 0

            // Check stream rendering setting
            const enableStreamRendering = localStorage.getItem('streamingEnabled') !== 'false'

            // Debug: Log the raw event to see what we're receiving
            console.log('[Token Debug] Received:', {
              tokenIndex,
              content: tokenContent.substring(0, 20),
              responseId,
              enableStreamRendering,
              voiceMode,
              timestamp: Date.now()
            })

            if (tokenIndex === 1 || !responseId) {
              console.log('[Token] Raw event data:', {
                type: event.type,
                hasContent: !!event.content,
                response_id: (event as any).response_id,
                _response_id: (event as any)._response_id,
                responseId: responseId,
                streamRendering: enableStreamRendering,
                fullEvent: event
              })
            }

            // Log significant token events
            if (isFinal) {
              console.log(`[Token] 🏁 FINAL token received for response_id: ${responseId}, total tokens: ${metadata.total_tokens || tokenIndex}`)
            } else if (tokenIndex === 1) {
              console.log(`[Token] 🚀 First token received for response_id: ${responseId} (Stream rendering: ${enableStreamRendering})`)
            } else if (tokenIndex % 50 === 0) {
              console.log(`[Token] 📊 Token #${tokenIndex} received`)
            }

            if (enableStreamRendering) {
              // STREAM RENDERING: Show tokens immediately as they arrive
              // Create or append to message based on response_id
              if (!responseId) {
                // No response_id - fallback to legacy behavior
                console.warn('[Token] No response_id provided, using fallback behavior')
                if (!lastResponseId) {
                  const fallbackId = uuidv4()
                  addMessage({ id: fallbackId, content: tokenContent, role: 'assistant', conversationId })
                  console.log(`[ConversationID] Saved to assistant message (token-fallback): ${conversationId}`)
                  lastResponseId = fallbackId
                } else {
                  const messageId = responseToMessageMap.current.get(lastResponseId) || lastResponseId
                  appendToMessage(messageId, tokenContent)
                }
              } else {
                // Check if we already have a message for this response_id
                if (responseToMessageMap.current.has(responseId)) {
                  // Append to existing message
                  const messageId = responseToMessageMap.current.get(responseId)!
                  console.log('[Token Debug] Appending to existing message:', {
                    messageId,
                    tokenContent: tokenContent.substring(0, 20),
                    responseId,
                    voiceMode
                  })
                  appendToMessage(messageId, tokenContent)
                } else {
                  // New response_id - create new message
                  const messageId = uuidv4()
                  responseToMessageMap.current.set(responseId, messageId)
                  console.log('[Token Debug] Creating new message:', {
                    messageId,
                    firstToken: tokenContent.substring(0, 20),
                    responseId,
                    voiceMode,
                    enableStreamRendering
                  })
                  addMessage({ id: messageId, content: tokenContent, role: 'assistant', conversationId })
                  console.log(`[Token] New response ${responseId} -> message ${messageId}`)
                  console.log(`[ConversationID] Saved to assistant message (token-new): ${conversationId}`)

                  // Track last response for logging
                  if (lastResponseId && lastResponseId !== responseId) {
                    console.log(`[Token] Response changed from ${lastResponseId} to ${responseId}`)
                  }
                  lastResponseId = responseId
                }
              }
            } else {
              // NON-STREAM RENDERING: Buffer tokens and show complete message at the end
              if (responseId) {
                // Buffer the token
                if (!tokenBuffers.current.has(responseId)) {
                  tokenBuffers.current.set(responseId, '')
                  console.log(`[Token] Started buffering for response ${responseId}`)
                }
                tokenBuffers.current.set(responseId,
                  tokenBuffers.current.get(responseId)! + tokenContent
                )

                // When final token arrives, display the complete message
                if (isFinal) {
                  const fullContent = tokenBuffers.current.get(responseId)!
                  console.log(`[Token] Displaying complete message for ${responseId}, length: ${fullContent.length}`)

                  if (responseToMessageMap.current.has(responseId)) {
                    // Update existing message (shouldn't happen in non-stream mode)
                    const messageId = responseToMessageMap.current.get(responseId)!
                    replaceMessage(messageId, fullContent)
                  } else {
                    // Create new message with complete content
                    const messageId = uuidv4()
                    responseToMessageMap.current.set(responseId, messageId)
                    addMessage({ id: messageId, content: fullContent, role: 'assistant', conversationId })
                    console.log(`[Token] Created message ${messageId} with complete content`)
                  }

                  // Clean up buffer
                  tokenBuffers.current.delete(responseId)
                  lastResponseId = responseId
                }
              } else {
                // Fallback for no response_id
                console.warn('[Token] No response_id in non-stream mode, falling back to stream behavior')
                if (!lastResponseId) {
                  const fallbackId = uuidv4()
                  addMessage({ id: fallbackId, content: tokenContent, role: 'assistant', conversationId })
                  lastResponseId = fallbackId
                } else {
                  const messageId = responseToMessageMap.current.get(lastResponseId) || lastResponseId
                  appendToMessage(messageId, tokenContent)
                }
              }
            }

            // Update token count in streaming state
            updateStreaming({
              tokenCount: tokenIndex || streaming.tokenCount + 1,
              responseId: responseId
            })

            // Handle final token
            if (isFinal) {
              console.log(`[Token] 🏁 Stream completed for response ${responseId}`)
              console.log(`[Token]    Total tokens: ${metadata.total_tokens || tokenIndex}`)
              console.log(`[Token]    Response map size: ${responseToMessageMap.current.size}`)
              console.log(`[Token]    Stream rendering enabled: ${enableStreamRendering}`)
              updateStreaming({
                tokenCount: metadata.total_tokens || tokenIndex
              })
              // Note: We don't reset anything here - each response_id manages its own message
              // The Map ensures proper separation between different responses
            }
            break
          }
          
          case 'response': {
            const responseText = String(event.content || '')
            const msgId = (event.data as any)?.msg_id ||
                         (event.data as any)?.message_id ||
                         (event as any)?.msg_id ||
                         null
            const replaceId = (event.data as any)?.replace_id

            console.log(`[UI] 📝 Response event - msgId: ${msgId}, lastResponse: ${lastResponseId}, text length: ${responseText.length}, voiceMode: ${voiceMode}`)

            // If we already have a message from streaming, just update it instead of creating a new one
            if (lastResponseId && responseToMessageMap.current.has(lastResponseId) && streaming.tokenCount > 0) {
              const messageId = responseToMessageMap.current.get(lastResponseId)!
              console.log(`[UI] 🔄 Updating existing streamed message: ${messageId}`)
              replaceMessage(messageId, responseText)
              break
            }
            
            if (replaceId) {
              console.log(`[UI] 🔄 Replacing message: ${replaceId}`)
              replaceMessage(replaceId, responseText)
            } else {
              // Check for duplicate content
              const contentHash = responseText.substring(0, 200)
              const existingMsgId = messageContents.get(contentHash)
              
              if (existingMsgId) {
                console.log(`[UI] ⚠️ DUPLICATE content detected, skipping`)
                break
              }
              
              if (msgId && !processedMessages.has(msgId)) {
                console.log(`[UI] ➕ Adding new message: ${msgId}`)
                processedMessages.add(msgId)
                messageContents.set(contentHash, msgId)
                addMessage({ id: msgId, content: responseText, role: 'assistant', conversationId })
                currentAssistantId = msgId
                console.log(`[UI] ✅ Created message with ID: ${msgId}`)
                console.log(`[ConversationID] Saved to assistant message (response-with-id): ${conversationId}`)
              } else if (!msgId) {
                const generatedId = uuidv4()
                console.log(`[UI] 🆕 Generating message ID: ${generatedId}, voiceMode: ${voiceMode}`)
                processedMessages.add(generatedId)
                messageContents.set(contentHash, generatedId)
                addMessage({ id: generatedId, content: responseText, role: 'assistant', conversationId })
                currentAssistantId = generatedId
                console.log(`[ConversationID] Saved to assistant message (response-generated): ${conversationId}`)
              } else {
                console.log(`[UI] ⚠️ Already processed: ${msgId}`)
              }
            }
            break
          }

          // Remove the duplicate response handler - it's already handled above
          case 'structured_response': {
            const content = event.content
            const text = typeof content === 'string' 
              ? content 
              : content?.summary || JSON.stringify(content)
            
            const replaceId = (event.data as any)?.replace_id
            const msgId = (event.data as any)?.msg_id
            
            console.log('[Structured Response] Event received:', {
              text: text.substring(0, 50) + '...',
              replaceId,
              msgId,
              currentAssistantId,
              voiceMode,
              streamEnabled: localStorage.getItem('streamingEnabled'),
              content
            })
            
            // Check if this is a tool completion response
            if (typeof content === 'object' && content?.task_id) {
              updateTask({
                taskId: content.task_id,
                summary: content.summary || text,
                ok: true
              })
            }
            
            if (replaceId) {
              replaceMessage(replaceId, text)
            } else if (currentAssistantId) {
              // Always replace the current message if we have one
              replaceMessage(currentAssistantId, text)
              // Update currentAssistantId if a new msgId is provided
              if (msgId && msgId !== currentAssistantId) {
                console.log('[Response] Updating message ID from', currentAssistantId, 'to', msgId)
                currentAssistantId = msgId
              }
            } else {
              // Only create a new message if we don't have a current one
              currentAssistantId = msgId || uuidv4()
              addMessage({ id: currentAssistantId || undefined, content: text, role: 'assistant', conversationId })
              console.log(`[ConversationID] Saved to assistant message (stream_end): ${conversationId}`)
            }
            break
          }

          case 'tool_progress': {
            const taskData = event.content as any
            updateTask({
              taskId: taskData.task_id,
              progress: taskData.progress || 0,
              toolName: taskData.tool_name || 'Tool',
              message: taskData.message,
            })
            break
          }

          case 'dialog_chain_update': {
            const chainData = event.content as any
            console.log(`[UI] 🔗 DIALOG CHAIN UPDATE:`)
            console.log(`     - Status: ${chainData.chain_status}`)
            console.log(`     - Segment: ${chainData.segment_index}`)
            console.log(`     - Reason: ${chainData.reason || 'none'}`)
            
            // Update store with chain state
            updateDialogChain({
              chainId: chainData.chain_id,
              chainStatus: chainData.chain_status,
              segmentIndex: chainData.segment_index,
              reason: chainData.reason
            })
            
            // Handle different chain statuses
            switch (chainData.chain_status) {
              case 'pending_decision':
                console.log(`[UI] ⏳ Superego analyzing...`)
                break
                
              case 'continuing':
                console.log(`[UI] 🔄 Expecting more content (segment ${chainData.segment_index + 1})`)
                console.log('[DialogChain] Dialog will continue, segment:', chainData.segment_index)
                // Keep streaming UI active, don't unlock input
                break
                
              case 'completed':
                // Chain is complete
                console.log('[DialogChain] Dialog chain completed:', chainData.reason)
                break
            }
            break
          }

          case 'turn_done': {
            // Handle both v4 and v5 turn_done formats
            const turnData = event.content || event
            const pendingTasks = turnData?.pending_tasks || []
            const dialogPending = turnData?.dialog_pending || 0
            const dialogRoomLeft = turnData?.dialog_room_left || 0
            
            console.log(`[UI] ✅ TURN_DONE:`)
            console.log(`     - Pending tasks: ${pendingTasks.length}`)
            console.log(`     - Dialog pending: ${dialogPending}`)
            console.log(`     - Dialog room left: ${dialogRoomLeft}`)
            console.log(`     - Current dialog chain status: ${dialogChain.chainStatus || 'none'}`)

            setPendingTurn(pendingTasks.length > 0)
            
            // Initialize pending tasks
            pendingTasks.forEach((taskId: string) => {
              updateTask({
                taskId,
                progress: 0,
                toolName: 'Queued',
              })
            })
            
            // Check if we should unlock input
            if (dialogPending === 0 && pendingTasks.length === 0) {
              console.log(`[UI] 🔓 No pending dialogs or tasks - ready for input`)
            } else {
              console.log(`[UI] 🔒 Still waiting for ${dialogPending} dialogs or ${pendingTasks.length} tasks`)
            }
            break
          }

          // v5 streaming lifecycle events
          case 'stream_start': {
            const executionId = (event as any).execution_id
            console.log(`[Stream] 🎬 STREAM START - execution_id: ${executionId}`)
            console.log(`[Stream] Timestamp: ${(event as any).timestamp}`)
            
            // Update streaming state
            updateStreaming({
              isStreaming: true,
              executionId: executionId,
              streamStartTime: new Date(),
              tokenCount: 0,
              nodeProgress: []
            })
            break
          }
          
          case 'stream_end': {
            const executionId = (event as any).execution_id
            console.log(`[Stream] 🎭 STREAM END - execution_id: ${executionId}`)
            console.log(`[Stream] Timestamp: ${(event as any).timestamp}`)
            
            // Update streaming state
            updateStreaming({
              isStreaming: false,
              streamEndTime: new Date()
            })
            
            // Also update the main streaming state
            setIsStreaming(false)
            setIsWaitingForResponse(false)
            
            // Log streaming metrics
            if (streaming.streamStartTime) {
              const duration = new Date().getTime() - new Date(streaming.streamStartTime).getTime()
              console.log(`[Stream] Total duration: ${duration}ms, tokens: ${streaming.tokenCount}`)
            }
            break
          }
          
          case 'node_complete': {
            const nodeName = (event as any).node || (event as any).content?.node
            const hasStreaming = (event as any).has_streaming || false
            console.log(`[Node] ✅ Node completed: ${nodeName}, has_streaming: ${hasStreaming}`)
            
            // Track node progress
            updateStreaming({
              nodeProgress: [...streaming.nodeProgress, nodeName]
            })
            
            // Show progress indicator for multi-node execution
            console.log(`[Node] Progress: ${streaming.nodeProgress.length + 1} nodes completed`)
            break
          }
          
          case 'execution_complete': {
            console.log(`[Execution] 🎉 EXECUTION COMPLETE`)
            console.log(`[Execution] Status: ${(event as any).status || 'completed'}`)
            console.log(`[Execution] Timestamp: ${(event as any).timestamp}`)
            // Execution fully complete - streaming state already handled by stream_end
            break
          }
          
          case 'execution_error': {
            const error = (event as any).error || 'Unknown error'
            console.error(`[Execution] ❌ EXECUTION ERROR: ${error}`)
            console.log(`[Execution] Timestamp: ${(event as any).timestamp}`)
            // Handle execution error
            setIsStreaming(false)
            setIsWaitingForResponse(false)
            if (!currentAssistantId) {
              addMessage({ content: `Error: ${error}`, role: 'assistant', conversationId })
              console.log(`[ConversationID] Saved to assistant message (error): ${conversationId}`)
            }
            break
          }
          
          case 'end': {
            console.log(`[UI] 🔚 SESSION END EVENT`)
            setSessionEnded(true)
            setPendingTurn(false)
            break
          }

          case 'error': {
            const errorData = event.content as any
            if (errorData.task_id) {
              updateTask({
                taskId: errorData.task_id,
                summary: errorData.error || 'Task failed',
                ok: false,
              })
            }
            break
          }

          // Audio streaming events (三段式协议)
          case 'audio_init': {
            // Use _raw to get original websocket message with all fields
            const audioData = event._raw || event
            const responseId = audioData.response_id
            const idx = audioData.idx || 0
            console.log('[UI] 🎵 audio_init:', {
              idx,
              fmt: audioData.fmt,
              response_id: responseId
            })

            // Initialize audio data buffer for this response if needed
            if (responseId && !audioDataBuffer.current.has(responseId)) {
              audioDataBuffer.current.set(responseId, new Map())
              console.log('[UI] 🎵 Initialized audio buffer for response:', responseId)
            }

            // ✅ If this is the first sentence (idx=0) of a NEW response, clean up old responses
            if (idx === 0 && responseId && audioDataBuffer.current.size > 1) {
              const otherResponses = Array.from(audioDataBuffer.current.keys()).filter(id => id !== responseId)
              otherResponses.forEach(oldId => {
                console.log('[UI] 🗑️ Cleaning up old response buffer:', oldId)
                audioDataBuffer.current.delete(oldId)
              })
            }

            await audioManager.handleAudioInit(audioData)
            break
          }

          case 'audio_chunk': {
            // Use _raw to get original websocket message with all fields
            const audioData = event._raw || event
            console.log('[UI] 🎵 audio_chunk:', {
              idx: audioData.idx,
              dataLength: audioData.data ? audioData.data.length : 0,
              response_id: audioData.response_id
            })

            // Collect audio data for storage AND playback
            const responseId = audioData.response_id
            const idx = audioData.idx ?? 0
            if (responseId && audioData.data) {
              // 🔍 DEBUG: Check if data contains nested JSON structure
              console.log('[UI] 🔍 audio_chunk data preview (first 100 chars):', audioData.data.substring(0, 100))

              // Try to detect if this is nested JSON (Provider test_cases format)
              let pureAudioData = audioData.data
              try {
                // Attempt to decode and check if it's JSON
                const decoded = atob(audioData.data.substring(0, 100))
                // console.log('[UI] 🔍 Decoded preview:', decoded)

                if (decoded.startsWith('{') && decoded.includes('test_')) {
                  console.warn('[UI] ⚠️ Detected nested JSON format in audio data!')
                  // This is nested JSON, need to extract actual audio
                  const fullDecoded = atob(audioData.data)
                  const jsonData = JSON.parse(fullDecoded)

                  if (jsonData.test_cases && jsonData.test_cases[0] && jsonData.test_cases[0].audio) {
                    pureAudioData = jsonData.test_cases[0].audio.base64_mp3 || jsonData.test_cases[0].audio
                    console.log('[UI] ✅ Extracted pure audio from test_cases, new length:', pureAudioData.length)
                  }
                }
              } catch (e) {
                // Not JSON or other error, use original data
                console.log('[UI] ℹ️ Data appears to be pure audio (not nested JSON)')
              }

              // Store for history/message bubble playback
              if (!audioDataBuffer.current.has(responseId)) {
                audioDataBuffer.current.set(responseId, new Map())
              }
              const sentenceMap = audioDataBuffer.current.get(responseId)
              if (sentenceMap) {
                sentenceMap.set(idx, pureAudioData)
                console.log('[UI] 🎵 Stored audio chunk:', { responseId, idx, dataLength: pureAudioData.length })
              } else {
                console.error('[UI] ❌ Failed to get sentence map for response:', responseId)
              }

              // 🆕 Trigger auto-playback using handleAudioEvent (complete sentence mode)
              console.log('[UI] 🎵 Triggering auto-playback via handleAudioEvent')
              await audioManager.handleAudioEvent({
                sentence_index: idx,
                audio_data: pureAudioData,  // ✅ Use extracted pure audio data
                format: 'mp3',  // Provider returns MP3
                duration_ms: audioData.duration_ms || 0,
                response_id: responseId,
                timestamp: audioData.timestamp,
                // 🎭 Pass animation data fields (if present)
                lipsync_data: audioData.lipsync_data,
                animation_data: audioData.animation_data,
                expression_data: audioData.expression_data,
                metadata: audioData.metadata
              })
            }

            break
          }

          case 'audio_end': {
            // Use _raw to get original websocket message with all fields
            const audioData = event._raw || event
            const responseId = audioData.response_id
            const idx = audioData.idx || 0

            console.log('[UI] 🎵 audio_end:', {
              idx,
              duration_ms: audioData.duration_ms,
              response_id: responseId
            })

            // 🆕 Debounce: Clear previous timeout (if any)
            if (saveAudioTimeoutRef.current) {
              clearTimeout(saveAudioTimeoutRef.current)
              console.log('[UI] 🎵 Cleared previous save timeout (debounce)')
            }

            // 🆕 Set new timeout - only the last audio_end will execute save
            saveAudioTimeoutRef.current = setTimeout(() => {
              if (!responseId || !audioDataBuffer.current) return

              const audioMap = audioDataBuffer.current.get(responseId)
              const messageId = responseToMessageMap.current?.get(responseId)

              if (messageId && audioMap && audioMap.size > 0) {
                // Convert Map to sorted array
                const audioArray: Array<{idx: number, data: string}> = []
                audioMap.forEach((data, idx) => {
                  audioArray.push({ idx, data })
                })
                audioArray.sort((a, b) => a.idx - b.idx)

                // Store as JSON array
                const audioUrl = JSON.stringify(audioArray)
                updateMessageAudio(messageId, audioUrl)

                console.log('[UI] 🎵 Saved audio to message:', {
                  messageId,
                  responseId,
                  sentenceCount: audioArray.length
                })

                // ✅ DON'T delete buffer yet - accumulate all sentences!
                // Buffer will be cleaned up when new response starts or session ends
                console.log('[UI] 🎵 Keeping buffer for accumulation (will save all sentences)')
              } else {
                console.log('[UI] 🎵 Not saving audio - missing data:', {
                  hasResponseId: !!responseId,
                  hasMessageId: !!messageId,
                  hasAudioMap: !!audioMap,
                  audioMapSize: audioMap?.size || 0
                })
              }
            }, 500) // Wait 500ms to collect all sentences
            break
          }
          
          default:
            console.log('[ChatPage] Unhandled event type:', event.type)
            break
        }
        
      }
      
      console.log(`\n[UI] 📊 STREAM COMPLETED:`)
      console.log(`     - Total events: ${eventCount}`)
      console.log(`     - Messages added: ${processedMessages.size}`)
      console.log(`     - Final dialog chain: ${dialogChain.chainStatus || 'none'}`)
      console.log(`     - Pending turn: ${pendingTurn}`)
      console.log(`     - Session ended: ${sessionEnded}`)
      console.log(`     - Voice mode enabled: ${voiceMode}`)
      
    } catch (error) {
      console.error('[UI] ❌ Stream error:', error)
      setIsWaitingForResponse(false)
      addMessage({
        content: 'Sorry, an error occurred while processing your message.',
        role: 'assistant',
        conversationId
      })
      console.log(`[ConversationID] Saved to assistant message (catch-error): ${conversationId}`)
    } finally {
      console.log(`\n[UI] 🏁 FINALLY BLOCK:`)
      console.log(`     - Setting isStreaming = false`)
      console.log(`     - Setting isWaitingForResponse = false`)
      console.log(`     - Dialog chain status: ${dialogChain.chainStatus}`)
      console.log(`     - Should input be unlocked? ${!pendingTurn && !sessionEnded}`)
      
      setIsStreaming(false)
      setIsWaitingForResponse(false)
    }
  }

  // Stable callbacks for AvatarPanel to prevent unnecessary re-renders
  const handleAvatarPanelClose = useCallback(() => {
    console.log('AvatarPanel onClose called')
    setShowAvatarPanel(false)
  }, [])

  const handleVoiceModeChange = useCallback((enabled: boolean) => {
    console.log('Voice mode changed to:', enabled)
    setVoiceMode(enabled)
  }, [])

  return (
    <div className="relative w-full h-[calc(100vh-4rem)]">
      {/* Auth Modal */}
      <AuthModal
        isOpen={showAuthModal}
        onSuccess={handleAuthSuccess}
      />

      {/* Main Chat Container with Drop Zone */}
      <DropZone
        onImageSelect={(result) => {
          const newImage = {
            id: uuidv4(),
            base64: result.base64,
            blob: result.blob,
            size: result.compressedSize,
            width: result.width,
            height: result.height,
          }
          setUploadedImages(prev => [...prev, newImage])
          setUploadError(null)
        }}
        onError={(error) => {
          setUploadError(error)
          setTimeout(() => setUploadError(null), 3000)
        }}
        disabled={isStreaming || sessionEnded}
      >
        <div ref={chatContainerRef} className="container mx-auto max-w-4xl h-full flex flex-col p-4 relative">
          {/* Avatar Panel - positioned absolutely to the left of chat container */}
          <AvatarPanel
            isOpen={showAvatarPanel}
            voiceMode={voiceMode}
            width={avatarPanelWidth}
            onClose={handleAvatarPanelClose}
            onVoiceModeChange={handleVoiceModeChange}
          />
        {/* Messages Area */}
        <div
          ref={scrollContainerRef}
          className="flex-1 overflow-y-auto mb-4 space-y-4 scrollbar-thin"
        >
          {/* Loading indicator for pull-to-refresh */}
          {historyPagination.isLoading && (
            <div className="flex items-center justify-center py-4">
              <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
              <span className="ml-2 text-sm text-muted-foreground">Loading more messages...</span>
            </div>
          )}
          
          {/* Show hint if there are more messages to load */}
          {historyPagination.hasMore && !historyPagination.isLoading && historyMessages.length > 0 && (
            <div className="text-center py-2 text-xs text-muted-foreground">
              Pull down to load more messages
            </div>
          )}
          
          {messages.length === 0 && !historyPagination.isLoading ? (
            <div className="flex items-center justify-center h-full text-muted-foreground">
              <div className="text-center">
                <p className="text-lg mb-2">Welcome to Makoto Chat{userInfo ? `, ${userInfo.username}` : ''}</p>
                <p className="text-sm">Start a conversation by typing a message below.</p>
              </div>
            </div>
          ) : (
            <>
              {messages.map((message, index) => {
                // Use a combination of id and index to ensure uniqueness
                // This handles cases where history and session messages might have the same id
                const uniqueKey = `${message.id}-${index}`
                return (
                  <MessageBubble
                    key={uniqueKey}
                    message={message}
                    isAvatarActive={showAvatarOverlay || showAvatarPanel}
                  />
                )
              })}

              {/* Show typing bubble when waiting for response */}
              {(isWaitingForResponse || (isStreaming && localStorage.getItem('streamingEnabled') === 'false')) && (
                <TypingBubble />
              )}

              {/* Show node progress badge during streaming */}
              {streaming.isStreaming && streaming.nodeProgress.length > 0 && (
                <div className="flex justify-center my-2">
                  <NodeProgressBadge />
                </div>
              )}
            </>
          )}
          <div ref={messagesEndRef} />
        </div>

        {/* Image Preview Area */}
        <ImagePreviewList
          images={uploadedImages}
          onRemove={(id) => {
            setUploadedImages(prev => prev.filter(img => img.id !== id))
          }}
        />
        
        {/* Upload Error */}
        {uploadError && (
          <div className="text-sm text-destructive mb-2 px-2">
            {uploadError}
          </div>
        )}
        
        {/* Input Area */}
        <form onSubmit={handleSubmit} className="flex gap-2">
          <div className="flex-1 relative">
            <input
              ref={inputRef}
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder={
                sessionEnded
                  ? t('chat.inputPlaceholderEnded')
                  : pendingTurn
                  ? t('chat.inputPlaceholderWaiting')
                  : voiceMode
                  ? t('chat.inputPlaceholderVoice')
                  : t('chat.inputPlaceholder')
              }
              disabled={isStreaming || pendingTurn || sessionEnded}
              className="w-full pl-3 sm:pl-4 pr-10 sm:pr-12 py-2 sm:py-2.5 text-sm sm:text-base border rounded-lg bg-background focus:outline-none focus:ring-2 focus:ring-ring disabled:opacity-50 disabled:cursor-not-allowed"
            />
            {/* Send button inside input - animated appearance */}
            <button
              type="submit"
              disabled={isStreaming || pendingTurn || sessionEnded}
              className={cn(
                "absolute right-2 top-1/2 -translate-y-1/2 p-1.5 rounded-md hover:bg-muted disabled:opacity-50 disabled:cursor-not-allowed",
                "transition-all duration-300 ease-out",
                (input.trim() || uploadedImages.length > 0)
                  ? "opacity-100 scale-100 translate-x-0"
                  : "opacity-0 scale-75 translate-x-2 pointer-events-none"
              )}
              aria-hidden={!(input.trim() || uploadedImages.length > 0)}
            >
              {isStreaming ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <Send className="h-4 w-4" />
              )}
            </button>
          </div>
          
          {/* Right side buttons container with fixed layout */}
          <div className="flex items-center">
            {/* Voice button - always rendered but conditionally visible */}
            <Button
              type="button"
              variant="default"
              size="icon"
              onClick={() => setVoiceMode(false)}
              disabled={sessionEnded}
              title={t('chat.voiceEnabled')}
              className={cn(
                "bg-primary hover:bg-primary/90 transition-all duration-300",
                voiceMode && !showFeatureButtons
                  ? "w-10 opacity-100 scale-100 mr-2"
                  : "w-0 opacity-0 scale-0 overflow-hidden mr-0"
              )}
              tabIndex={voiceMode && !showFeatureButtons ? 0 : -1}
            >
              <Volume2 className="h-4 w-4" />
            </Button>
            
            {/* Expandable Feature Buttons Container */}
            <div className="relative flex items-center">
              {/* Expanded buttons container - always vertical layout */}
              <div className={cn(
                "overflow-hidden transition-all duration-300 ease-out",
                // Always vertical layout above input
                "absolute bottom-full right-0 mb-2",
                // Always vertical
                "flex flex-col",
                // Fixed width for vertical layout
                "w-12",
                showFeatureButtons
                  ? "max-h-[300px] opacity-100"
                  : "max-h-0 opacity-0"
              )}>
                <div className="flex flex-col-reverse bg-card rounded-lg border shadow-lg divide-y divide-border [&>*]:border-border">
                  <ImageUpload
                    onImageSelect={(result: CompressResult) => {
                      const newImage = {
                        id: uuidv4(),
                        base64: result.base64,
                        blob: result.blob,
                        size: result.compressedSize,
                        width: result.width,
                        height: result.height,
                      }
                      setUploadedImages(prev => [...prev, newImage])
                      setUploadError(null)
                    }}
                    onError={(error) => {
                      setUploadError(error)
                      setTimeout(() => setUploadError(null), 3000)
                    }}
                    disabled={isStreaming || sessionEnded}
                    className="w-10 h-10 rounded-none first:rounded-t-lg border-0 border-b hover:bg-accent"
                  />
                  <Button
                    type="button"
                    variant={voiceMode ? "default" : "ghost"}
                    size="icon"
                    onClick={() => {
                      setVoiceMode(!voiceMode)
                      // Auto-collapse feature buttons after selection
                      setShowFeatureButtons(false)
                    }}
                    disabled={sessionEnded}
                    title={voiceMode ? t('chat.voiceEnabled') : t('chat.voiceDisabled')}
                    className={cn(
                      "w-10 h-10 rounded-none border-0 border-b hover:bg-accent",
                      voiceMode && 'bg-primary hover:bg-primary/90'
                    )}
                  >
                    {voiceMode ? (
                      <Volume2 className="h-4 w-4" />
                    ) : (
                      <VolumeX className="h-4 w-4" />
                    )}
                  </Button>
                  {/* Avatar Panel button - Hidden on mobile */}
                  {!isMobile && (
                    <Button
                      type="button"
                      variant="ghost"
                      size="icon"
                      onClick={() => {
                        console.log('Avatar panel button clicked')
                        setShowAvatarPanel(!showAvatarPanel)
                      }}
                      disabled={sessionEnded}
                      title={t('chat.avatarMode')}
                      className="w-10 h-10 rounded-none border-0 border-b hover:bg-accent"
                    >
                      <User className="h-4 w-4" />
                    </Button>
                  )}
                  <Button
                    type="button"
                    variant="ghost"
                    size="icon"
                    onClick={() => {
                      console.log('Video chat button clicked, current state:', showAvatarOverlay)
                      // Check authentication before opening video chat
                      if (!isAuthenticated) {
                        console.log('[Makoto] User not authenticated, showing auth modal')
                        setShowAuthModal(true)
                        return
                      }
                      setShowAvatarOverlay(!showAvatarOverlay)
                    }}
                    disabled={sessionEnded}
                    title={t('chat.startAvatarCall')}
                    className="w-10 h-10 rounded-none border-0 border-b hover:bg-accent"
                  >
                    <Video className="h-4 w-4" />
                  </Button>
                  <Button
                    type="button"
                    variant="ghost"
                    size="icon"
                    onClick={() => {
                      if (showTopicPanel) {
                        setShowTopicPanel(false)
                      }
                      setShowToolPanel(!showToolPanel)
                      // Auto-collapse feature buttons after selection
                      setShowFeatureButtons(false)
                    }}
                    disabled={sessionEnded}
                    title={t('chat.tools')}
                    className={cn(
                      "w-10 h-10 rounded-none border-0 border-b hover:bg-accent",
                      isToolRunning && 'gradient-border-loading'
                    )}
                  >
                    <Wrench className="h-4 w-4" />
                  </Button>
                  <Button
                    type="button"
                    variant="ghost"
                    size="icon"
                    onClick={() => {
                      if (showToolPanel) {
                        setShowToolPanel(false)
                      }
                      setShowTopicPanel(!showTopicPanel)
                      // Auto-collapse feature buttons after selection
                      setShowFeatureButtons(false)
                    }}
                    disabled={sessionEnded}
                    title={t('chat.topics')}
                    className={cn(
                      "w-10 h-10 rounded-none border-0 last:border-b-0 last:rounded-b-lg hover:bg-accent",
                      showTopicPanel && 'bg-muted'
                    )}
                  >
                    <Layers className="h-4 w-4" />
                  </Button>
                </div>
              </div>
              
              {/* Toggle button */}
              <Button
                type="button"
                variant="outline"
                size="icon"
                onClick={() => setShowFeatureButtons(!showFeatureButtons)}
                disabled={sessionEnded}
                title={showFeatureButtons ? t('chat.hideFeatures') : t('chat.showFeatures')}
                className={cn(
                  "transition-all duration-500 ease-in-out",
                  showFeatureButtons && "rotate-45"
                )}
                style={{
                  borderRadius: showFeatureButtons ? '50%' : '0.5rem',
                }}
              >
                <Plus className="h-4 w-4" />
              </Button>
            </div>
          </div>
        </form>

        {/* Status Messages */}
        {pendingTurn && (
          <p className="text-xs text-muted-foreground mt-2 text-center">
            {t('chat.backgroundTasksRunning')}
          </p>
        )}
        {sessionEnded && (
          <p className="text-xs text-muted-foreground mt-2 text-center">
            {t('chat.sessionEndedMessage')}
          </p>
        )}
        </div>
      </DropZone>

      {/* Tool Panel - Separate Overlay */}
      <ToolPanel
        isOpen={showToolPanel}
        isLoading={isToolRunning}
        onClose={() => setShowToolPanel(false)}
        userId={userInfo?.user_id}
      />

      {/* Topic Panel - Separate Overlay */}
      <TopicPanel
        isOpen={showTopicPanel}
        onClose={() => setShowTopicPanel(false)}
        onTopicSelect={handleTopicSelect}
      />

      {/* Avatar Overlay */}
      <AvatarOverlay
        isOpen={showAvatarOverlay}
        onClose={() => {
          console.log('AvatarOverlay onClose called')
          setShowAvatarOverlay(false)
        }}
      />
      
      {/* Podcast Overlay */}
      <PodcastOverlay
        isOpen={showPodcastOverlay}
        onClose={() => {
          console.log('PodcastOverlay onClose called')
          setShowPodcastOverlay(false)
        }}
      />
      
      {/* Debug Store State */}
      {/* <StoreDebugger /> */}
    </div>
  )
}
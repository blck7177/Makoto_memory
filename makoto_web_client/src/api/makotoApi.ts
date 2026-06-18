import { v4 as uuidv4 } from 'uuid'
import { WebSocketClient } from './websocketClient'
import { API_CONFIG } from '../config/api.config'

// Types
export interface MakotoEvent {
  type: string
  node?: string
  content?: any
  data?: any
  session_id?: string
  idx?: number
  response_id?: string
  is_final?: boolean
  metadata?: any
  _raw?: any
}

// Broker configuration
const BROKER_URL = API_CONFIG.WS_URL

// WebSocket client instance (lazy initialized)
let wsClient: WebSocketClient | null = null

interface Message {
  id: string
  conversationId?: string
  content: string
  role: 'user' | 'assistant'
  timestamp: string
  isTaskFollowup?: boolean
  taskTag?: any
}

// User ID management is now handled by userAuth.ts
// All user authentication should go through the broker

// Session ID management
export function getOrCreateSessionId(userId: string): string {
  const SESSION_KEY = 'makoto_session_id'
  
  // Check if we have an existing session ID
  const stored = localStorage.getItem(SESSION_KEY)
  if (stored) {
    // Verify it's for the same user
    if (stored.startsWith(`${userId}_`)) {
      console.log('[Makoto] Using existing session ID:', stored)
      return stored
    }
    // Different user, clear old session
    localStorage.removeItem(SESSION_KEY)
  }
  
  // Generate new session ID
  const newSessionId = `${userId}_${Date.now()}`
  localStorage.setItem(SESSION_KEY, newSessionId)
  console.log('[Makoto] Created new session ID:', newSessionId)
  return newSessionId
}

// Legacy function for compatibility
export function generateSessionId(userId: string): string {
  return getOrCreateSessionId(userId)
}


// WebSocket support functions
export function initializeWebSocket(userId: string, username?: string): WebSocketClient {
  if (wsClient) {
    return wsClient
  }

  wsClient = new WebSocketClient({
    url: BROKER_URL,
    userId: userId,
    username: username,
    reconnectInterval: 3000,
    maxReconnectAttempts: 5
  })

  return wsClient
}

export function getWebSocketClient(): WebSocketClient | null {
  return wsClient
}

// Main streaming function via WebSocket
export async function* streamChat(
  message: string,
  userId: string,
  sessionId?: string,
  username?: string,
  voiceResponse: boolean = false,
  lipsync: boolean = false,
  images?: Array<{base64: string}>,
  conversationId?: string  // Optional, will generate if not provided
): AsyncGenerator<MakotoEvent, void, unknown> {
  // Use provided conversation_id or generate a new one
  const finalConversationId = conversationId || uuidv4()
  console.log('[Makoto] Using conversation_id:', finalConversationId)
  
  if (!wsClient) {
    wsClient = initializeWebSocket(userId, username)
    wsClient.connect()
    
    // Wait for connection
    await new Promise((resolve, reject) => {
      const timeout = setTimeout(() => {
        reject(new Error('WebSocket connection timeout'))
      }, 10000)
      
      wsClient!.once('connected', () => {
        clearTimeout(timeout)
        resolve(undefined)
      })
      
      wsClient!.once('error', (error: any) => {
        clearTimeout(timeout)
        reject(error)
      })
    })
  }

  // Create event queue for this request
  const eventQueue: MakotoEvent[] = []
  let isDone = false
  let error: any = null
  
  // Completion detection flags
  let hasPendingTasks = false
  let turnCompleted = false
  let v5ExecutionComplete = false  // Track v5 execution completion

  // Task followup tracking (simplified)
  let activeTaskFollowupExecutions = new Set<string>() // Track active task_followup executions
  let completedTaskFollowupExecutions = new Set<string>() // Track completed task_followup executions

  // Set up event listeners
  let chatEventCount = 0
  const handleChatEvent = (data: any) => {
    chatEventCount++
    const timestamp = new Date().toISOString().split('T')[1].slice(0, -1)

    // Simple debug first
    console.log(`\n[API ${timestamp}] 📨 Event #${chatEventCount}: ${data.type}`)

    // Print token content if it's a token
    if (data.type === 'token' && data.content) {
      console.log(`[API] TOKEN CONTENT: "${data.content}"`)
    }

    // Check for task followup
    const execId = data.execution_id || data.original_execution_id || data.mapped_from || 'NONE'
    const isTaskFollowup = execId !== 'NONE' && activeTaskFollowupExecutions.has(execId)

    if (isTaskFollowup) {
      console.log(`[API] 🔴🔴🔴 TASK_FOLLOWUP EVENT from execution: ${execId}`)
    }
    
    // Convert to MakotoEvent format
    // Preserve all fields from original data
    const event: MakotoEvent = {
      type: data.type,
      content: data.content,
      data: data.data || data,
      session_id: data.session_id,
      // Preserve critical streaming fields
      response_id: data.response_id,
      is_final: data.is_final,
      metadata: data.metadata,
      // Preserve idx field for audio events
      idx: data.idx,
      // Add raw data reference for debugging
      _raw: data
    } as any
    
    // Already logged above, no need for duplicate logging

    eventQueue.push(event)

    // 🎯 AUDIO EVENT DETECTION - API层日志记录（不控制流）
    if (event.type === 'audio_init' || event.type === 'audio_chunk' || event.type === 'audio_end') {
      console.log(`[API] 🎵 音频事件: ${event.type}, idx=${data.idx}, response_id=${data.response_id}`)
    }
    
    // Skip dialog_chain_update events (legacy)
    if (event.type === 'dialog_chain_update') {
      // Legacy event - skip
    } else if (event.type === 'turn_done') {
      const turnData = event.content || event  // v5 might not wrap in content
      hasPendingTasks = (turnData?.pending_tasks || []).length > 0
      turnCompleted = true

      // Debug: Log the actual turnData to understand its structure
      console.log(`[API] Turn data:`, JSON.stringify(turnData))

      console.log(`[API] ✅ TURN_DONE:`)
      console.log(`     - Pending tasks: ${hasPendingTasks ? turnData?.pending_tasks?.length : 0}`)
      console.log(`     - V5 execution complete: ${v5ExecutionComplete}`)
      console.log(`     - Active task_followup executions: ${activeTaskFollowupExecutions.size}`)

      // Check if we have active task_followup executions
      const hasActiveTaskFollowup = activeTaskFollowupExecutions.size > 0

      // Don't end stream automatically - keep alive for continuous conversation
      console.log(`[API] 💬 Turn done, stream continues for next turn`)
    } else if (event.type === 'end' || event.type === 'session_end' || event.type === 'session_complete') {
      console.log(`[API] 🔚 ${event.type.toUpperCase()} - FORCE ENDING STREAM`)
      isDone = true
    } else if (event.type === 'execution_complete') {
      // v5 execution complete event
      console.log(`[API] 🎉 EXECUTION_COMPLETE - V5 stream finished`)

      // Check if this is a task_followup execution completing
      const execId = data.execution_id || data.actual_execution_id
      if (execId && activeTaskFollowupExecutions.has(execId)) {
        console.log(`[API] 🏁 Task_followup execution completed: ${execId}`)
        activeTaskFollowupExecutions.delete(execId)
        completedTaskFollowupExecutions.add(execId)
        console.log(`[API] Remaining active task_followup executions: ${activeTaskFollowupExecutions.size}`)
      } else {
        v5ExecutionComplete = true
      }

      // Check if we have active task_followup executions
      const hasActiveTaskFollowup = activeTaskFollowupExecutions.size > 0

      // Don't end stream - keep listening for continuous conversation
      if (hasActiveTaskFollowup) {
        console.log(`[API] ⏳ ${activeTaskFollowupExecutions.size} active task_followup(s)`)
      }
      // Stream stays alive for continuous conversation
    } else if (event.type === 'error') {
      // Only end stream on critical errors, not all errors
      if (event.content?.critical) {
        console.log(`[API] ❌ Critical error - ENDING STREAM`)
        isDone = true
      } else {
        console.log(`[API] ⚠️ Non-critical error: ${event.content?.error || 'Unknown error'}`)
        // Don't end stream on non-critical errors
      }
    }
  }

  const handleError = (err: any) => {
    error = err
    isDone = true
  }

  // Handle new execution notifications from task_followup
  const handleNewExecution = (data: any) => {
    const newExecId = data.new
    const originalExecId = data.original
    const reason = data.reason

    console.log(`[API] 🚨 NEW_EXECUTION:`, {
      original: originalExecId,
      new: newExecId,
      reason
    })

    // Track task_followup executions
    if (reason === 'task_followup' && newExecId) {
      activeTaskFollowupExecutions.add(newExecId)
      console.log(`[API] 🎯 Tracking task_followup: ${newExecId}, active: ${activeTaskFollowupExecutions.size}`)
    }
  }

  // Clear any existing listeners first to prevent accumulation
  wsClient.removeAllListeners('chat-event')
  wsClient.removeAllListeners('server-error')
  wsClient.removeAllListeners('new-execution')

  // Add new listeners
  wsClient.on('chat-event', handleChatEvent)
  wsClient.on('server-error', handleError)
  wsClient.on('new-execution', handleNewExecution)

  try {
    // Send message with voice response flag, lipsync flag, conversation_id, and images
    const sent = wsClient.sendMessage(message, sessionId, voiceResponse, lipsync, finalConversationId, images)
    if (!sent) {
      throw new Error('Failed to send message via WebSocket')
    }

    // Yield events as they arrive
    let yieldCount = 0
    console.log('[API] 🚀 Starting event stream')
    while (!isDone) {
      if (error) {
        console.log('[API] ❌ Error detected:', error.message)
        throw error
      }

      // No timeout - stream stays alive for continuous conversation

      while (eventQueue.length > 0) {
        const event = eventQueue.shift()!
        // Add unique ID for tracking
        ;(event as any)._id = uuidv4()
        yieldCount++
        yield event
      }

      // Wait a bit before checking again
      await new Promise(resolve => setTimeout(resolve, 10))
    }
    
    console.log(`[API] 📊 STREAM ENDED:`)
    console.log(`     - Total events: ${yieldCount}`)
    console.log(`     - Final v5 status: ${v5ExecutionComplete ? 'complete' : 'incomplete'}`)
    console.log(`     - V5 execution complete: ${v5ExecutionComplete}`)
    console.log(`     - Remaining queue: ${eventQueue.length}`)

    // Process any remaining events
    while (eventQueue.length > 0) {
      const event = eventQueue.shift()!
      ;(event as any)._id = uuidv4()
      console.log(`[API] 📤 Yielding queued event: ${event.type}`)
      yield event
    }
  } finally {
    // Clean up listeners - use removeAllListeners since handler references may not match
    wsClient.removeAllListeners('chat-event')
    wsClient.removeAllListeners('server-error')
  }
}

export function disconnect() {
  if (wsClient) {
    wsClient.disconnect()
    wsClient = null
    console.log('[Makoto] WebSocket disconnected')
  }
}

// Fetch conversation history from broker
export async function fetchConversationHistory(
  userId: string,
  limit: number = 20,
  offset: number = 0
): Promise<{
  conversations: Message[],
  pagination: {
    total: number,
    limit: number,
    offset: number,
    has_more: boolean
  }
}> {
  // Import AuthService
  const { AuthService } = await import('../utils/auth')
  
  try {
    const response = await fetch(
      API_CONFIG.CONVERSATION.HISTORY(userId, limit, offset),
      {
        method: 'GET',
        headers: {
          'Content-Type': 'application/json',
          ...AuthService.getAuthHeaders()
        },
      }
    )
    
    if (!response.ok) {
      // Handle 401 - token expired
      if (response.status === 401) {
        // Try to refresh token
        if (await AuthService.refreshToken()) {
          // Retry the request with new token
          return fetchConversationHistory(userId, limit, offset)
        } else {
          // Refresh failed, redirect to login
          window.location.href = '/'
          throw new Error('Authentication required')
        }
      }
      throw new Error(`Failed to fetch conversation history: ${response.statusText}`)
    }
    
    const data = await response.json()
    
    console.log('[fetchConversationHistory] Raw data from server:', data.conversations.map((c: any) => ({
      id: c.id,
      timestamp: c.timestamp,
      input: c.user_input.substring(0, 20)
    })))
    
    // Transform the conversations to the Message format expected by the client
    // Note: data.conversations is already in DESC order (newest first) from the database
    
    // First reverse the conversations array to get oldest first
    const conversationsOldestFirst = [...data.conversations].reverse()
    
    const conversations: Message[] = conversationsOldestFirst.map((conv: any) => {
      // Each conversation has user_input and response, and optionally task_response
      const messages: Message[] = []

      // Parse the original timestamp
      const baseTime = new Date(conv.timestamp)

      // 1. User message gets the original timestamp (T)
      messages.push({
        id: `${conv.id}-user`,
        conversationId: conv.id,
        content: conv.user_input,
        role: 'user' as const,
        timestamp: conv.timestamp
      })

      // 2. Assistant initial response gets timestamp T + 1s
      const assistantTime = new Date(baseTime.getTime() + 1000)
      messages.push({
        id: `${conv.id}-assistant`,
        conversationId: conv.id,
        content: conv.response,
        role: 'assistant' as const,
        timestamp: assistantTime.toISOString()
      })

      // 3. Task followup response gets timestamp T + 2s (only if exists)
      if (conv.task_response) {
        const taskTime = new Date(baseTime.getTime() + 2000)
        messages.push({
          id: `${conv.id}-task`,
          conversationId: conv.id,
          content: conv.task_response,
          role: 'assistant' as const,
          timestamp: taskTime.toISOString(),
          isTaskFollowup: true,
          taskTag: conv.tag
        })
      }

      return messages
    }).flat()
    
    console.log('[fetchConversationHistory] Transformed messages:', conversations.map(m => {
      const date = new Date(m.timestamp)
      return {
        id: m.id,
        role: m.role,
        timestamp: m.timestamp,
        localTime: date.toLocaleTimeString('en-US', { hour: 'numeric', minute: '2-digit', hour12: true }),
        content: m.content.substring(0, 20) + '...'
      }
    }))
    
    return {
      conversations,
      pagination: data.pagination
    }
  } catch (error) {
    console.error('[Makoto] Error fetching conversation history:', error)
    throw error
  }
}

// Export the interface
// Podcast generation function
export async function generatePodcast(
  userId: string,
  keywords: string[]
): Promise<{
  status: string
  task_id?: string
  message?: string
  error?: string
}> {
  // Import AuthService
  const { AuthService } = await import('../utils/auth')
  
  try {
    console.log('[Podcast] Generating podcast for user:', userId, 'with keywords:', keywords)
    
    const response = await fetch(API_CONFIG.PODCAST.GENERATE, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...AuthService.getAuthHeaders()
      },
      body: JSON.stringify({
        user_id: userId,
        keywords: keywords
      })
    })
    
    if (!response.ok) {
      if (response.status === 401) {
        if (await AuthService.refreshToken()) {
          return generatePodcast(userId, keywords)
        } else {
          window.location.href = '/'
          throw new Error('Authentication required')
        }
      }
      const errorText = await response.text()
      throw new Error(`Failed to generate podcast: ${response.statusText} - ${errorText}`)
    }
    
    const data = await response.json()
    console.log('[Podcast] Generation started:', data)
    
    return data
  } catch (error) {
    console.error('[Podcast] Error generating podcast:', error)
    return {
      status: 'error',
      error: error instanceof Error ? error.message : 'Unknown error'
    }
  }
}

// Fetch podcast keywords for user
export async function fetchPodcastKeywords(
  userId: string
): Promise<{
  success: boolean
  data?: {
    keywords: string[]
    generated_at: string
    source_distribution: {
      podcast_history: string[]
      knowledge_graph: string[]
      user_profile: string[]
      conversation: string[]
    }
    user_id: string
    age_hours: number
    status: string
  }
  error?: string
}> {
  const { AuthService } = await import('../utils/auth')
  
  try {
    console.log('[Podcast] Fetching keywords for user:', userId)
    
    const response = await fetch(
      API_CONFIG.PODCAST.KEYWORDS(userId),
      {
        method: 'GET',
        headers: {
          'Content-Type': 'application/json',
          ...AuthService.getAuthHeaders()
        }
      }
    )
    
    if (!response.ok) {
      if (response.status === 401) {
        if (await AuthService.refreshToken()) {
          return fetchPodcastKeywords(userId)
        } else {
          window.location.href = '/'
          throw new Error('Authentication required')
        }
      }
      const errorText = await response.text()
      throw new Error(`Failed to fetch keywords: ${response.statusText} - ${errorText}`)
    }
    
    const data = await response.json()
    console.log('[Podcast] Keywords fetched:', data)
    
    return {
      success: true,
      data: data
    }
  } catch (error) {
    console.error('[Podcast] Error fetching keywords:', error)
    return {
      success: false,
      error: error instanceof Error ? error.message : 'Unknown error'
    }
  }
}

// Fetch recent completed podcasts
export async function fetchRecentPodcasts(
  userId: string,
  limit: number = 5
): Promise<{
  success: boolean
  data?: {
    user_id: string
    count: number
    podcasts: Array<{
      execution_id: string
      keywords: string[]
      created_at: string
      final_content?: string
      summary?: string
      audio_upload?: {
        object_id: string
        size_bytes: number
        upload_time: string
      }
    }>
  }
  error?: string
}> {
  const { AuthService } = await import('../utils/auth')
  
  try {
    console.log('[Podcast] Fetching recent podcasts for user:', userId)
    
    const response = await fetch(
      API_CONFIG.PODCAST.RECENT(userId, limit),
      {
        method: 'GET',
        headers: {
          'Content-Type': 'application/json',
          ...AuthService.getAuthHeaders()
        }
      }
    )
    
    if (!response.ok) {
      if (response.status === 401) {
        if (await AuthService.refreshToken()) {
          return fetchRecentPodcasts(userId, limit)
        } else {
          window.location.href = '/'
          throw new Error('Authentication required')
        }
      }
      const errorText = await response.text()
      throw new Error(`Failed to fetch recent podcasts: ${response.statusText} - ${errorText}`)
    }
    
    const data = await response.json()
    console.log('[Podcast] Recent podcasts fetched:', data)
    
    // Transform the response to match expected format
    if (data.status === 'success') {
      return {
        success: true,
        data: {
          user_id: data.user_id,
          count: data.count,
          podcasts: data.podcasts.map((p: any) => ({
            execution_id: p.execution_id,
            keywords: p.keywords || [],
            created_at: p.created_at,
            final_content: p.final_content,
            summary: p.summary,
            audio_upload: p.audio_upload
          }))
        }
      }
    } else {
      return {
        success: false,
        error: data.message || 'Failed to fetch podcasts'
      }
    }
  } catch (error) {
    console.error('[Podcast] Error fetching recent podcasts:', error)
    return {
      success: false,
      error: error instanceof Error ? error.message : 'Unknown error'
    }
  }
}

// Fetch specific podcast detail with full content
export async function fetchPodcastDetail(
  userId: string,
  executionId: string
): Promise<{
  success: boolean
  data?: {
    execution_id: string
    final_content?: string
    audio_upload?: {
      object_id: string
      size_bytes: number
      upload_time: string
    }
  }
  error?: string
}> {
  const { AuthService } = await import('../utils/auth')
  
  try {
    console.log('[Podcast] Fetching podcast detail:', executionId)
    
    const response = await fetch(
      API_CONFIG.PODCAST.TASK(executionId, userId),
      {
        method: 'GET',
        headers: {
          'Content-Type': 'application/json',
          ...AuthService.getAuthHeaders()
        }
      }
    )
    
    if (!response.ok) {
      if (response.status === 401) {
        if (await AuthService.refreshToken()) {
          return fetchPodcastDetail(userId, executionId)
        } else {
          window.location.href = '/'
          throw new Error('Authentication required')
        }
      }
      const errorText = await response.text()
      throw new Error(`Failed to fetch podcast detail: ${response.statusText} - ${errorText}`)
    }
    
    const data = await response.json()
    console.log('[Podcast] Podcast detail fetched:', data.execution_id)
    
    // Extract final_content from results
    return {
      success: true,
      data: {
        execution_id: data.execution_id,
        final_content: data.results?.final_content,
        audio_upload: data.results?.audio_upload
      }
    }
  } catch (error) {
    console.error('[Podcast] Error fetching podcast detail:', error)
    return {
      success: false,
      error: error instanceof Error ? error.message : 'Unknown error'
    }
  }
}

export default { initializeWebSocket, streamChat, disconnect, fetchConversationHistory, generatePodcast }

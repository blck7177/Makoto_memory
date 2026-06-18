export interface WebSocketMessage {
  type: string
  content?: any
  data?: any
  session_id?: string
  [key: string]: any
}

export interface WebSocketConfig {
  url: string
  userId: string
  username?: string
  reconnectInterval?: number
  maxReconnectAttempts?: number
}

// Simple event emitter for browser
class EventEmitter {
  private events: Map<string, Set<Function>> = new Map()

  on(event: string, handler: Function): void {
    if (!this.events.has(event)) {
      this.events.set(event, new Set())
    }
    this.events.get(event)!.add(handler)
  }

  once(event: string, handler: Function): void {
    const onceHandler = (...args: any[]) => {
      handler(...args)
      this.off(event, onceHandler)
    }
    this.on(event, onceHandler)
  }

  off(event: string, handler: Function): void {
    const handlers = this.events.get(event)
    if (handlers) {
      handlers.delete(handler)
    }
  }

  emit(event: string, ...args: any[]): void {
    const handlers = this.events.get(event)
    if (handlers) {
      handlers.forEach(handler => {
        try {
          handler(...args)
        } catch (error) {
          console.error(`Error in event handler for ${event}:`, error)
        }
      })
    }
  }

  removeAllListeners(event?: string): void {
    if (event) {
      if (this.events.has(event)) {
        this.events.get(event)!.clear()
      }
    } else {
      this.events.clear()
    }
  }
}

export class WebSocketClient extends EventEmitter {
  private ws: WebSocket | null = null
  private config: WebSocketConfig
  private reconnectAttempts = 0
  private reconnectTimer: number | null = null
  private isIntentionallyClosed = false
  private messageQueue: WebSocketMessage[] = []
  private pingTimer: number | null = null
  private pingInterval = 30000 // 30 seconds
  // Execution ID mapping for task_followup responses
  private executionMappings: Map<string, string> = new Map() // new_exec_id -> original_exec_id

  constructor(config: WebSocketConfig) {
    super()
    this.config = {
      reconnectInterval: 5000,
      maxReconnectAttempts: 10,
      ...config
    }
  }

  async connect(): Promise<void> {
    if (this.ws?.readyState === WebSocket.OPEN) {
      return
    }

    // Get auth token
    const { AuthService } = await import('../utils/auth')
    const session = AuthService.getSession()
    
    if (!session?.access_token) {
      console.error('[WebSocket] No authentication token available')
      throw new Error('Authentication required')
    }

    this.isIntentionallyClosed = false
    // Include token as query parameter
    const wsUrl = `${this.config.url}/ws/client/${this.config.userId}?token=${encodeURIComponent(session.access_token)}`
    
    console.log('[WebSocket] Connecting with authentication to:', `${this.config.url}/ws/client/${this.config.userId}`)
    
    try {
      this.ws = new WebSocket(wsUrl)
      this.setupEventHandlers()
    } catch (error) {
      console.error('[WebSocket] Connection error:', error)
      this.handleReconnect()
    }
  }

  private setupEventHandlers(): void {
    if (!this.ws) return

    this.ws.onopen = () => {
      console.log('[WebSocket] Connected')
      this.reconnectAttempts = 0
      this.emit('connected')
      
      // Start ping timer
      this.startPingTimer()
      
      // Flush message queue
      while (this.messageQueue.length > 0) {
        const message = this.messageQueue.shift()
        if (message) {
          this.send(message)
        }
      }
    }

    this.ws.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data) as WebSocketMessage

        // Event tracking log with timestamp
        const timestamp = new Date().toISOString().split('T')[1].slice(0, -1)
        console.log(`\n[WS ${timestamp}] 📥 EVENT: ${data.type}`)

        // 🎯 AUDIO EVENT DETECTION - 简化音频事件日志
        if (data.type === 'audio_init' || data.type === 'audio_chunk' || data.type === 'audio_end' || data.type === 'audio') {
          console.log(`\n${'='.repeat(60)}`)
          console.log(`[WS AUDIO] 🔊 ${data.type}`)
          console.log(`[WS AUDIO] exec_id: ${data.execution_id?.substring(0, 8)}... | idx: ${data.idx} | response_id: ${data.response_id}`)

          // 简化的数据字段显示
          const dataKeys = data.data ? Object.keys(data.data) : []
          if (dataKeys.length > 0) {
            console.log(`[WS AUDIO] data 字段: ${dataKeys.length}个 (${dataKeys.slice(0, 3).join(', ')}${dataKeys.length > 3 ? '...' : ''})`)
          }

          // 动画数据概要
          if (data.lipsync_data?.timeline) {
            console.log(`[WS AUDIO] lipsync: ${data.lipsync_data.timeline.length} frames`)
          }
          if (data.animation_data?.timeline) {
            console.log(`[WS AUDIO] animation: ${data.animation_data.timeline.length} frames`)
          }
          if (data.expression_data?.timeline) {
            console.log(`[WS AUDIO] expression: ${data.expression_data.timeline.length} frames`)
          }

          console.log(`${'='.repeat(60)}\n`)
        }

        // Log key event data based on type
        switch (data.type) {
          case 'turn_done':
            console.log(`[WS] ✅ TURN_DONE - pending_tasks: ${data.content?.pending_tasks?.length || 0}, dialog_pending: ${data.content?.dialog_pending || 0}`)
            break
          // Skip dialog_chain_update (legacy)
            break
          case 'response':
            console.log(`[WS] 💬 RESPONSE - length: ${data.content?.length || 0}, has msg_id: ${!!data.data?.msg_id}`)
            break
          case 'end':
          case 'session_end':
            console.log(`[WS] 🔚 SESSION END`)
            break
        }
        
        // Emit specific events based on message type
        this.emit('message', data)
        this.emit(data.type, data)
        
        // Handle specific message types
        switch (data.type) {
          case 'connected':
            this.emit('server-connected', data)
            break
          
          case 'session_start':
            this.emit('session-start', data)
            break
          
          case 'session_end':
            this.emit('session-end', data)
            break
          
          case 'error':
            this.emit('server-error', data)
            break

          case 'new_execution':
            // Handle new execution notification for task_followup
            this.handleNewExecution(data)
            // Note: handleNewExecution already emits the 'new-execution' event
            break

          // Chat message types
          case 'token':
          case 'response':
          case 'tool_progress':
          case 'turn_done':
          case 'dialog_chain_update': // Legacy
          case 'end':
          // v5 streaming events
          case 'stream_start':
          case 'stream_end':
          case 'node_complete':
          case 'execution_complete':
          case 'execution_error':
          // Audio streaming events
          case 'audio_init':
          case 'audio_chunk':
          case 'audio_end':
            // Map execution_id to original if needed
            this.mapExecutionIdAndEmit(data)
            break

          // Podcast progress events
          case 'podcast_progress':
            console.log('[WS] 🎙️ PODCAST_PROGRESS:', {
              node: data.node,
              progress: data.progress,
              execution_id: data.execution_id
            })
            this.emit('podcast-progress', data)
            break
            
          case 'podcast_complete':
            console.log('[WS] 🎙️ PODCAST_COMPLETE:', {
              execution_id: data.execution_id,
              status: data.status
            })
            this.emit('podcast-complete', data)
            break
            
          case 'podcast_error':
            console.log('[WS] 🎙️❌ PODCAST_ERROR:', {
              execution_id: data.execution_id,
              error: data.error,
              details: data.details
            })
            this.emit('podcast-error', data)
            break
            
          // Audio streaming message type
          case 'audio':
            console.log('[WS] Audio event (v5):', {
              type: data.type,
              response_id: data.response_id,
              sentence_index: data.sentence_index
            })
            this.emit('audio-event', data)
            this.emit('chat-event', data) // Also emit as chat event for main handler
            break
            
          default:
            // If message has routing info or looks like a chat message, emit it
            if (data._routed_from || data._session_id || data.content !== undefined) {
              console.log('[WS] Routing unknown type as chat-event:', data.type)
              this.emit('chat-event', data)
            }
            break
        }
      } catch (error) {
        console.error('[WebSocket] Error parsing message:', error)
      }
    }

    this.ws.onerror = (error) => {
      console.error('[WebSocket] Error:', error)
      this.emit('error', error)
    }

    this.ws.onclose = (event) => {
      console.log('[WebSocket] Disconnected:', event.code, event.reason)
      this.emit('disconnected', { code: event.code, reason: event.reason })
      
      // Stop ping timer
      this.stopPingTimer()
      
      if (!this.isIntentionallyClosed) {
        this.handleReconnect()
      }
    }
  }

  private handleReconnect(): void {
    if (this.reconnectAttempts >= this.config.maxReconnectAttempts!) {
      console.error('[WebSocket] Max reconnection attempts reached')
      this.emit('max-reconnects-reached')
      return
    }

    this.reconnectAttempts++
    const delay = this.config.reconnectInterval! * Math.pow(1.5, this.reconnectAttempts - 1)
    
    console.log(`[WebSocket] Reconnecting in ${delay}ms (attempt ${this.reconnectAttempts})`)
    
    this.reconnectTimer = window.setTimeout(() => {
      this.connect()
    }, delay)
  }

  private startPingTimer(): void {
    // Clear any existing timer
    this.stopPingTimer()
    
    // Start new ping timer
    this.pingTimer = window.setInterval(() => {
      if (this.isConnected()) {
        console.log('[WebSocket] Sending ping')
        this.sendPing()
      }
    }, this.pingInterval)
    
    console.log('[WebSocket] Ping timer started (interval: 30s)')
  }

  private stopPingTimer(): void {
    if (this.pingTimer) {
      window.clearInterval(this.pingTimer)
      this.pingTimer = null
      console.log('[WebSocket] Ping timer stopped')
    }
  }

  send(message: WebSocketMessage): boolean {
    if (this.ws?.readyState === WebSocket.OPEN) {
      try {
        this.ws.send(JSON.stringify(message))
        return true
      } catch (error) {
        console.error('[WebSocket] Error sending message:', error)
        return false
      }
    } else {
      console.log('[WebSocket] Not connected, queuing message')
      this.messageQueue.push(message)
      return false
    }
  }

  sendMessage(content: string, sessionId?: string, voiceResponse: boolean = false, lipsync: boolean = false, conversationId?: string, images?: Array<{base64: string}>): boolean {
    const message: WebSocketMessage = {
      type: 'message',
      content,
      session_id: sessionId,
      voice_response: voiceResponse,
      lipsync: lipsync,
      conversation_id: conversationId,
      timestamp: new Date().toISOString()
    }
    
    // Include username if available
    if (this.config.username) {
      message.username = this.config.username
    }
    
    // Include images as image_description if provided
    if (images && images.length > 0) {
      // Send all images as an array in image_description field
      message.image_description = images.map(img => img.base64)
      console.log('[WebSocket] Sending message with', images.length, 'image(s)')
    }
    
    console.log('[WebSocket] Sending message with voice_response:', voiceResponse, 'lipsync:', lipsync)

    return this.send(message)
  }

  sendPing(): boolean {
    return this.send({ type: 'ping' })
  }

  endSession(sessionId: string): boolean {
    return this.send({
      type: 'end_session',
      session_id: sessionId
    })
  }

  private handleNewExecution(data: WebSocketMessage): void {
    const newExecId = data.new_execution_id
    const originalExecId = data.original_execution_id
    const reason = data.reason
    const taskId = data.task_id

    console.log('[WS] 🔄 NEW_EXECUTION notification received:')
    console.log(`  Original: ${originalExecId}`)
    console.log(`  New: ${newExecId}`)
    console.log(`  Reason: ${reason}`)
    console.log(`  Task: ${taskId}`)

    // Resolve transitive mappings to get the final original ID
    let finalOriginalId = originalExecId

    // Keep following the chain until we reach the true original
    while (this.executionMappings.has(finalOriginalId)) {
      const previousId = finalOriginalId
      finalOriginalId = this.executionMappings.get(finalOriginalId)!
      console.log(`[WS] 🔗 Resolving transitive mapping: ${previousId} -> ${finalOriginalId}`)
    }

    // If we found a transitive mapping, log it
    if (finalOriginalId !== originalExecId) {
      console.log(`[WS] ✅ Resolved transitive mapping: ${newExecId} -> ${originalExecId} -> ${finalOriginalId}`)
    }

    // Store the mapping directly to the final original ID
    this.executionMappings.set(newExecId, finalOriginalId)

    console.log(`[WS] Execution mapping stored: ${newExecId} -> ${finalOriginalId}`)

    // Emit event for UI notification (optional)
    this.emit('new-execution', {
      original: finalOriginalId,  // Use the resolved original ID
      new: newExecId,
      reason: reason,
      taskId: taskId
    })
  }

  private mapExecutionIdAndEmit(data: WebSocketMessage): void {
    // Check if this message has an execution_id that needs mapping
    const execId = data.execution_id

    if (execId && this.executionMappings.has(execId)) {
      const originalExecId = this.executionMappings.get(execId)
      console.log(`[WS] Mapping execution ${execId} -> ${originalExecId} for ${data.type}`)

      // Create a modified message with the original execution_id
      const mappedData = {
        ...data,
        original_execution_id: originalExecId,
        mapped_from: execId,
        // Keep the original execution_id for reference
        actual_execution_id: execId,
        // Use the original execution_id for client handling
        execution_id: originalExecId
      }

      this.emit('chat-event', mappedData)
    } else {
      // No mapping needed, emit as-is
      this.emit('chat-event', data)
    }
  }

  disconnect(): void {
    this.isIntentionallyClosed = true

    // Clear execution mappings
    this.executionMappings.clear()
    
    // Stop all timers
    this.stopPingTimer()
    
    if (this.reconnectTimer) {
      window.clearTimeout(this.reconnectTimer)
      this.reconnectTimer = null
    }
    
    if (this.ws) {
      this.ws.close(1000, 'Client disconnect')
      this.ws = null
    }
    
    this.messageQueue = []
  }

  isConnected(): boolean {
    return this.ws?.readyState === WebSocket.OPEN
  }

  getReadyState(): number {
    return this.ws?.readyState ?? WebSocket.CLOSED
  }
}
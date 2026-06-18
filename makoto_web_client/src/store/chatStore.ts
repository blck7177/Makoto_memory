import { create } from 'zustand'
import { persist } from 'zustand/middleware'
import { v4 as uuidv4 } from 'uuid'

export interface Message {
  id: string
  conversationId?: string  // The conversation ID from backend (for feedback tracking)
  content: string
  role: 'user' | 'assistant'
  timestamp: Date
  audioUrl?: string  // Base64 encoded audio data for TTS responses
  voiceResponse?: boolean  // Whether this message was created with voice_response=true
  isTaskFollowup?: boolean  // Indicates this is a task completion message
  taskTag?: any  // Task metadata from backend
}

export interface TaskProgress {
  taskId: string
  progress: number
  toolName: string
  message?: string
}

export interface TaskDone {
  taskId: string
  summary: string
  ok: boolean
}

export type Task = TaskProgress | TaskDone

interface DialogChainState {
  chainId: string | null
  chainStatus: 'pending_decision' | 'continuing' | 'completed' | null
  segmentIndex: number
  reason: string | null
}

// v5 Streaming state
interface StreamingState {
  isStreaming: boolean
  executionId: string | null
  responseId: string | null
  tokenCount: number
  nodeProgress: string[]  // Track completed nodes
  streamStartTime: Date | null
  streamEndTime: Date | null
}

interface ChatState {
  // Two-tier data structure
  historyMessages: Message[]  // Messages loaded from database
  sessionMessages: Message[]  // Messages from current session
  
  tasks: Record<string, Task>
  pendingTurn: boolean
  sessionEnded: boolean
  sessionId: string | null
  dialogChain: DialogChainState
  streaming: StreamingState  // v5 streaming state
  
  // Pagination state
  historyPagination: {
    total: number
    offset: number
    hasMore: boolean
    isLoading: boolean
  }
  
  // Actions
  addMessage: (message: Omit<Message, 'id' | 'timestamp'> & { id?: string }) => void
  updateMessage: (id: string, content: string) => void
  updateMessageAudio: (id: string, audioUrl: string) => void
  appendToMessage: (id: string, content: string) => void
  replaceMessage: (id: string, newContent: string) => void
  updateTask: (task: Task) => void
  setPendingTurn: (pending: boolean) => void
  setSessionEnded: (ended: boolean) => void
  setSessionId: (id: string) => void
  updateDialogChain: (update: Partial<DialogChainState>) => void
  updateStreaming: (update: Partial<StreamingState>) => void  // v5 streaming
  reset: () => void
  loadHistory: (messages: Message[]) => void
  appendHistory: (messages: Message[]) => void
  setHistoryPagination: (pagination: Partial<ChatState['historyPagination']>) => void
  clearSession: () => void
  
  // Computed getter
  getAllMessages: () => Message[]
}

export const useChatStore = create<ChatState>()(
  persist(
    (set, get) => ({
  historyMessages: [],
  sessionMessages: [],
  tasks: {},
  pendingTurn: false,
  sessionEnded: false,
  sessionId: null,
  dialogChain: {
    chainId: null,
    chainStatus: null,
    segmentIndex: 0,
    reason: null
  },
  streaming: {
    isStreaming: false,
    executionId: null,
    responseId: null,
    tokenCount: 0,
    nodeProgress: [],
    streamStartTime: null,
    streamEndTime: null
  },
  historyPagination: {
    total: 0,
    offset: 0,
    hasMore: true,
    isLoading: false
  },
  
  addMessage: (message) => set((state) => ({
    sessionMessages: [...state.sessionMessages, {
      ...message,
      id: message.id || uuidv4(),
      timestamp: new Date()
    }]
  })),
  
  updateMessage: (id, content) => set((state) => ({
    sessionMessages: state.sessionMessages.map(msg =>
      msg.id === id ? { ...msg, content } : msg
    )
  })),
  
  updateMessageAudio: (id, audioUrl) => set((state) => ({
    sessionMessages: state.sessionMessages.map(msg =>
      msg.id === id ? { ...msg, audioUrl, voiceResponse: true } : msg
    )
  })),
  
  appendToMessage: (id, content) => set((state) => ({
    sessionMessages: state.sessionMessages.map(msg =>
      msg.id === id ? { ...msg, content: msg.content + content } : msg
    )
  })),
  
  replaceMessage: (id, newContent) => set((state) => ({
    sessionMessages: state.sessionMessages.map(msg =>
      msg.id === id ? { ...msg, content: newContent } : msg
    )
  })),
  
  updateTask: (task) => set((state) => ({
    tasks: { ...state.tasks, [task.taskId]: task }
  })),
  
  setPendingTurn: (pending) => set({ pendingTurn: pending }),
  
  setSessionEnded: (ended) => set({ sessionEnded: ended }),
  
  setSessionId: (id) => set({ sessionId: id }),
  
  updateDialogChain: (update) => set((state) => ({
    dialogChain: { ...state.dialogChain, ...update }
  })),
  
  updateStreaming: (update) => set((state) => ({
    streaming: { ...state.streaming, ...update }
  })),
  
  reset: () => set({
    historyMessages: [],
    sessionMessages: [],
    tasks: {},
    pendingTurn: false,
    sessionEnded: false,
    sessionId: null,
    dialogChain: {
      chainId: null,
      chainStatus: null,
      segmentIndex: 0,
      reason: null
    },
    streaming: {
      isStreaming: false,
      executionId: null,
      responseId: null,
      tokenCount: 0,
      nodeProgress: [],
      streamStartTime: null,
      streamEndTime: null
    },
    historyPagination: {
      total: 0,
      offset: 0,
      hasMore: true,
      isLoading: false
    }
  }),
  
  loadHistory: (messages) => {
    console.log('[Store] loadHistory called with', messages.length, 'messages')
    set({ historyMessages: messages })
  },
  
  appendHistory: (messages) => {
    console.log('[Store] appendHistory called with', messages.length, 'messages')
    set((state) => ({
      historyMessages: [...messages, ...state.historyMessages]
    }))
  },
  
  setHistoryPagination: (pagination) => set((state) => ({
    historyPagination: { ...state.historyPagination, ...pagination }
  })),
  
  clearSession: () => set({
    sessionMessages: [],
    tasks: {},
    pendingTurn: false,
    sessionEnded: false
  }),
  
  getAllMessages: () => {
    const state = get()
    // Combine all messages and sort by timestamp (oldest to newest)
    const allMessages = [...state.historyMessages, ...state.sessionMessages]
    
    // Ensure all timestamps are properly parsed as Date objects
    const sorted = allMessages.sort((a, b) => {
      const timeA = a.timestamp instanceof Date ? a.timestamp.getTime() : new Date(a.timestamp).getTime()
      const timeB = b.timestamp instanceof Date ? b.timestamp.getTime() : new Date(b.timestamp).getTime()
      return timeA - timeB  // Oldest first (at top), newest last (at bottom)
    })
    
    // Enhanced debug logging
    if (sorted.length > 0) {
      console.log('[Store] Message sorting debug:')
      sorted.forEach((m, idx) => {
        const timestamp = m.timestamp instanceof Date ? m.timestamp : new Date(m.timestamp)
        console.log(`  [${idx}] ${m.role} - ${timestamp.toISOString()} (${timestamp.toLocaleTimeString()}) - "${m.content.substring(0, 30)}..."`)
      })
    }
    
    return sorted
  }
    }),
    {
      name: 'makoto-chat-store', // unique name for localStorage
      // Only persist session messages (without audio) and session ID
      partialize: (state) => ({
        sessionMessages: state.sessionMessages.map(msg => ({
          ...msg,
          audioUrl: undefined // Don't persist audio data to localStorage
        })),
        sessionId: state.sessionId
      })
    }
  )
)

// Selector for combined messages
export const useMessages = () => {
  const historyMessages = useChatStore(state => state.historyMessages)
  const sessionMessages = useChatStore(state => state.sessionMessages)
  return [...historyMessages, ...sessionMessages]
}
# Makoto Agent API Communication Guide

This document provides a comprehensive guide for integrating with the Makoto Agent backend API from the new frontend application.

## Overview

The Makoto Agent uses Server-Sent Events (SSE) for real-time streaming communication between the frontend and backend. This allows for token-by-token streaming of responses and real-time updates on background tasks.

## Backend Configuration

- **Base URL**: `http://localhost:8000`
- **Main Endpoint**: `POST /chat/stream`
- **Protocol**: Server-Sent Events (SSE)
- **CORS**: Enabled for all origins

## API Endpoints

### 1. Streaming Chat Endpoint

**URL**: `POST /chat/stream`

**Request Body**:
```typescript
interface ChatRequest {
  message: string;        // User's message
  user_id?: string;       // Optional: Persistent user identifier
  session_id?: string;    // Optional: Session identifier for context
}
```

**Response**: Server-Sent Events stream

## SSE Event Types

The backend sends various event types through the SSE stream:

### 1. Token Event
```typescript
{
  type: "token",
  node: string,           // Usually "llm"
  content: string,        // Single token or chunk of text
  data: {
    msg_id: string,      // Message ID for tracking
    // ... other metadata
  }
}
```

### 2. Response Event
```typescript
{
  type: "response",
  node: string,           // Node that generated the response
  content: string | {     // Complete response or structured data
    summary?: string,
    // ... other fields
  },
  data: {
    replace_id?: string,  // ID of message to replace
    msg_id: string,
    // ... other metadata
  }
}
```

### 3. Tool Progress Event
```typescript
{
  type: "tool_progress",
  content: {
    task_id: string,
    progress: number,     // 0-100
    tool_name: string,
    message?: string,
  }
}
```

### 4. Turn Done Event
```typescript
{
  type: "turn_done",
  content: {
    pending_tasks: string[],      // List of pending task IDs
    followup_pending: number,     // Number of pending follow-ups
  }
}
```

### 5. End Event
```typescript
{
  type: "end",
  // Indicates the session has ended
}
```

### 6. Error Event
```typescript
{
  type: "error",
  content: {
    error: string,
    task_id?: string,
  }
}
```

## Implementation Guide

### 1. Setting Up the SSE Connection

```typescript
async function* streamChat(
  message: string,
  userId: string,
  sessionId?: string
): AsyncGenerator<MakotoEvent, void, unknown> {
  const response = await fetch('http://localhost:8000/chat/stream', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      message,
      user_id: userId,
      session_id: sessionId,
    }),
  });

  if (!response.ok || !response.body) {
    throw new Error(`HTTP ${response.status}`);
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder('utf-8');
  let buffer = '';

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    
    buffer += decoder.decode(value, { stream: true });
    
    // SSE frames are separated by double newlines
    const parts = buffer.split('\n\n');
    buffer = parts.pop() || '';

    for (const chunk of parts) {
      const line = chunk.trim();
      if (!line.startsWith('data:')) continue;
      
      const jsonStr = line.slice(5).trim();
      if (jsonStr === '[DONE]') {
        return;
      }
      
      try {
        const event = JSON.parse(jsonStr);
        yield event;
        
        // Check for early termination conditions
        if (
          event.type === 'turn_done' &&
          Array.isArray(event.content?.pending_tasks) &&
          event.content.pending_tasks.length === 0 &&
          (event.content.followup_pending ?? 0) === 0
        ) {
          return;
        }
      } catch (err) {
        console.warn('Failed to parse SSE:', err);
      }
    }
  }
}
```

### 2. Managing User and Session IDs

```typescript
// Generate or retrieve persistent user ID
function getPersistentUserId(): string {
  const stored = localStorage.getItem('makoto_user_id');
  if (stored) return stored;
  
  const newId = `user_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`;
  localStorage.setItem('makoto_user_id', newId);
  return newId;
}

// Generate session ID for conversation context
function generateSessionId(userId: string): string {
  return `${userId}_${Date.now()}`;
}
```

### 3. Handling Different Event Types

```typescript
async function handleChatStream(message: string) {
  const userId = getPersistentUserId();
  const sessionId = generateSessionId(userId);
  
  let currentAssistantMessageId: string | undefined;
  
  try {
    for await (const event of streamChat(message, userId, sessionId)) {
      switch (event.type) {
        case 'token':
          // Handle streaming tokens
          if (!currentAssistantMessageId) {
            currentAssistantMessageId = event.data?.msg_id || generateId();
            // Create new assistant message
          } else {
            // Append token to existing message
          }
          break;
          
        case 'response':
          // Handle complete responses
          if (event.data?.replace_id) {
            // Replace existing message
          } else {
            // Add new message or update current
          }
          break;
          
        case 'tool_progress':
          // Update task progress
          break;
          
        case 'turn_done':
          // Handle turn completion
          const hasPendingTasks = event.content.pending_tasks.length > 0;
          // Update UI state accordingly
          break;
          
        case 'end':
          // Session ended
          break;
          
        case 'error':
          // Handle errors
          break;
      }
    }
  } catch (error) {
    console.error('Stream error:', error);
  }
}
```

### 4. State Management Considerations

1. **Messages**: Maintain an array of messages with unique IDs
2. **Tasks**: Track background tasks with progress
3. **Session State**: Track if waiting for tasks or if session ended
4. **UI State**: Loading states, error states, etc.

### 5. Best Practices

1. **Always use unique message IDs** for tracking and updates
2. **Handle connection errors gracefully** with retry logic
3. **Implement proper cleanup** when component unmounts
4. **Use AbortController** for cancelling ongoing requests
5. **Persist user ID** across sessions for continuity
6. **Monitor for session end conditions** to update UI appropriately

### 6. Error Handling

```typescript
class SSEError extends Error {
  constructor(message: string, public code?: string) {
    super(message);
    this.name = 'SSEError';
  }
}

// Implement retry logic
async function streamChatWithRetry(
  message: string,
  userId: string,
  sessionId?: string,
  maxRetries = 3
) {
  for (let i = 0; i < maxRetries; i++) {
    try {
      yield* streamChat(message, userId, sessionId);
      break;
    } catch (error) {
      if (i === maxRetries - 1) throw error;
      await new Promise(resolve => setTimeout(resolve, 1000 * (i + 1)));
    }
  }
}
```

### 7. Testing the Connection

```typescript
// Simple test function
async function testConnection() {
  const userId = getPersistentUserId();
  const sessionId = generateSessionId(userId);
  
  try {
    for await (const event of streamChat('Hello', userId, sessionId)) {
      console.log('Received event:', event);
    }
    console.log('Stream completed successfully');
  } catch (error) {
    console.error('Connection test failed:', error);
  }
}
```

## Environment Configuration

Create a `.env` file in your frontend root:

```
VITE_API_BASE=http://localhost:8000
```

Use in your code:

```typescript
const API_BASE = import.meta.env.VITE_API_BASE || 'http://localhost:8000';
```

## Summary

This guide provides the foundation for implementing a robust SSE-based communication layer with the Makoto Agent backend. Follow these patterns to ensure reliable real-time streaming and proper state management in your frontend application.
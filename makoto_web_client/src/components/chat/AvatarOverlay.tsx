import { useEffect, useState, useRef } from 'react'
import { VideoChatAvatar } from './VideoChatAvatar'
import type { STTChunk } from '../../lib/audio/STTManager'
import { streamChat } from '../../api/makotoApi'
import { getOrCreateSessionId } from '../../utils/userAuth'
import { getAudioManager } from '../../lib/audio/AudioManager'
import { useAuth } from '../../contexts/AuthContext'
import { convertProviderAnimationData } from '../../lib/audio/AnimationDataConverter'
import type { ProviderAnimationData } from '../../lib/audio/AnimationDataConverter'
import { useChatStore } from '../../store/chatStore'
import { v4 as uuidv4 } from 'uuid'

interface AvatarOverlayProps {
  isOpen: boolean
  onClose: () => void
  vrmRenderer?: any  // Optional VRM renderer reference
}

export function AvatarOverlay({ isOpen, onClose }: AvatarOverlayProps) {
  const [isProcessing, setIsProcessing] = useState(false)
  const [messages, setMessages] = useState<Array<{role: 'user' | 'assistant', content: string}>>([])
  const [currentResponse, setCurrentResponse] = useState('')
  const pauseSTTRef = useRef<(() => void) | null>(null)
  const resumeSTTRef = useRef<(() => void) | null>(null)
  const rendererRef = useRef<any>(null)  // Store renderer reference

  // Get auth context
  const { user: userInfo, isAuthenticated } = useAuth()

  // Get chatStore actions to save messages
  const addMessage = useChatStore(state => state.addMessage)

  // Get audio manager instance
  const audioManager = getAudioManager()
  
  // Set up lip sync callbacks when component mounts
  useEffect(() => {
    // Set up lip sync callbacks (🆕 now with animation data and audioStartTime)
    audioManager.setLipSyncCallbacks(
      (text, duration, animationData?: ProviderAnimationData, audioStartTime?: number) => {
        console.log('[AvatarOverlay] 🎬 Lip sync callback triggered')
        console.log(`  - duration: ${duration}ms`)
        console.log(`  - has animation data: ${!!animationData}`)
        console.log(`  - audioStartTime: ${audioStartTime?.toFixed(3)}s`)

        if (!rendererRef.current) {
          console.warn('[AvatarOverlay] ⚠️ Renderer not ready')
          return
        }

        // 🆕 If we have animation data from Provider, use it!
        if (animationData) {
          console.log('[AvatarOverlay] 🎭 Using Provider animation data')

          // Convert Provider data to VRM formats
          const { visemeFrames, animationEvents, expressionEvents } =
            convertProviderAnimationData(animationData)

          console.log('[AvatarOverlay] Converted animation data:')
          console.log(`  - Viseme frames: ${visemeFrames.length}`)
          console.log(`  - Animation events: ${animationEvents.length}`)
          console.log(`  - Expression events: ${expressionEvents.length}`)

          // 🎯 Use audioStartTime from AudioManager (synchronized with actual audio playback)
          const syncTime = audioStartTime || 0
          console.log(`[AvatarOverlay] 🎯 Using audioStartTime for sync: ${syncTime.toFixed(3)}s`)

          // 1. Start lipsync with sequence
          if (visemeFrames.length > 0 && rendererRef.current.lipSyncController) {
            console.log('[AvatarOverlay] 👄 Starting lipsync sequence')
            rendererRef.current.lipSyncController.startWithSequence(visemeFrames)
          }

          // 2. Schedule animation timeline (gestures/actions)
          if (animationEvents.length > 0 && rendererRef.current.unifiedAnimationManager) {
            console.log(`[AvatarOverlay] 💃 Scheduling ${animationEvents.length} animation events`)
            rendererRef.current.unifiedAnimationManager.scheduleAnimationTimeline(
              animationEvents,
              syncTime
            )
          }

          // 3. Schedule expression timeline (facial expressions)
          if (expressionEvents.length > 0 && rendererRef.current.unifiedAnimationManager) {
            console.log(`[AvatarOverlay] 😊 Scheduling ${expressionEvents.length} expression events`)
            rendererRef.current.unifiedAnimationManager.scheduleExpressionTimeline(
              expressionEvents,
              syncTime
            )
          }

          console.log('[AvatarOverlay] ✅ All animations scheduled')
        }
        // Fallback to text-based lipsync (old method)
        else if (text && duration && rendererRef.current.lipSyncController) {
          console.log('[AvatarOverlay] 📝 Falling back to text-based lipsync')
          rendererRef.current.lipSyncController.startWithText(text, duration)
        }
        // Last resort: audio-based lipsync
        else if (rendererRef.current.lipSyncController) {
          console.log('[AvatarOverlay] 🎵 Using audio-based lipsync')
          rendererRef.current.lipSyncController.startWithAudio()
        }
      },
      () => {
        // Stop lip sync
        if (rendererRef.current?.lipSyncController) {
          console.log('[AvatarOverlay] Stopping lip sync')
          rendererRef.current.lipSyncController.stop()
        }
      }
    )
    
    // Set up playback complete callback
    audioManager.setPlaybackCompleteCallback(() => {
      console.log('[AvatarOverlay] 🎵 Audio playback complete, resuming STT')
      if (resumeSTTRef.current) {
        resumeSTTRef.current()
      }
    })
  }, [])
  
  // Handle escape key to close overlay
  useEffect(() => {
    if (!isOpen) return
    
    const handleEscape = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        onClose()
      }
    }
    
    document.addEventListener('keydown', handleEscape)
    return () => {
      document.removeEventListener('keydown', handleEscape)
      // Stop audio when closing
      audioManager.stop()
    }
  }, [isOpen, onClose, audioManager])

  // 处理句子完成事件
  const handleSentenceComplete = async (sentence: string, chunkInfo: STTChunk) => {
    console.log('[AvatarOverlay] 🎯 句子完成，准备发送给broker:')
    console.log('  - 句子内容:', sentence)
    console.log('  - 句子ID:', chunkInfo.id)
    console.log('  - 持续时间:', chunkInfo.duration, 'ms')
    console.log('  - 时间戳:', chunkInfo.timestamp)

    // 检查认证状态
    if (!isAuthenticated || !userInfo) {
      console.error('[AvatarOverlay] ❌ 用户未认证，无法发送消息')
      // 可以在这里显示提示或关闭overlay，让用户先登录
      alert('请先登录后再使用视频聊天功能')
      onClose()
      return
    }

    // 如果正在处理，先不发送新的请求
    if (isProcessing) {
      console.log('[AvatarOverlay] ⏸️ 正在处理中，跳过此句子')
      return
    }

    try {
      setIsProcessing(true)

      // 清理之前的音频数据
      audioManager.stop()

      // 生成 conversationId（用于后端追踪和反馈）
      const conversationId = uuidv4()
      console.log('[AvatarOverlay] Generated conversationId:', conversationId)

      // 添加用户消息到显示列表
      setMessages(prev => [...prev, { role: 'user', content: sentence }])

      // 保存用户消息到 chatStore
      addMessage({ content: sentence, role: 'user', conversationId })
      console.log('[AvatarOverlay] 💾 Saved user message to chatStore')

      // 使用AuthContext提供的用户信息
      const sessionId = getOrCreateSessionId(userInfo.user_id)
      
      console.log('[AvatarOverlay] 📤 发送到broker处理...')
      console.log('  - UserId:', userInfo.user_id)
      console.log('  - Username:', userInfo.username)
      console.log('  - SessionId:', sessionId)
      console.log('  - Voice mode: true')

      // 清空当前响应
      setCurrentResponse('')
      let fullResponse = ''
      let firstResponseReceived = false

      // 发送消息并处理响应流
      for await (const event of streamChat(
        sentence,
        userInfo.user_id,
        sessionId,
        userInfo.username,
        true, // 启用语音响应
        true, // 启用 lipsync (Avatar Overlay 需要动画数据)
        [],   // images (empty array for AvatarOverlay)
        conversationId  // 🆕 传递 conversationId 给后端
      )) {
        // 收到第一个响应时暂停 STT
        if (!firstResponseReceived) {
          firstResponseReceived = true
          console.log('[AvatarOverlay] 🔇 收到响应，暂停语音识别')
          if (pauseSTTRef.current) {
            pauseSTTRef.current()
          }
        }
        
        // 处理不同类型的事件
        switch (event.type) {
          case 'token':
            // 流式文本
            if (event.content) {
              fullResponse += event.content
              setCurrentResponse(fullResponse)
            }
            break
            
          case 'response':
            // 完整响应
            if (event.content) {
              fullResponse = event.content
              setCurrentResponse(fullResponse)
            }
            break

          case 'audio': {
            // V5 audio event (legacy type)
            const audioData = event as any
            console.log(`[AvatarOverlay] 🔊 音频 (V5) - 响应 ${audioData.response_id}, 句子 ${audioData.sentence_index}`)

            // Let AudioManager handle the audio
            await audioManager.handleAudioEvent({
              sentence_index: audioData.sentence_index,
              audio_data: audioData.audio_data,
              format: audioData.format,
              duration_ms: audioData.duration_ms,
              response_id: audioData.response_id,
              timestamp: audioData.timestamp
            })
            break
          }

          case 'audio_chunk': {
            // 🆕 V5 audio_chunk event (with animation data)
            // Use _raw to get original WebSocket data with animation fields
            const rawData = (event as any)._raw || event
            console.log(`[AvatarOverlay] 🔊 audio_chunk - 响应 ${rawData.response_id}, 句子 ${rawData.idx}`)

            // Extract all fields from audio_chunk event (use _raw for complete data)
            await audioManager.handleAudioEvent({
              sentence_index: rawData.idx,
              audio_data: rawData.data,  // audio_chunk uses 'data' field
              format: 'mp3',  // Provider returns MP3
              duration_ms: rawData.duration_ms || 0,
              response_id: rawData.response_id,
              timestamp: rawData.timestamp,
              // 🎭 Animation data fields (from _raw to preserve all fields!)
              lipsync_data: rawData.lipsync_data,
              animation_data: rawData.animation_data,
              expression_data: rawData.expression_data,
              metadata: rawData.metadata
            })
            break
          }

          case 'turn_complete':
            console.log('[AvatarOverlay] ✅ 对话轮次完成')
            // 添加助手消息到显示列表
            if (fullResponse) {
              setMessages(prev => [...prev, { role: 'assistant', content: fullResponse }])
              setCurrentResponse('')

              // 保存助手消息到 chatStore
              addMessage({ content: fullResponse, role: 'assistant', conversationId })
              console.log('[AvatarOverlay] 💾 Saved assistant message to chatStore')
            }
            // AudioManager will automatically play queued audio
            console.log('[AvatarOverlay] 🎵 AudioManager will handle audio playback automatically')
            // Unlock input after turn completes
            setIsProcessing(false)
            console.log('[AvatarOverlay] 🔓 Input unlocked after turn_complete')
            break

          case 'stream_end':
            console.log('[AvatarOverlay] 🎭 Stream ended')
            // Unlock input when stream ends
            setIsProcessing(false)
            console.log('[AvatarOverlay] 🔓 Input unlocked after stream_end')
            break

          case 'execution_error':
            const error = (event as any).error || 'Unknown error'
            console.error('[AvatarOverlay] ❌ Execution error:', error)
            // Unlock input on error
            setIsProcessing(false)
            console.log('[AvatarOverlay] 🔓 Input unlocked after execution_error')
            break
        }
      }
      
    } catch (error) {
      console.error('[AvatarOverlay] 处理错误:', error)
      setIsProcessing(false)
      // 如果出错了，直接恢复STT
      console.log('[AvatarOverlay] 🎤 Error occurred, resuming STT')
      if (resumeSTTRef.current) {
        resumeSTTRef.current()
      }
    } finally {
      setIsProcessing(false)
      // 不在这里恢复STT，等待音频播放完成
      console.log('[AvatarOverlay] 🎵 Waiting for audio playback to complete...')
    }
  }
  
  // 设置 STT 控制函数
  const handleSTTControl = (pauseFn: () => void, resumeFn: () => void) => {
    pauseSTTRef.current = pauseFn
    resumeSTTRef.current = resumeFn
  }
  
  // Handle renderer reference from VideoChatAvatar
  const handleRendererReady = (renderer: any) => {
    console.log('[AvatarOverlay] Renderer ready, setting up lip sync')
    rendererRef.current = renderer
  }

  // Don't render if not authenticated
  if (!isOpen || !isAuthenticated || !userInfo) {
    if (isOpen && !isAuthenticated) {
      console.error('[AvatarOverlay] Attempted to open without authentication')
    }
    return null
  }

  return (
    <div className="fixed inset-0 z-50 bg-background animate-fade-in">
      <VideoChatAvatar
        className="h-full"
        onClose={onClose}
        onSentenceComplete={handleSentenceComplete}
        onSTTControl={handleSTTControl}
        onRendererReady={handleRendererReady}
        isProcessing={isProcessing}
        messages={messages}
        currentResponse={currentResponse}
        showDebug={import.meta.env.VITE_SHOW_DEBUG_PANEL === 'true'}
        showControls={import.meta.env.VITE_SHOW_CONTROL_PANEL === 'true'}
        showMessages={false}
        showLastTurn={true}
      />
    </div>
  )
}
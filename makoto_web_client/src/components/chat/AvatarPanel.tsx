import { cn } from '../../utils/cn'
import { X } from 'lucide-react'
import { Button } from '../ui/Button'
import { useEffect, useRef, useState, useCallback } from 'react'
import { useTranslation } from 'react-i18next'
import { VideoChatAvatar } from './VideoChatAvatar'
import type { STTChunk } from '../../lib/audio/STTManager'
import { streamChat } from '../../api/makotoApi'
import { getOrCreateSessionId } from '../../utils/userAuth'
import { getAudioManager } from '../../lib/audio/AudioManager'
import { useAuth } from '../../contexts/AuthContext'
import { convertProviderAnimationData } from '../../lib/audio/AnimationDataConverter'
import type { ProviderAnimationData } from '../../lib/audio/AnimationDataConverter'

interface AvatarPanelProps {
  isOpen: boolean
  onClose: () => void
  voiceMode?: boolean
  onVoiceModeChange?: (enabled: boolean) => void
  width?: string
  className?: string
}

export function AvatarPanel({
  isOpen,
  onClose,
  voiceMode: _voiceMode = false,
  onVoiceModeChange,
  width = '420px',
  className
}: AvatarPanelProps) {
  const { t } = useTranslation()

  // 🆕 State management for messages and processing (from AvatarOverlay)
  const [isProcessing, setIsProcessing] = useState(false)
  const [messages, setMessages] = useState<Array<{role: 'user' | 'assistant', content: string}>>([])
  const [currentResponse, setCurrentResponse] = useState('')
  const pauseSTTRef = useRef<(() => void) | null>(null)
  const resumeSTTRef = useRef<(() => void) | null>(null)
  const rendererRef = useRef<any>(null)  // Store renderer reference
  const [isRendererReady, setIsRendererReady] = useState(false)  // Track renderer ready state

  // Get auth context
  const { user: userInfo, isAuthenticated } = useAuth()

  // 🆕 Get audio manager instance
  const audioManager = getAudioManager()

  // Force enable voice mode when panel opens
  useEffect(() => {
    if (isOpen && onVoiceModeChange) {
      console.log('[AvatarPanel] Panel opened, forcing voice mode on')
      onVoiceModeChange(true)
    }
  }, [isOpen, onVoiceModeChange])

  // 🆕 Set up AudioManager callbacks for lip sync and animations (from AvatarOverlay)
  useEffect(() => {
    // Only set up callbacks after renderer is ready
    if (!isRendererReady) {
      console.log('[AvatarPanel] Waiting for renderer to be ready before setting up callbacks')
      return
    }

    console.log('[AvatarPanel] Renderer is ready, setting up AudioManager callbacks')

    // Set up lip sync callbacks (with animation data and audioStartTime)
    audioManager.setLipSyncCallbacks(
      (text, duration, animationData?: ProviderAnimationData, audioStartTime?: number) => {
        console.log('[AvatarPanel] 🎬 Lip sync callback triggered')
        console.log(`  - duration: ${duration}ms`)
        console.log(`  - has animation data: ${!!animationData}`)
        console.log(`  - audioStartTime: ${audioStartTime?.toFixed(3)}s`)

        if (!rendererRef.current) {
          console.warn('[AvatarPanel] ⚠️ Renderer not ready')
          return
        }

        // 🆕 If we have animation data from Provider, use it!
        if (animationData) {
          console.log('[AvatarPanel] 🎭 Using Provider animation data')

          // Convert Provider data to VRM formats
          const { visemeFrames, animationEvents, expressionEvents } =
            convertProviderAnimationData(animationData)

          console.log('[AvatarPanel] Converted animation data:')
          console.log(`  - Viseme frames: ${visemeFrames.length}`)
          console.log(`  - Animation events: ${animationEvents.length}`)
          console.log(`  - Expression events: ${expressionEvents.length}`)

          // 🎯 Use audioStartTime from AudioManager (synchronized with actual audio playback)
          const syncTime = audioStartTime || 0
          console.log(`[AvatarPanel] 🎯 Using audioStartTime for sync: ${syncTime.toFixed(3)}s`)

          // 1. Start lipsync with sequence
          if (visemeFrames.length > 0 && rendererRef.current.lipSyncController) {
            console.log('[AvatarPanel] 👄 Starting lipsync sequence')
            rendererRef.current.lipSyncController.startWithSequence(visemeFrames)
          }

          // 2. Schedule animation timeline (gestures/actions)
          if (animationEvents.length > 0 && rendererRef.current.unifiedAnimationManager) {
            console.log(`[AvatarPanel] 💃 Scheduling ${animationEvents.length} animation events`)
            rendererRef.current.unifiedAnimationManager.scheduleAnimationTimeline(
              animationEvents,
              syncTime
            )
          }

          // 3. Schedule expression timeline (facial expressions)
          if (expressionEvents.length > 0 && rendererRef.current.unifiedAnimationManager) {
            console.log(`[AvatarPanel] 😊 Scheduling ${expressionEvents.length} expression events`)
            rendererRef.current.unifiedAnimationManager.scheduleExpressionTimeline(
              expressionEvents,
              syncTime
            )
          }

          console.log('[AvatarPanel] ✅ All animations scheduled')
        }
        // Fallback to text-based lipsync (old method)
        else if (text && duration && rendererRef.current.lipSyncController) {
          console.log('[AvatarPanel] 📝 Falling back to text-based lipsync')
          rendererRef.current.lipSyncController.startWithText(text, duration)
        }
        // Last resort: audio-based lipsync
        else if (rendererRef.current.lipSyncController) {
          console.log('[AvatarPanel] 🎵 Using audio-based lipsync')
          rendererRef.current.lipSyncController.startWithAudio()
        }
      },
      () => {
        // Stop lip sync
        if (rendererRef.current?.lipSyncController) {
          console.log('[AvatarPanel] Stopping lip sync')
          rendererRef.current.lipSyncController.stop()
        }
      }
    )

    // Set up playback complete callback
    audioManager.setPlaybackCompleteCallback(() => {
      console.log('[AvatarPanel] 🎵 Audio playback complete, resuming STT')
      if (resumeSTTRef.current) {
        resumeSTTRef.current()
      }
    })
  }, [audioManager, isRendererReady])

  // 🆕 Handle escape key to close panel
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
    }
  }, [isOpen, onClose])

  // 🆕 Stop audio and reset renderer state when panel closes
  useEffect(() => {
    if (!isOpen) {
      // Panel is closed, clean up audio and reset renderer state
      audioManager.stop()
      setIsRendererReady(false)
    }
    // No cleanup function - only run when isOpen changes
  }, [isOpen, audioManager])

  // 🆕 Handle sentence complete event from STT (from AvatarOverlay)
  const handleSentenceComplete = useCallback(async (sentence: string, chunkInfo: STTChunk) => {
    console.log('[AvatarPanel] 🎯 句子完成，准备发送给broker:')
    console.log('  - 句子内容:', sentence)
    console.log('  - 句子ID:', chunkInfo.id)
    console.log('  - 持续时间:', chunkInfo.duration, 'ms')
    console.log('  - 时间戳:', chunkInfo.timestamp)

    // 检查认证状态
    if (!isAuthenticated || !userInfo) {
      console.error('[AvatarPanel] ❌ 用户未认证，无法发送消息')
      alert('请先登录后再使用视频聊天功能')
      onClose()
      return
    }

    // 如果正在处理，先不发送新的请求
    if (isProcessing) {
      console.log('[AvatarPanel] ⏸️ 正在处理中，跳过此句子')
      return
    }

    try {
      setIsProcessing(true)

      // 清理之前的音频数据
      audioManager.stop()

      // 添加用户消息到显示列表
      setMessages(prev => [...prev, { role: 'user', content: sentence }])

      // 使用AuthContext提供的用户信息
      const sessionId = getOrCreateSessionId(userInfo.user_id)

      console.log('[AvatarPanel] 📤 发送到broker处理...')
      console.log('  - UserId:', userInfo.user_id)
      console.log('  - Username:', userInfo.username)
      console.log('  - SessionId:', sessionId)
      console.log('  - Voice mode: true')
      console.log('  - Lipsync: true')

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
        true  // 🆕 启用 lipsync (Avatar Panel 需要动画数据)
      )) {
        // 收到第一个响应时暂停 STT
        if (!firstResponseReceived) {
          firstResponseReceived = true
          console.log('[AvatarPanel] 🔇 收到响应，暂停语音识别')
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
            console.log(`[AvatarPanel] 🔊 音频 (V5) - 响应 ${audioData.response_id}, 句子 ${audioData.sentence_index}`)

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
            console.log(`[AvatarPanel] 🔊 audio_chunk - 响应 ${rawData.response_id}, 句子 ${rawData.idx}`)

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
            console.log('[AvatarPanel] ✅ 对话轮次完成')
            // 添加助手消息到显示列表
            if (fullResponse) {
              setMessages(prev => [...prev, { role: 'assistant', content: fullResponse }])
              setCurrentResponse('')
            }
            // AudioManager will automatically play queued audio
            console.log('[AvatarPanel] 🎵 AudioManager will handle audio playback automatically')
            break
        }
      }

    } catch (error) {
      console.error('[AvatarPanel] 处理错误:', error)
      setIsProcessing(false)
      // 如果出错了，直接恢复STT
      console.log('[AvatarPanel] 🎤 Error occurred, resuming STT')
      if (resumeSTTRef.current) {
        resumeSTTRef.current()
      }
    } finally {
      setIsProcessing(false)
      // 不在这里恢复STT，等待音频播放完成
      console.log('[AvatarPanel] 🎵 Waiting for audio playback to complete...')
    }
  }, [isAuthenticated, userInfo, isProcessing, onClose, audioManager])

  // 🆕 设置 STT 控制函数 (from AvatarOverlay)
  const handleSTTControl = (pauseFn: () => void, resumeFn: () => void) => {
    pauseSTTRef.current = pauseFn
    resumeSTTRef.current = resumeFn
  }

  // 🆕 Handle renderer reference from VideoChatAvatar (from AvatarOverlay)
  const handleRendererReady = (renderer: any) => {
    console.log('[AvatarPanel] Renderer ready, setting up lip sync')
    rendererRef.current = renderer
    setIsRendererReady(true)  // Trigger AudioManager callbacks setup
  }

  // Handle close
  const handleClose = () => {
    console.log('[AvatarPanel] Closing panel')
    // Optionally disable voice mode when closing
    // onVoiceModeChange?.(false)
    onClose()
  }

  // Don't render if not authenticated
  if (!isOpen || !isAuthenticated || !userInfo) {
    if (isOpen && !isAuthenticated) {
      console.error('[AvatarPanel] Attempted to open without authentication')
    }
    return null
  }

  return (
    <div
      className={cn(
        'fixed top-0 h-screen transition-all duration-300 z-50',
        className
      )}
      style={{
        left: '0',
        width: width,
        transform: isOpen ? 'translateX(0)' : `translateX(-${width})`,
        opacity: isOpen ? 1 : 0,
        pointerEvents: isOpen ? 'auto' : 'none',
      }}
    >
      {/* Close button in corner */}
      <Button
        variant="ghost"
        size="icon"
        onClick={handleClose}
        className="absolute top-20 right-4 h-8 w-8 z-[100] bg-black/50 hover:bg-black/70 backdrop-blur text-white shadow-lg"
      >
        <X className="h-4 w-4" />
      </Button>

      {/* 🆕 Use VideoChatAvatar component (reusing AvatarOverlay's complete functionality) */}
      <VideoChatAvatar
        mode="panel"  // Use panel mode: full height, transparent background, minimal UI
        enableSTT={false}  // Disable STT in panel mode (no mic permission request)
        className="h-full"
        onClose={handleClose}
        onSentenceComplete={handleSentenceComplete}
        onSTTControl={handleSTTControl}
        onRendererReady={handleRendererReady}
        isProcessing={isProcessing}
        messages={messages}
        currentResponse={currentResponse}
        showDebug={import.meta.env.VITE_SHOW_DEBUG_PANEL === 'true'}
        showControls={import.meta.env.VITE_SHOW_CONTROL_PANEL === 'true'}
        showMessages={false}  // Don't show message history in panel (available in chat page)
        showLastTurn={true}
      />
    </div>
  )
}
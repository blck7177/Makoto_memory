import React, { useEffect, useRef, useState, useCallback, useMemo } from 'react'
import { Button } from '../ui/Button'
import {
  VRMRenderer,
  CameraMode,
  CAMERA_PRESETS,
  type ExpressionName
} from '../../lib/vrmRenderer'
import { EXPRESSION_CATEGORIES } from '../../lib/vrmRenderer/utils/expressionRecipes'
import '../../utils/vrmDebug' // Load debug utilities
import { STTDebugPanel, type STTDebugInfo } from '../debug/STTDebugPanel'
import { STTManager, type STTChunk, type STTState } from '../../lib/audio/STTManager'
import { AudioMonitor } from '../../lib/audio/AudioMonitor'
import { AnimationQueueBuilder } from './AnimationQueueBuilder'
import {
  Camera,
  Move3d,
  RotateCw,
  Video,
  Focus,
  Users,
  Settings,
  RotateCcw,
  User,
  PanelRightClose,
  PanelRightOpen,
  Phone,
  Mic,
  MicOff,
  Bug,
  BugOff,
  MessageCircle,
  Send,
  Loader2,
  Upload,
  ChevronUp
} from 'lucide-react'

interface VideoChatAvatarProps {
  className?: string
  onClose?: () => void
  onSentenceComplete?: (sentence: string, chunkInfo: STTChunk) => void
  onSTTControl?: (pauseFn: () => void, resumeFn: () => void) => void
  onRendererReady?: (renderer: any) => void
  isProcessing?: boolean
  messages?: Array<{role: 'user' | 'assistant', content: string}>
  currentResponse?: string
  showDebug?: boolean
  showControls?: boolean
  showMessages?: boolean
  showLastTurn?: boolean  // Whether to show last conversation turn above avatar
  mode?: 'overlay' | 'panel'  // New: UI mode (overlay = full UI, panel = minimal UI)
  enableSTT?: boolean  // Whether to enable STT (Speech-to-Text) functionality
}

export function VideoChatAvatar({
  className,
  onClose,
  onSentenceComplete,
  onSTTControl,
  onRendererReady,
  isProcessing = false,
  messages = [],
  currentResponse = '',
  showDebug = true,
  showControls = true,
  showMessages = true,
  showLastTurn = false,  // Default to disabled
  mode = 'overlay',  // Default to overlay mode (full UI)
  enableSTT = true   // Default to enabled (for AvatarOverlay)
}: VideoChatAvatarProps) {
  const isPanelMode = mode === 'panel'  // Helper flag for conditional rendering
  const containerRef = useRef<HTMLDivElement>(null)
  const rendererRef = useRef<VRMRenderer | null>(null)
  const [isLoading, setIsLoading] = useState(true)
  // const currentResponseTextRef = useRef<string>('')  // Store current response text for lip sync
  const [loadingProgress, setLoadingProgress] = useState(0)
  const [error, setError] = useState<string | null>(null)
  const [isReady, setIsReady] = useState(false)
  const [currentCameraMode, setCurrentCameraMode] = useState<CameraMode>(CameraMode.ORBIT)
  const [autoRotate, setAutoRotate] = useState(false)
  const [currentModel, setCurrentModel] = useState('/lapwing.vrm')
  const [isPanelOpen, setIsPanelOpen] = useState(false)
  const [animationSpeed, setAnimationSpeed] = useState(1.0)  // Animation playback speed (0.5x - 2.0x)
  const [lipSyncTestJson, setLipSyncTestJson] = useState('')  // For lip sync testing (JSON sequence)
  const [lipSyncIntensity, setLipSyncIntensity] = useState(0.6)  // Lip sync intensity (60% default, not used for JSON)

  // Read LipSync parameters from environment variables (fallback to defaults)
  const defaultLipSyncWeight = (parseInt(import.meta.env.VITE_LIPSYNC_WEIGHT || '60') / 100) || 0.6
  const defaultLipSyncTransition = (parseInt(import.meta.env.VITE_LIPSYNC_TRANSITION || '65') / 100) || 0.65

  const [lipSyncWeightMultiplier, setLipSyncWeightMultiplier] = useState(defaultLipSyncWeight)  // Weight multiplier from env
  const [lipSyncTransitionRatio, setLipSyncTransitionRatio] = useState(defaultLipSyncTransition)  // Transition ratio from env
  const [expressionIntensityMultiplier, setExpressionIntensityMultiplier] = useState(1.0)  // Expression intensity during speech (100% default)

  // Backend test data states
  const [backendTestData, setBackendTestData] = useState<any>(null)  // Uploaded backend test JSON
  const [testAudioUrl, setTestAudioUrl] = useState<string | null>(null)  // Decoded audio URL
  const testAudioRef = useRef<HTMLAudioElement | null>(null)  // Audio element for playback

  // Text input mode states
  const [isTextMode, setIsTextMode] = useState(true)   // Text input mode toggle (default: text mode)
  const [textInput, setTextInput] = useState('')       // Text input content
  const textInputRef = useRef<HTMLInputElement>(null)  // Text input ref for focus

  // Control bar visibility state (for collapsible bottom buttons)
  const [isControlBarVisible, setIsControlBarVisible] = useState(false)  // Default hidden

  // STT and Audio states
  const [showDebugPanel, setShowDebugPanel] = useState(showDebug)
  const [sttState, setSTTState] = useState<STTState>({
    isListening: false,
    isRecognizing: false,
    currentTranscript: '',
    interimTranscript: '',
    chunks: [],
    lastActivityTime: Date.now(),
    hasSilenceTimer: false
  })
  const [audioLevel, setAudioLevel] = useState({ decibel: -60, isActive: false })
  const [debugLogs, setDebugLogs] = useState<Array<{ time: Date; message: string; type: 'info' | 'warn' | 'error' }>>([])
  const [sttErrors, setSTTErrors] = useState<Array<{ time: Date; error: string }>>([])

  // Managers
  const sttManagerRef = useRef<STTManager | null>(null)
  const audioMonitorRef = useRef<AudioMonitor | null>(null)
  const startTimeRef = useRef<Date | null>(null)
  const longestSilenceRef = useRef<number>(0)

  const expressions: ExpressionName[] = [
    'neutral', 'aa', 'ih', 'ou', 'ee', 'oh', 
    'blink', 'happy', 'angry', 'sad', 'relaxed', 
    'surprised', 'blinkLeft', 'blinkRight'
  ]
  const [vrmaAnimations, setVrmaAnimations] = React.useState<string[]>([])
  
  const availableModels = [
    { path: '/lapwing.vrm', name: 'Lapwing' },
    { path: '/modal1.vrm', name: 'Model 1' }
  ]

  // Extract last conversation turn for display
  const lastTurnData = useMemo(() => {
    // No messages yet
    if (messages.length === 0) {
      return { user: null, assistant: null }
    }

    // Only one message
    if (messages.length === 1) {
      return {
        user: messages[0].role === 'user' ? messages[0] : null,
        assistant: messages[0].role === 'assistant' ? messages[0] : null
      }
    }

    // Multiple messages: get last turn
    const lastMsg = messages[messages.length - 1]
    if (lastMsg.role === 'assistant') {
      // Last message is AI, get user message before it
      return {
        user: messages[messages.length - 2]?.role === 'user'
          ? messages[messages.length - 2]
          : null,
        assistant: lastMsg
      }
    } else {
      // Last message is user, AI hasn't replied yet
      return {
        user: lastMsg,
        assistant: null
      }
    }
  }, [messages])

  // Track message changes for smooth transitions
  const [displayedTurn, setDisplayedTurn] = useState(lastTurnData)
  const [isTransitioning, setIsTransitioning] = useState(false)

  useEffect(() => {
    // When messages change, trigger exit animation first
    if (JSON.stringify(lastTurnData) !== JSON.stringify(displayedTurn)) {
      setIsTransitioning(true)

      // After exit animation, update content
      const timer = setTimeout(() => {
        setDisplayedTurn(lastTurnData)
        setIsTransitioning(false)
      }, 200)

      return () => clearTimeout(timer)
    }
  }, [lastTurnData, displayedTurn])

  // Sync showDebugPanel with showDebug prop
  useEffect(() => {
    setShowDebugPanel(showDebug)
  }, [showDebug])

  // Initialize renderer only once when component mounts
  useEffect(() => {
    if (!containerRef.current) return

    console.log('[VideoChatAvatar] Initializing VRM renderer')
    
    setIsLoading(true)
    setError(null)
    setIsReady(false)

    // Create renderer WITHOUT auto-loading model
    const renderer = new VRMRenderer(containerRef.current, {
      modelPath: currentModel,
      autoStart: false  // Don't auto-load to avoid duplicate loading
    })

    renderer.on('progress', (progress) => {
      setLoadingProgress(progress)
    })

    renderer.on('ready', () => {
      setIsLoading(false)
      setIsReady(true)

      // Set initial expression intensity multiplier to 100% (instead of default 35%)
      renderer.setExpressionIntensityMultiplier(expressionIntensityMultiplier)

      // 🆕 Initialize LipSync parameters from environment variables
      const lipSyncController = (renderer as any).lipSyncController
      if (lipSyncController) {
        console.log(`[VideoChatAvatar] Initializing LipSync parameters from env:`)
        console.log(`  - Weight: ${(defaultLipSyncWeight * 100).toFixed(0)}% (${defaultLipSyncWeight})`)
        console.log(`  - Transition: ${(defaultLipSyncTransition * 100).toFixed(0)}% (${defaultLipSyncTransition})`)
        lipSyncController.setWeightMultiplier(defaultLipSyncWeight)
        lipSyncController.setTransitionRatio(defaultLipSyncTransition)
      }

      // 🆕 In panel mode, make background transparent
      if (isPanelMode) {
        const scene = (renderer as any).scene
        if (scene) {
          scene.background = null
          console.log('[VideoChatAvatar] Set scene background to transparent (panel mode)')
        }
      }

      // Pass renderer to parent when ready
      if (onRendererReady) {
        onRendererReady(renderer)
      }
    })
    
    renderer.on('animationsLoaded', (animations) => {
      console.log('🎉 Animations loaded:', animations)
      setVrmaAnimations(animations)
    })

    renderer.on('error', (error) => {
      setError(error.message)
      setIsLoading(false)
    })

    rendererRef.current = renderer
    
    // Load initial model
    renderer.loadModel(currentModel).catch((error) => {
      console.error('[VideoChatAvatar] Failed to load initial model:', error)
      setError(error.message)
      setIsLoading(false)
    })
    
    // Cleanup function to dispose renderer when component unmounts
    return () => {
      console.log('[VideoChatAvatar] Component unmounting: Disposing renderer')
      if (rendererRef.current) {
        rendererRef.current.dispose()
        rendererRef.current = null
      }
    }
  }, []) // Empty dependency array - only run once on mount

  // Handle model changes after initial mount
  useEffect(() => {
    // Skip on initial mount (renderer not ready yet)
    if (!rendererRef.current || !isReady) return
    
    console.log(`[VideoChatAvatar] Switching to model: ${currentModel}`)
    
    setIsLoading(true)
    setError(null)
    setIsReady(false)
    setVrmaAnimations([]) // Reset animations when changing model
    
    // Use loadModel method to switch models without recreating renderer
    rendererRef.current.loadModel(currentModel).catch((error) => {
      console.error('[VideoChatAvatar] Failed to switch model:', error)
      setError(error.message)
      setIsLoading(false)
    })
  }, [currentModel])

  // Add log function - using useCallback to avoid recreating
  const addLog = useCallback((message: string, type: 'info' | 'warn' | 'error' = 'info') => {
    setDebugLogs(prev => [...prev.slice(-50), { time: new Date(), message, type }])
  }, [])

  // Calculate STT Debug info
  const sttDebugInfo: STTDebugInfo = {
    isListening: sttState.isListening,
    isRecognizing: sttState.isRecognizing,
    recognitionStartTime: startTimeRef.current,
    lastSpeechTime: sttState.lastActivityTime ? new Date(sttState.lastActivityTime) : null,
    silenceTimer: sttState.hasSilenceTimer,
    currentTranscript: sttState.currentTranscript,
    interimTranscript: sttState.interimTranscript,
    chunks: sttState.chunks,
    errors: sttErrors,
    stats: {
      totalChunks: sttState.chunks.length,
      totalDuration: sttState.chunks.reduce((sum, chunk) => sum + chunk.duration, 0),
      averageChunkDuration: sttState.chunks.length > 0 
        ? sttState.chunks.reduce((sum, chunk) => sum + chunk.duration, 0) / sttState.chunks.length 
        : 0,
      longestSilence: longestSilenceRef.current
    },
    audio: {
      decibel: audioLevel.decibel,
      isActive: audioLevel.isActive,
      visualLevel: Math.max(0, Math.min(100, (audioLevel.decibel + 60) * 1.67))
    },
    logs: debugLogs
  }

  // Initialize STT Manager and Audio Monitor (only if enabled)
  useEffect(() => {
    // Skip STT initialization if disabled
    if (!enableSTT) {
      addLog('STT disabled, skipping initialization', 'info')
      return
    }

    addLog('Initializing STT and Audio systems...', 'info')

    // Initialize STT Manager
    sttManagerRef.current = new STTManager({
      language: 'zh-CN',
      silenceTimeout: 2000,
      onSentenceComplete: (sentence, chunk) => {
        addLog(`Sentence complete: "${sentence}"`, 'info')
        if (onSentenceComplete) {
          onSentenceComplete(sentence, chunk)
        }
      },
      onLog: (message, type) => {
        addLog(message, type)
        if (type === 'error') {
          setSTTErrors(prev => [...prev.slice(-10), { time: new Date(), error: message }])
        }
      },
      onStateChange: setSTTState
    })

    // Initialize Audio Monitor
    audioMonitorRef.current = new AudioMonitor()

    return () => {
      addLog('Disposing STT and Audio systems...', 'info')
      sttManagerRef.current?.dispose()
      audioMonitorRef.current?.stop()
    }
  }, [enableSTT, onSentenceComplete])

  // Start audio monitoring when STT starts
  useEffect(() => {
    if (sttState.isListening && audioMonitorRef.current) {
      audioMonitorRef.current.start(
        (db, isActive) => {
          setAudioLevel({ decibel: db, isActive })
        },
        (isActive) => {
          if (isActive) {
            addLog('🎤 Audio activity detected', 'info')
          }
        }
      ).catch(err => {
        addLog(`Audio monitor error: ${err}`, 'error')
      })
    } else if (!sttState.isListening && audioMonitorRef.current) {
      audioMonitorRef.current.stop()
    }
  }, [sttState.isListening])

  // Auto-start STT when component is ready (only in voice mode and if STT is enabled)
  useEffect(() => {
    if (enableSTT && isReady && !isLoading && sttManagerRef.current && !sttState.isListening && !isTextMode) {
      // In panel mode, start immediately; in overlay mode, delay 500ms
      const delay = isPanelMode ? 100 : 500
      const timer = setTimeout(() => {
        addLog(`Auto-starting STT (${isPanelMode ? 'panel' : 'overlay'} mode)...`, 'info')
        startTimeRef.current = new Date()
        sttManagerRef.current?.start()
      }, delay)

      return () => clearTimeout(timer)
    }
  }, [enableSTT, isReady, isLoading, isTextMode, isPanelMode])

  // Toggle recording function
  const toggleRecording = () => {
    if (!sttManagerRef.current) {
      addLog('STT Manager not initialized', 'error')
      return
    }
    
    if (sttState.isListening) {
      addLog('Stopping STT...', 'info')
      sttManagerRef.current.stop()
      startTimeRef.current = null
    } else {
      addLog('Starting STT...', 'info')
      startTimeRef.current = new Date()
      sttManagerRef.current.start()
    }
  }
  
  // Pause and resume functions for external control
  const pauseSTT = useCallback(() => {
    // 直接检查 STT Manager 的状态，不依赖 React state
    if (sttManagerRef.current) {
      addLog('Pausing STT for response...', 'info')
      sttManagerRef.current.stop()
    }
  }, [addLog])  // 依赖 addLog
  
  const resumeSTT = useCallback(() => {
    // Only resume STT if we're in voice mode
    if (sttManagerRef.current && !isTextMode) {
      addLog('Resuming STT after response...', 'info')
      startTimeRef.current = new Date()
      // 添加短暂延迟，确保前一个停止操作完成
      setTimeout(() => {
        if (sttManagerRef.current && !isTextMode) {
          sttManagerRef.current.start()
          addLog('STT restarted successfully', 'info')
        }
      }, 100)
    }
  }, [addLog, isTextMode])  // 依赖 addLog 和 isTextMode
  
  // Register control functions
  useEffect(() => {
    if (onSTTControl) {
      onSTTControl(pauseSTT, resumeSTT)
    }
  }, [onSTTControl, pauseSTT, resumeSTT])

  const handleExpression = (expressionName: ExpressionName) => {
    if (!rendererRef.current || !isReady) {
      console.warn('VRM renderer not ready')
      return
    }

    console.log(`[TEST] 🎭 Flashing expression: ${expressionName}`)
    // Flash the expression: neutral → target → neutral (2 seconds)
    rendererRef.current.flashExpression(expressionName, 2000)
  }

  const handleCameraMode = (mode: CameraMode) => {
    if (!rendererRef.current || !isReady) return
    
    rendererRef.current.setCameraMode(mode)
    setCurrentCameraMode(mode)
  }

  const handleCameraPreset = (presetName: string) => {
    if (!rendererRef.current || !isReady) return
    
    rendererRef.current.setCameraPreset(presetName, 1000)
  }

  const toggleAutoRotate = () => {
    if (!rendererRef.current || !isReady) return
    
    const newState = !autoRotate
    rendererRef.current.setCameraAutoRotate(newState, 2.0)
    setAutoRotate(newState)
  }

  const handleResetCamera = () => {
    if (!rendererRef.current || !isReady) return

    rendererRef.current.resetCamera()
  }

  const handleModelChange = (modelPath: string) => {
    setCurrentModel(modelPath)
  }

  // Handle text message submission
  const handleTextSubmit = () => {
    if (textInput.trim() && onSentenceComplete && !isProcessing) {
      console.log('[VideoChatAvatar] Sending text message:', textInput)

      // Create a mock STTChunk for text input
      const textChunk: STTChunk = {
        id: `text-${Date.now()}-${Math.random().toString(36).substr(2, 9)}`,
        text: textInput.trim(),
        timestamp: new Date(),
        duration: 0,  // Text input has no duration
        isFinal: true
      }

      // Call the same sentence complete callback used for voice
      onSentenceComplete(textInput.trim(), textChunk)

      // Clear the input field
      setTextInput('')

      // Keep focus on the input field for next message
      setTimeout(() => textInputRef.current?.focus(), 100)
    }
  }
  
  const handleVRMAAnimation = (animationName: string) => {
    if (!rendererRef.current || !isReady) {
      console.warn('VRM renderer not ready')
      return
    }

    console.log(`Playing VRMA animation: ${animationName} at ${animationSpeed}x speed`)
    // Call the playVRMAAnimation method through the renderer
    const animController = (rendererRef.current as any).animationController
    const vrmaLoader = animController?.vrmaUniversalLoader

    if (vrmaLoader && vrmaLoader.hasAnimation(animationName)) {
      // Play with custom speed
      vrmaLoader.play(animationName, {
        loop: true,
        fadeIn: 0.3,
        fadeOut: 0.3,
        timeScale: animationSpeed,  // Use current speed setting
        crossFade: true
      })
    }
  }

  // Handle VRMA file upload
  const handleVRMAUpload = async (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0]
    if (!file) return

    if (!file.name.endsWith('.vrma')) {
      alert('Please upload a .vrma file')
      return
    }

    if (!rendererRef.current || !isReady) {
      alert('VRM renderer not ready')
      return
    }

    console.log(`[VRMA Upload] Loading file: ${file.name}`)

    try {
      // Create blob URL from uploaded file
      const blobUrl = URL.createObjectURL(file)
      const animationName = file.name.replace('.vrma', '')

      // Get animation controller and universal loader
      const animController = (rendererRef.current as any).animationController
      const vrmaLoader = animController?.vrmaUniversalLoader

      if (!vrmaLoader) {
        alert('Animation loader not available')
        return
      }

      // Load the VRMA file
      console.log(`[VRMA Upload] Loading animation: ${animationName}`)
      const loaded = await vrmaLoader.loadVRMA(blobUrl, animationName)

      if (loaded) {
        console.log(`[VRMA Upload] ✅ Successfully loaded: ${animationName}`)

        // Update available animations list
        const updatedAnimations = vrmaLoader.getAnimationList()
        setVrmaAnimations(updatedAnimations)

        // Auto-play the uploaded animation
        animController.playVRMAAnimation(animationName)

        alert(`✅ Animation "${animationName}" loaded and playing!`)
      } else {
        alert(`❌ Failed to load animation: ${animationName}`)
      }
    } catch (error) {
      console.error('[VRMA Upload] Error:', error)
      alert(`❌ Error loading VRMA file: ${(error as Error).message}`)
    }

    // Reset input so the same file can be uploaded again
    event.target.value = ''
  }
  
  // Convert backend lip sync format to frontend format
  const convertBackendLipSyncToFrontend = (backendTimeline: any[]): any[] => {
    const visemeMap: Record<string, string> = {
      'A': 'Aa',
      'E': 'Ee',
      'I': 'Ih',
      'O': 'Oh',
      'U': 'Ou',
      'OPEN': 'Aa',   // 开口 → 大张嘴
      'CLOSE': 'Ih'   // 闭口 → 小开口（最接近闭嘴）
    }

    // Special weight for CLOSE viseme (lower than normal to simulate closed mouth)
    const closeVisemeWeight = 0.2  // 20% 模拟闭嘴

    console.log('[CONVERT] First 3 entries from backend:', backendTimeline.slice(0, 3))

    const frontendSequence: any[] = []

    for (let i = 0; i < backendTimeline.length; i++) {
      const entry = backendTimeline[i]
      const visemeType = visemeMap[entry.viseme?.toUpperCase()]

      if (!visemeType) {
        console.warn(`Unknown viseme: ${entry.viseme}, skipping`)
        continue
      }

      // Calculate duration based on available fields
      let durationMs = 0

      if (entry.duration !== undefined) {
        // Backend provides duration directly
        durationMs = Math.round(entry.duration * 1000)
      } else if (entry.start !== undefined && entry.end !== undefined) {
        // Backend provides start/end times
        durationMs = Math.round((entry.end - entry.start) * 1000)
      } else if (entry.start_time !== undefined && entry.end_time !== undefined) {
        // Alternative field names
        durationMs = Math.round((entry.end_time - entry.start_time) * 1000)
      } else {
        console.error(`Cannot calculate duration for entry ${i}:`, entry)
        continue
      }

      // Get base weight and apply overall multiplier
      let baseWeight = parseFloat(entry.weight?.toString() || entry.max?.toString() || "1.0")

      // Special handling for CLOSE viseme - use lower weight to simulate closed mouth
      if (entry.viseme?.toUpperCase() === 'CLOSE') {
        baseWeight = closeVisemeWeight
      }

      const adjustedWeight = (baseWeight * lipSyncWeightMultiplier).toFixed(2)

      frontendSequence.push({
        Type: visemeType,
        Time: durationMs,
        max: adjustedWeight
      })

      if (i < 3) {
        console.log(`[CONVERT] Entry ${i}: ${JSON.stringify(entry)} → ${JSON.stringify(frontendSequence[i])}`)
      }
    }

    // Add a final "close mouth" frame to return to neutral
    if (frontendSequence.length > 0) {
      const closeMouthDuration = 300  // 300ms to close mouth smoothly
      const closeMouthWeight = (closeVisemeWeight * lipSyncWeightMultiplier).toFixed(2)

      frontendSequence.push({
        Type: 'Ih',
        Time: closeMouthDuration,
        max: closeMouthWeight
      })

      console.log(`[CONVERT] Added final close mouth frame: ${closeMouthDuration}ms, weight ${closeMouthWeight}`)
    }

    console.log(`[CONVERT] Converted ${frontendSequence.length} frames from ${backendTimeline.length} entries (including final close)`)
    return frontendSequence
  }

  // Handle backend test JSON file upload
  const handleBackendTestUpload = (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0]
    if (!file) return

    const reader = new FileReader()
    reader.onload = (e) => {
      try {
        const json = JSON.parse(e.target?.result as string)
        console.log('[TEST] Loaded backend test data:', {
          timestamp: json.test_info?.timestamp,
          test_count: json.test_cases?.length
        })

        setBackendTestData(json)

        // Extract and decode audio from first test case
        const firstTest = json.test_cases?.[0]
        let audioProcessed = false

        // Try different audio format fields
        if (firstTest?.audio) {
          let base64Audio = null
          let mimeType = null

          // Check for different audio formats
          if (firstTest.audio.base64_mp3) {
            base64Audio = firstTest.audio.base64_mp3
            mimeType = 'audio/mpeg'
            console.log('[TEST] Found MP3 audio')
          } else if (firstTest.audio.base64_wav) {
            base64Audio = firstTest.audio.base64_wav
            mimeType = 'audio/wav'
            console.log('[TEST] Found WAV audio')
          } else if (firstTest.audio.base64_m4a) {
            base64Audio = firstTest.audio.base64_m4a
            mimeType = 'audio/mp4'
            console.log('[TEST] Found M4A audio')
          } else if (firstTest.audio.base64_ogg) {
            base64Audio = firstTest.audio.base64_ogg
            mimeType = 'audio/ogg'
            console.log('[TEST] Found OGG audio')
          }

          if (base64Audio && mimeType) {
            try {
              // Decode base64 to blob
              const binaryString = atob(base64Audio)
              const bytes = new Uint8Array(binaryString.length)
              for (let i = 0; i < binaryString.length; i++) {
                bytes[i] = binaryString.charCodeAt(i)
              }
              const blob = new Blob([bytes], { type: mimeType })
              const url = URL.createObjectURL(blob)

              setTestAudioUrl(url)
              console.log(`[TEST] Audio decoded successfully (${mimeType})`)
              audioProcessed = true
            } catch (error) {
              console.error('[TEST] Failed to decode audio:', error)
            }
          }
        }

        if (!audioProcessed) {
          console.warn('[TEST] No audio data found in JSON')
        }

        // 🆕 检测动画时间线
        const animationTimeline = firstTest?.animation_timeline
        if (animationTimeline && Array.isArray(animationTimeline)) {
          console.log('[TEST] 🎬 Found animation timeline:', {
            count: animationTimeline.length,
            animations: animationTimeline.map(a => `${a.animation}@${a.timestamp_ms}ms`)
          })
          console.log('[TEST] Animation details:', animationTimeline)
        } else {
          console.log('[TEST] ⚠️ No animation timeline found in JSON')
        }

        // 🆕 检测表情时间线
        const expressionTimeline = firstTest?.expression_timeline
        if (expressionTimeline && Array.isArray(expressionTimeline)) {
          console.log('[TEST] 😊 Found expression timeline:', {
            count: expressionTimeline.length,
            expressions: expressionTimeline.map(e => `${e.expression}@${e.timestamp_ms}ms`)
          })
          console.log('[TEST] Expression details:', expressionTimeline)
        } else {
          console.log('[TEST] ⚠️ No expression timeline found in JSON')
        }

        alert(`✅ Loaded test data:\n- Audio: ${firstTest?.audio?.size_kb} KB\n- Duration: ${firstTest?.lipsync?.audio_duration}s\n- Phonemes: ${firstTest?.lipsync?.phoneme_count}\n- Animations: ${animationTimeline?.length || 0}\n- Expressions: ${expressionTimeline?.length || 0}`)
      } catch (error) {
        console.error('[TEST] Failed to parse JSON:', error)
        alert('❌ Invalid JSON format: ' + (error as Error).message)
      }
    }
    reader.readAsText(file)
  }

  // Play backend test (audio + lip sync + animation)
  const playBackendTest = () => {
    if (!backendTestData || !testAudioUrl || !isReady) {
      alert('Please upload a test JSON file first')
      return
    }

    const firstTest = backendTestData.test_cases?.[0]
    if (!firstTest) {
      alert('No test case found in JSON')
      return
    }

    // Convert lip sync timeline
    const backendTimeline = firstTest.lipsync?.timeline
    if (!backendTimeline || !Array.isArray(backendTimeline)) {
      alert('No valid lip sync timeline found')
      return
    }

    const frontendSequence = convertBackendLipSyncToFrontend(backendTimeline)
    console.log('[TEST] Converted lip sync sequence:', {
      original: backendTimeline.length,
      converted: frontendSequence.length
    })

    // Start lip sync
    const lipSyncController = (rendererRef.current as any)?.lipSyncController
    if (lipSyncController) {
      lipSyncController.startWithSequence(frontendSequence)
    }

    // 🆕 获取动画时间线
    const animationTimeline = firstTest.animation_timeline
    if (animationTimeline && Array.isArray(animationTimeline) && animationTimeline.length > 0) {
      console.log('[TEST] 🎬 Using UnifiedAnimationManager for scheduling:', animationTimeline)

      // 🎯 使用 UnifiedAnimationManager 调度动画（正确方式）
      const unifiedAnimManager = (rendererRef.current as any)?.unifiedAnimationManager
      if (unifiedAnimManager) {
        // 获取 AudioContext 时间（如果有音频的话）
        const audioContext = (testAudioRef.current as any)?.context
        const audioStartTime = audioContext?.currentTime || (performance.now() / 1000)

        // 调度动画时间线
        unifiedAnimManager.scheduleAnimationTimeline(animationTimeline, audioStartTime)
      } else {
        console.warn('[TEST] ⚠️ UnifiedAnimationManager not available')
      }
    } else {
      console.log('[TEST] ⚠️ No animation timeline to schedule')
    }

    // 🆕 获取表情时间线
    const expressionTimeline = firstTest.expression_timeline
    if (expressionTimeline && Array.isArray(expressionTimeline) && expressionTimeline.length > 0) {
      console.log('[TEST] 😊 Expression Timeline Data:', expressionTimeline)

      // 🐛 详细日志：检查每个表情的 duration
      expressionTimeline.forEach((expr: any, idx: number) => {
        console.log(`[TEST] Expression ${idx}:`, {
          expression: expr.expression,
          timestamp_ms: expr.timestamp_ms,
          duration_ms: expr.duration_ms,
          intensity: expr.intensity
        })
      })

      // 🎯 使用 UnifiedAnimationManager 调度表情时间线
      const unifiedAnimManager = (rendererRef.current as any)?.unifiedAnimationManager
      if (unifiedAnimManager) {
        // 获取 AudioContext 时间（与音频同步）
        const audioContext = (testAudioRef.current as any)?.context
        const audioStartTime = audioContext?.currentTime || (performance.now() / 1000)

        console.log('[TEST] 🎬 Scheduling expressions with audioStartTime:', audioStartTime)

        // 调度表情时间线（与 animation_timeline 完全对标）
        unifiedAnimManager.scheduleExpressionTimeline(expressionTimeline, audioStartTime)
      } else {
        console.warn('[TEST] ⚠️ UnifiedAnimationManager not available for expressions')
      }
    } else {
      console.log('[TEST] ⚠️ No expression timeline to schedule')
    }

    // Play audio
    if (testAudioRef.current) {
      testAudioRef.current.currentTime = 0
      testAudioRef.current.play()
      console.log('[TEST] 🎵 Playing audio + lip sync + animations + expressions')
    }
  }

  // Test lip sync function with JSON sequence
  const testLipSync = () => {
    if (!rendererRef.current || !isReady || !lipSyncTestJson) {
      console.warn('Cannot test lip sync: renderer not ready or no JSON')
      return
    }

    const lipSyncController = (rendererRef.current as any).lipSyncController
    if (lipSyncController) {
      try {
        // Parse JSON sequence
        const sequence = JSON.parse(lipSyncTestJson)

        // Validate format
        if (!Array.isArray(sequence)) {
          alert('JSON must be an array')
          return
        }

        if (sequence.length === 0) {
          alert('Sequence is empty')
          return
        }

        // Validate each frame
        for (const frame of sequence) {
          if (!frame.Type || !frame.Time || frame.max === undefined) {
            alert('Invalid frame format. Each frame must have Type, Time, and max')
            return
          }
        }

        // Add final close mouth frame to manual JSON sequence too
        const closeMouthWeight = (0.2 * lipSyncWeightMultiplier).toFixed(2)
        sequence.push({
          Type: 'Ih',
          Time: 300,
          max: closeMouthWeight
        })

        console.log(`[TEST] Testing lip sync with JSON sequence (${sequence.length} frames, including final close)`)
        lipSyncController.startWithSequence(sequence)

      } catch (error) {
        console.error('[TEST] Failed to parse JSON:', error)
        alert('Invalid JSON format: ' + (error as Error).message)
      }
    }
  }
  
  // Handle intensity change
  const handleIntensityChange = (value: number) => {
    setLipSyncIntensity(value)
    const lipSyncController = (rendererRef.current as any)?.lipSyncController
    if (lipSyncController) {
      lipSyncController.setIntensity(value)
    }
  }

  // Handle weight multiplier change
  const handleWeightMultiplierChange = (value: number) => {
    setLipSyncWeightMultiplier(value)
    const lipSyncController = (rendererRef.current as any)?.lipSyncController
    if (lipSyncController) {
      lipSyncController.setWeightMultiplier(value)
    }
  }

  // Handle transition ratio change
  const handleTransitionRatioChange = (value: number) => {
    setLipSyncTransitionRatio(value)
    const lipSyncController = (rendererRef.current as any)?.lipSyncController
    if (lipSyncController) {
      lipSyncController.setTransitionRatio(value)
    }
  }

  // Handle expression intensity multiplier change
  const handleExpressionIntensityChange = (value: number) => {
    setExpressionIntensityMultiplier(value)
    if (rendererRef.current) {
      (rendererRef.current as any).setExpressionIntensityMultiplier(value)
    }
  }

  const cameraModeIcons = {
    [CameraMode.ORBIT]: <Move3d className="h-4 w-4" />,
    [CameraMode.FIXED]: <Camera className="h-4 w-4" />,
    [CameraMode.FOLLOW]: <Users className="h-4 w-4" />,
    [CameraMode.CINEMATIC]: <Video className="h-4 w-4" />,
    [CameraMode.FPS]: <Focus className="h-4 w-4" />,
    [CameraMode.PRESET]: <Settings className="h-4 w-4" />
  }

  return (
    <div className={`flex h-full overflow-hidden ${className || ''}`}>
      {/* Main Content Area */}
      <div className={`flex items-center justify-center transition-all duration-300 ${showControls && isPanelOpen ? 'w-1/2' : 'w-full'}`}>
        {/* Canvas Container - Full height in panel mode, 9:16 in overlay mode */}
        <div
          className={isPanelMode ? "relative h-full w-full" : "relative"}
          style={isPanelMode ? {} : { aspectRatio: '9/16', maxHeight: '90vh', height: '90vh' }}
          onClick={() => {
            // Hide control bar when clicking avatar area (only in overlay mode)
            if (!isPanelMode && isControlBarVisible) {
              setIsControlBarVisible(false)
            }
          }}
        >
          {/* Top Controls - Only show in overlay mode */}
          {!isPanelMode && (
            <div
              className="absolute top-4 left-4 right-4 z-30 flex justify-between"
              onClick={(e) => e.stopPropagation()}
            >
              <div className="flex gap-2">
                {/* 只在开发环境显示控制面板按钮 */}
                {showControls && (
                  <Button
                    variant="ghost"
                    size="icon"
                    onClick={() => setIsPanelOpen(!isPanelOpen)}
                    className="bg-background/80 backdrop-blur"
                    title={isPanelOpen ? 'Close Control Panel' : 'Open Control Panel'}
                  >
                    {isPanelOpen ? <PanelRightClose className="h-4 w-4" /> : <PanelRightOpen className="h-4 w-4" />}
                  </Button>
                )}

                {showDebug && (
                  <Button
                    variant="ghost"
                    size="icon"
                    onClick={() => setShowDebugPanel(!showDebugPanel)}
                    className="bg-background/80 backdrop-blur"
                    title={showDebugPanel ? 'Hide Debug Panel' : 'Show Debug Panel'}
                  >
                    {showDebugPanel ? <BugOff className="h-4 w-4" /> : <Bug className="h-4 w-4" />}
                  </Button>
                )}
              </div>
            </div>
          )}

          {/* Canvas - Transparent background in panel mode, black in overlay mode */}
          <div className={`w-full h-full rounded-lg overflow-hidden relative ${isPanelMode ? 'bg-transparent' : 'bg-black'}`}>
            {isLoading && (
              <div
                className="absolute inset-0 flex flex-col items-center justify-center bg-gradient-to-b from-gray-900 to-black z-10"
                onClick={(e) => e.stopPropagation()}
              >
                <div className="text-center space-y-8">
                  {/* Avatar Placeholder */}
                  <div className="w-32 h-32 rounded-full overflow-hidden mx-auto animate-pulse">
                    <img 
                      src="/headshot.png" 
                      alt="Avatar" 
                      className="w-full h-full object-cover"
                    />
                  </div>
                  
                  {/* Calling Status */}
                  <div className="space-y-2">
                    <p className="text-2xl font-light text-white">Calling...</p>
                    <p className="text-sm text-gray-400">
                      {loadingProgress < 0.3 ? 'Connecting...' : 
                       loadingProgress < 0.6 ? 'Establishing connection...' :
                       loadingProgress < 0.9 ? 'Loading avatar...' : 'Almost ready...'}
                    </p>
                  </div>
                  
                  {/* Animated Dots */}
                  <div className="flex justify-center space-x-2">
                    <div className="w-2 h-2 bg-white rounded-full animate-bounce" style={{ animationDelay: '0ms' }}></div>
                    <div className="w-2 h-2 bg-white rounded-full animate-bounce" style={{ animationDelay: '150ms' }}></div>
                    <div className="w-2 h-2 bg-white rounded-full animate-bounce" style={{ animationDelay: '300ms' }}></div>
                  </div>
                </div>
                
                {/* End Call Button During Loading */}
                {onClose && (
                  <Button
                    variant="destructive"
                    size="icon"
                    onClick={onClose}
                    className="absolute bottom-8 h-16 w-16 rounded-full shadow-lg hover:scale-110 transition-transform"
                    title="Cancel Call"
                  >
                    <Phone className="h-6 w-6 rotate-[135deg]" />
                  </Button>
                )}
              </div>
            )}
        
            {error && (
              <div
                className="absolute inset-0 flex items-center justify-center z-10"
                onClick={(e) => e.stopPropagation()}
              >
                <div className="text-center text-destructive">
                  <p className="text-lg font-semibold mb-2">Error</p>
                  <p className="text-sm">{error}</p>
                </div>
              </div>
            )}
        
            <div 
              ref={containerRef}
              className="w-full h-full"
              style={{ 
                display: error ? 'none' : 'block'
              }}
            />
            
            {/* STT Debug Panel - Only show in overlay mode */}
            {!isPanelMode && showDebugPanel && !isLoading && (
              <div
                className="absolute top-20 left-4 w-80 max-h-[70vh] overflow-y-auto"
                onClick={(e) => e.stopPropagation()}
              >
                <STTDebugPanel debugInfo={sttDebugInfo} />
              </div>
            )}

            {/* Last Turn Display - Chat bubbles above input box */}
            {showLastTurn && !isLoading && !isPanelMode && (displayedTurn.user || currentResponse || displayedTurn.assistant || isProcessing) && (
              <div
                className={`absolute left-4 right-4 z-20 flex flex-col gap-3 ${
                  isTextMode
                    ? (isControlBarVisible ? 'bottom-52' : 'bottom-40')
                    : (isControlBarVisible ? 'bottom-32' : 'bottom-20')
                }`}
                onClick={(e) => e.stopPropagation()}
              >
                {/* User message (right side) - First in timeline */}
                {displayedTurn.user && (
                  <div
                    className={`flex justify-end transition-all duration-300 ${
                      isTransitioning
                        ? 'opacity-0 -translate-y-4'
                        : 'opacity-100 translate-y-0'
                    }`}
                  >
                    <div className="max-w-[75%] bg-blue-500/50 backdrop-blur-md hover:bg-blue-500/90 rounded-2xl rounded-tr-sm px-4 py-2.5 shadow-lg transition-colors duration-200">
                      <p className="text-white text-sm leading-relaxed">
                        {displayedTurn.user.content.length > 100
                          ? displayedTurn.user.content.substring(0, 100) + '...'
                          : displayedTurn.user.content}
                      </p>
                    </div>
                  </div>
                )}

                {/* AI message (left side) - Response after user */}
                {(currentResponse || displayedTurn.assistant || isProcessing) && (
                  <div
                    className={`flex justify-start transition-all duration-300 ${
                      isTransitioning && !currentResponse
                        ? 'opacity-0 -translate-y-4'
                        : 'opacity-100 translate-y-0'
                    }`}
                  >
                    <div className="max-w-[75%] bg-white/40 backdrop-blur-md hover:bg-white/90 rounded-2xl rounded-tl-sm px-4 py-2.5 shadow-lg transition-colors duration-200">
                      {currentResponse ? (
                        <p className="text-gray-900 text-sm leading-relaxed">
                          {currentResponse.length > 100 ? currentResponse.substring(0, 100) + '...' : currentResponse}
                        </p>
                      ) : displayedTurn.assistant ? (
                        <p className="text-gray-900 text-sm leading-relaxed">
                          {displayedTurn.assistant.content.length > 100
                            ? displayedTurn.assistant.content.substring(0, 100) + '...'
                            : displayedTurn.assistant.content}
                        </p>
                      ) : (
                        <div className="flex items-center gap-1">
                          <span className="w-2 h-2 bg-gray-500 rounded-full animate-bounce" style={{animationDelay: '0ms', animationDuration: '1s'}}></span>
                          <span className="w-2 h-2 bg-gray-500 rounded-full animate-bounce" style={{animationDelay: '150ms', animationDuration: '1s'}}></span>
                          <span className="w-2 h-2 bg-gray-500 rounded-full animate-bounce" style={{animationDelay: '300ms', animationDuration: '1s'}}></span>
                        </div>
                      )}
                    </div>
                  </div>
                )}
              </div>
            )}

            {/* Conversation Display */}
            {showMessages && (
              <div
                className="absolute bottom-32 left-4 right-4 max-h-[40vh] overflow-y-auto"
                onClick={(e) => e.stopPropagation()}
              >
                <div className="space-y-2 max-w-2xl mx-auto">
                {/* Previous messages */}
                {messages.slice(-3).map((msg, idx) => (
                  <div key={idx} className={`bg-black/80 backdrop-blur rounded-lg p-3 ${
                    msg.role === 'user' ? 'ml-12' : 'mr-12'
                  }`}>
                    <div className={`text-xs mb-1 ${
                      msg.role === 'user' ? 'text-blue-400' : 'text-green-400'
                    }`}>
                      {msg.role === 'user' ? '您' : 'AI'}
                    </div>
                    <div className="text-white text-sm">{msg.content}</div>
                  </div>
                ))}
                
                {/* Current AI response */}
                {currentResponse && (
                  <div className="bg-black/80 backdrop-blur rounded-lg p-3 mr-12 border border-green-500/50">
                    <div className="text-green-400 text-xs mb-1">AI (回复中...)</div>
                    <div className="text-white text-sm">{currentResponse}</div>
                  </div>
                )}
                
                {/* Current transcript being spoken */}
                {(sttState.currentTranscript || sttState.interimTranscript) && !isProcessing && (
                  <div className="bg-black/80 backdrop-blur rounded-lg p-3 ml-12 border border-blue-500/50">
                    <div className="text-blue-400 text-xs mb-1">您 (说话中...)</div>
                    <div className="text-white text-sm">
                      <span>{sttState.currentTranscript}</span>
                      <span className="text-gray-400 italic">{sttState.interimTranscript}</span>
                    </div>
                  </div>
                )}
                
                {/* Processing indicator */}
                {isProcessing && !currentResponse && (
                  <div className="bg-black/80 backdrop-blur rounded-lg p-3 text-center">
                    <div className="text-yellow-400 text-sm animate-pulse">
                      🤔 AI正在思考...
                    </div>
                  </div>
                )}
                </div>
              </div>
            )}

            {/* Text Input Area - Shows when text mode is active (not in panel mode) */}
            {isTextMode && !isLoading && !isPanelMode && (
              <div
                className={`absolute left-0 right-0 px-8 animate-in slide-in-from-bottom-5 fade-in duration-300 transition-all ${
                  isControlBarVisible ? 'bottom-32' : 'bottom-20'
                }`}
                onClick={(e) => e.stopPropagation()}
              >
                <div className="w-full">
                  <form
                    onSubmit={(e) => {
                      e.preventDefault()
                      handleTextSubmit()
                    }}
                    className="w-full"
                  >
                    <div className="relative w-full">
                      <input
                        ref={textInputRef}
                        type="text"
                        value={textInput}
                        onChange={(e) => setTextInput(e.target.value)}
                        placeholder={isProcessing ? "等待回复..." : "输入消息..."}
                        disabled={isProcessing}
                        className="w-full pl-5 pr-14 py-3.5 text-base text-white placeholder-gray-400 border border-white/30 rounded-full bg-black/70 backdrop-blur-lg focus:outline-none focus:ring-2 focus:ring-blue-400 focus:border-transparent transition-all disabled:opacity-50 disabled:cursor-not-allowed"
                        autoComplete="off"
                      />
                      {/* Send button inside input */}
                      <button
                        type="submit"
                        disabled={!textInput.trim() || isProcessing}
                        className={`absolute right-2 top-1/2 -translate-y-1/2 p-2.5 rounded-full transition-all duration-200 ${
                          textInput.trim() && !isProcessing
                            ? 'text-blue-400 hover:bg-blue-400/20 active:scale-95'
                            : 'text-gray-500 cursor-not-allowed'
                        }`}
                      >
                        {isProcessing ? (
                          <Loader2 className="h-5 w-5 animate-spin" />
                        ) : (
                          <Send className="h-5 w-5" />
                        )}
                      </button>
                    </div>
                  </form>
                </div>
              </div>
            )}

            {/* Bottom Control Bar - WeChat Style - Only show in overlay mode */}
            {!isPanelMode && onClose && !isLoading && (
              <div
                className={`absolute bottom-8 left-0 right-0 flex items-center justify-center gap-6 px-4 transition-all duration-300 ease-in-out ${
                  isControlBarVisible
                    ? 'translate-y-0 opacity-100'
                    : 'translate-y-full opacity-0 pointer-events-none'
                }`}
                onClick={(e) => e.stopPropagation()}
              >
                {/* Voice Input Button */}
                <Button
                  variant={!isTextMode && sttState.isListening ? "default" : "secondary"}
                  size="icon"
                  onClick={() => {
                    if (isTextMode) {
                      // Switch to voice mode
                      setIsTextMode(false)
                      setTextInput('')
                      if (!sttState.isListening && sttManagerRef.current) {
                        startTimeRef.current = new Date()
                        sttManagerRef.current.start()
                      }
                    } else {
                      // Toggle recording in voice mode
                      toggleRecording()
                    }
                  }}
                  className={`h-14 w-14 rounded-full shadow-lg transition-all ${
                    !isTextMode
                      ? sttState.isListening
                        ? 'bg-blue-500 hover:bg-blue-600 ring-2 ring-blue-400 ring-offset-2'
                        : 'bg-white/20 hover:bg-white/30 backdrop-blur'
                      : 'bg-white/10 hover:bg-white/20 backdrop-blur'
                  }`}
                  title={isTextMode ? 'Switch to Voice' : sttState.isListening ? 'Stop Recording' : 'Start Recording'}
                >
                  {sttState.isListening && !isTextMode ? (
                    <Mic className="h-6 w-6 text-white" />
                  ) : (
                    <MicOff className="h-6 w-6 text-white" />
                  )}
                </Button>

                {/* End Call Button */}
                <Button
                  variant="destructive"
                  size="icon"
                  onClick={() => {
                    console.log('End call button clicked')
                    onClose()
                  }}
                  className="h-16 w-16 rounded-full shadow-lg hover:scale-110 transition-transform"
                  title="End Call"
                >
                  <Phone className="h-6 w-6 rotate-[135deg]" />
                </Button>

                {/* Text Input Button */}
                <Button
                  variant={isTextMode ? "default" : "secondary"}
                  size="icon"
                  onClick={() => {
                    if (!isTextMode) {
                      // Switch to text mode
                      setIsTextMode(true)
                      if (sttState.isListening && sttManagerRef.current) {
                        sttManagerRef.current.stop()
                      }
                      // Focus input after a short delay
                      setTimeout(() => textInputRef.current?.focus(), 100)
                    } else {
                      // Switch back to voice mode
                      setIsTextMode(false)
                      setTextInput('')
                      if (sttManagerRef.current) {
                        startTimeRef.current = new Date()
                        sttManagerRef.current.start()
                      }
                    }
                  }}
                  className={`h-14 w-14 rounded-full shadow-lg transition-all ${
                    isTextMode
                      ? 'bg-blue-500 hover:bg-blue-600 ring-2 ring-blue-400 ring-offset-2'
                      : 'bg-white/10 hover:bg-white/20 backdrop-blur'
                  }`}
                  title={isTextMode ? 'Switch to Voice' : 'Switch to Text'}
                >
                  <MessageCircle className="h-6 w-6 text-white" />
                </Button>
              </div>
            )}

            {/* Toggle Button - Show when control bar is hidden */}
            {!isPanelMode && onClose && !isLoading && !isControlBarVisible && (
              <div className="absolute bottom-4 left-0 right-0 flex items-center justify-center">
                <Button
                  variant="secondary"
                  size="icon"
                  onClick={(e) => {
                    e.stopPropagation()
                    setIsControlBarVisible(true)
                  }}
                  className="h-12 w-12 rounded-full shadow-lg bg-white/10 hover:bg-white/20 backdrop-blur"
                  style={{
                    animation: 'gentle-bounce 2s ease-in-out infinite'
                  }}
                  title="Show controls"
                >
                  <ChevronUp className="h-6 w-6 text-white" />
                </Button>
                <style>{`
                  @keyframes gentle-bounce {
                    0%, 100% { transform: translateY(0); }
                    50% { transform: translateY(-8px); }
                  }
                `}</style>
              </div>
            )}

          </div>
        </div>
      </div>

      {/* Control Panel */}
      {showControls && isPanelOpen && (
        <div className="w-1/2 border-l bg-background flex flex-col h-full">
          <div className="p-4 border-b bg-background flex-shrink-0">
            <h3 className="text-lg font-semibold">Avatar Controls</h3>
          </div>
          
          <div className="p-4 space-y-6 overflow-y-auto flex-1">
            {/* Character Model Selector */}
            <div>
              <h4 className="text-sm font-semibold mb-3">Character Model</h4>
              <div className="grid grid-cols-2 gap-2">
                {availableModels.map((model) => (
                  <Button
                    key={model.path}
                    variant={currentModel === model.path ? "default" : "outline"}
                    size="sm"
                    onClick={() => handleModelChange(model.path)}
                    className="w-full"
                  >
                    <User className="h-4 w-4 mr-2" />
                    {model.name}
                  </Button>
                ))}
              </div>
            </div>

            {/* Camera Controls */}
            <div>
              <h4 className="text-sm font-semibold mb-3">Camera Mode</h4>
              <div className="grid grid-cols-2 gap-2">
                {Object.values(CameraMode).map((mode) => (
                  <Button
                    key={mode}
                    variant={currentCameraMode === mode ? "default" : "outline"}
                    size="sm"
                    onClick={() => handleCameraMode(mode)}
                    className="w-full justify-start"
                  >
                    {cameraModeIcons[mode]}
                    <span className="ml-2 capitalize">{mode}</span>
                  </Button>
                ))}
              </div>
            </div>

            {/* Camera Presets */}
            <div>
              <h4 className="text-sm font-semibold mb-3">Camera Presets</h4>
              <div className="grid grid-cols-3 gap-2">
                {Object.entries(CAMERA_PRESETS).map(([key, preset]) => (
                  <Button
                    key={key}
                    variant="outline"
                    size="sm"
                    onClick={() => handleCameraPreset(key)}
                    disabled={!isReady}
                  >
                    {preset.name}
                  </Button>
                ))}
              </div>
              <div className="flex gap-2 mt-3">
                <Button
                  variant={autoRotate ? "default" : "outline"}
                  size="sm"
                  onClick={toggleAutoRotate}
                  className="flex-1"
                >
                  <RotateCw className={`h-4 w-4 mr-2 ${autoRotate ? 'animate-spin' : ''}`} />
                  Auto Rotate
                </Button>
                <Button
                  variant="outline"
                  size="sm"
                  onClick={handleResetCamera}
                  className="flex-1"
                >
                  <RotateCcw className="h-4 w-4 mr-2" />
                  Reset Camera
                </Button>
              </div>
            </div>

            {/* VRMA Animations */}
            <div>
              <div className="flex items-center justify-between mb-3">
                <h4 className="text-sm font-semibold">
                  Animations {vrmaAnimations.length === 0 && isReady && '(Loading...)'}
                </h4>
                <span className="text-xs text-muted-foreground">
                  Speed: {animationSpeed.toFixed(1)}x
                </span>
              </div>

              {/* Speed Control */}
              <div className="mb-3">
                <div className="flex gap-2">
                  {[0.5, 0.75, 1.0, 1.5, 2.0].map((speed) => (
                    <Button
                      key={speed}
                      variant={animationSpeed === speed ? "default" : "outline"}
                      size="sm"
                      onClick={() => setAnimationSpeed(speed)}
                      disabled={!isReady}
                      className="flex-1"
                    >
                      {speed}x
                    </Button>
                  ))}
                </div>
              </div>

              {vrmaAnimations.length > 0 ? (
                <div className="grid grid-cols-2 gap-2">
                  {vrmaAnimations.map((animation) => (
                    <Button
                      key={animation}
                      variant="outline"
                      size="sm"
                      onClick={() => handleVRMAAnimation(animation)}
                      disabled={!isReady}
                      className="capitalize"
                    >
                      {animation}
                    </Button>
                  ))}
                </div>
              ) : (
                <p className="text-sm text-muted-foreground">
                  {isReady ? 'Scanning for animations...' : 'Waiting for VRM to load...'}
                </p>
              )}

              {/* Upload VRMA File */}
              <div className="mt-3">
                <label htmlFor="vrma-upload">
                  <Button
                    variant="default"
                    size="sm"
                    className="w-full"
                    disabled={!isReady}
                    onClick={() => document.getElementById('vrma-upload')?.click()}
                  >
                    <Upload className="h-4 w-4 mr-2" />
                    Upload VRMA
                  </Button>
                </label>
                <input
                  id="vrma-upload"
                  type="file"
                  accept=".vrma"
                  onChange={handleVRMAUpload}
                  className="hidden"
                />
              </div>
            </div>

            {/* Base Expressions */}
            <div>
              <h4 className="text-sm font-semibold mb-3">Base Expressions (VRM 标准)</h4>
              <div className="grid grid-cols-3 gap-2">
                {expressions.map((expression) => (
                  <Button
                    key={expression}
                    variant="outline"
                    size="sm"
                    onClick={() => handleExpression(expression)}
                    disabled={!isReady}
                    className="capitalize text-xs"
                  >
                    {expression}
                  </Button>
                ))}
              </div>
            </div>

            {/* Blended Expressions */}
            <div>
              <h4 className="text-sm font-semibold mb-3">Blended Expressions (组合表情) ✨</h4>
              <div className="space-y-4">
                {Object.entries(EXPRESSION_CATEGORIES).map(([categoryKey, category]) => (
                  <div key={categoryKey}>
                    <h5 className="text-xs font-medium text-muted-foreground mb-2">
                      {category.label}
                    </h5>
                    <div className="grid grid-cols-3 gap-2">
                      {category.expressions.map((expression) => (
                        <Button
                          key={expression}
                          variant="outline"
                          size="sm"
                          onClick={() => handleExpression(expression as ExpressionName)}
                          disabled={!isReady}
                          className="text-xs"
                        >
                          {expression.replace(/_/g, ' ')}
                        </Button>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {/* Animation Queue Builder */}
            <div>
              <h4 className="text-sm font-semibold mb-3">Animation Queue Builder 🎬</h4>
              <AnimationQueueBuilder
                animationController={rendererRef.current?.animationController || null}
                availableAnimations={vrmaAnimations}
              />
            </div>

            {/* Lip Sync Test */}
            <div>
              <h4 className="text-sm font-semibold mb-3">Lip Sync Test 🎤</h4>
              <div className="space-y-3">
                {/* Weight Multiplier Slider */}
                <div>
                  <div className="flex justify-between items-center mb-1">
                    <label className="text-xs text-muted-foreground">
                      口型幅度 Weight (全局)
                    </label>
                    <span className="text-xs font-mono">
                      {(lipSyncWeightMultiplier * 100).toFixed(0)}%
                    </span>
                  </div>
                  <p className="text-xs text-muted-foreground/70 mb-1">
                    统一调整所有口型的张开幅度
                  </p>
                  <input
                    type="range"
                    min="0"
                    max="100"
                    value={lipSyncWeightMultiplier * 100}
                    onChange={(e) => handleWeightMultiplierChange(Number(e.target.value) / 100)}
                    className="w-full h-2 bg-gray-200 rounded-lg appearance-none cursor-pointer dark:bg-gray-700"
                  />
                  <div className="flex justify-between text-xs text-muted-foreground mt-1">
                    <span>微张</span>
                    <span>自然</span>
                    <span>夸张</span>
                  </div>
                </div>

                {/* Expression Intensity Multiplier Slider */}
                <div>
                  <div className="flex justify-between items-center mb-1">
                    <label className="text-xs text-muted-foreground">
                      😊 表情强度 Expression Intensity
                    </label>
                    <span className="text-xs font-mono">
                      {(expressionIntensityMultiplier * 100).toFixed(0)}%
                    </span>
                  </div>
                  <p className="text-xs text-muted-foreground/70 mb-1">
                    控制所有表情的整体强度（包括说话时）
                  </p>
                  <input
                    type="range"
                    min="0"
                    max="100"
                    value={expressionIntensityMultiplier * 100}
                    onChange={(e) => handleExpressionIntensityChange(Number(e.target.value) / 100)}
                    className="w-full h-2 bg-gray-200 rounded-lg appearance-none cursor-pointer dark:bg-gray-700"
                  />
                  <div className="flex justify-between text-xs text-muted-foreground mt-1">
                    <span>0%</span>
                    <span>50%</span>
                    <span>100%</span>
                  </div>
                </div>

                {/* Transition Ratio Slider */}
                <div>
                  <div className="flex justify-between items-center mb-1">
                    <label className="text-xs text-muted-foreground">
                      过渡时长 Transition
                    </label>
                    <span className="text-xs font-mono">
                      {(lipSyncTransitionRatio * 100).toFixed(0)}%
                    </span>
                  </div>
                  <input
                    type="range"
                    min="0"
                    max="90"
                    value={lipSyncTransitionRatio * 100}
                    onChange={(e) => handleTransitionRatioChange(Number(e.target.value) / 100)}
                    className="w-full h-2 bg-gray-200 rounded-lg appearance-none cursor-pointer dark:bg-gray-700"
                  />
                  <div className="flex justify-between text-xs text-muted-foreground mt-1">
                    <span>快切</span>
                    <span>平滑</span>
                    <span>缓慢</span>
                  </div>
                </div>

                {/* Backend Test Data Upload */}
                <div className="border-t pt-4 mt-4">
                  <div className="flex justify-between items-center mb-2">
                    <label className="text-sm font-medium text-foreground">
                      🧪 Backend Test Data
                    </label>
                    {backendTestData && (
                      <span className="text-xs text-green-600 dark:text-green-400">
                        ✓ Loaded
                      </span>
                    )}
                  </div>
                  <p className="text-xs text-muted-foreground mb-2">
                    Upload JSON from backend (audio + lip sync + animation timeline)
                  </p>

                  <div className="flex gap-2 mb-2">
                    <label className="flex-1">
                      <input
                        type="file"
                        accept=".json"
                        onChange={handleBackendTestUpload}
                        className="hidden"
                      />
                      <Button
                        variant="outline"
                        size="sm"
                        className="w-full"
                        onClick={(e) => {
                          const input = (e.target as HTMLElement).parentElement?.querySelector('input[type="file"]') as HTMLInputElement
                          input?.click()
                        }}
                        disabled={!isReady}
                      >
                        📁 Upload JSON
                      </Button>
                    </label>

                    <Button
                      variant="default"
                      size="sm"
                      onClick={playBackendTest}
                      disabled={!isReady || !backendTestData || !testAudioUrl}
                      className="flex-1"
                    >
                      ▶️ Play Test
                    </Button>
                  </div>

                  {backendTestData && (
                    <div className="text-xs text-muted-foreground space-y-1 bg-muted/50 p-2 rounded">
                      <div>📝 Text: {backendTestData.test_cases?.[0]?.input?.text?.substring(0, 50)}...</div>
                      <div>🎵 Duration: {backendTestData.test_cases?.[0]?.lipsync?.audio_duration}s</div>
                      <div>👄 Phonemes: {backendTestData.test_cases?.[0]?.lipsync?.phoneme_count}</div>
                      <div>🎬 Animations: {backendTestData.test_cases?.[0]?.animation_timeline?.length || 0}</div>
                      <div>😊 Expressions: {backendTestData.test_cases?.[0]?.expression_timeline?.length || 0}</div>
                      {backendTestData.test_cases?.[0]?.animation_timeline?.length > 0 && (
                        <div className="text-xs text-blue-600 dark:text-blue-400 mt-1">
                          {backendTestData.test_cases[0].animation_timeline.map((a: any, i: number) => (
                            <span key={i}>{a.animation}@{a.timestamp_ms}ms{i < backendTestData.test_cases[0].animation_timeline.length - 1 ? ', ' : ''}</span>
                          ))}
                        </div>
                      )}
                      {backendTestData.test_cases?.[0]?.expression_timeline?.length > 0 && (
                        <div className="text-xs text-purple-600 dark:text-purple-400 mt-1">
                          {backendTestData.test_cases[0].expression_timeline.map((e: any, i: number) => (
                            <span key={i}>{e.expression}@{e.timestamp_ms}ms{i < backendTestData.test_cases[0].expression_timeline.length - 1 ? ', ' : ''}</span>
                          ))}
                        </div>
                      )}
                    </div>
                  )}

                  {/* Hidden audio element */}
                  {testAudioUrl && (
                    <audio
                      ref={testAudioRef}
                      src={testAudioUrl}
                      style={{ display: 'none' }}
                    />
                  )}
                </div>

                {/* JSON Sequence Input */}
                <div className="border-t pt-4 mt-4">
                  <div className="flex justify-between items-center mb-1">
                    <label className="text-xs text-muted-foreground">
                      JSON Viseme Sequence (Manual)
                    </label>
                  </div>
                  <p className="text-xs text-muted-foreground mb-2">
                    Format: {'{'}Type: "Aa"|"Ee"|"Oh"|"Ih"|"Ou", Time: ms, max: "0.0-1.0"{'}'}
                  </p>
                  <textarea
                    value={lipSyncTestJson}
                    onChange={(e) => setLipSyncTestJson(e.target.value)}
                    placeholder='[{"Type": "Ee", "Time": 500, "max": "0.63"}, {"Type": "Aa", "Time": 500, "max": "0.93"}]'
                    className="w-full px-3 py-2 border rounded-lg bg-background text-foreground font-mono text-xs"
                    rows={5}
                  />
                </div>
                <div className="flex gap-2">
                  <Button
                    variant="default"
                    size="sm"
                    onClick={testLipSync}
                    disabled={!isReady || !lipSyncTestJson}
                    className="flex-1"
                  >
                    🗣️ Play JSON
                  </Button>
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => {
                      const lipSyncController = (rendererRef.current as any)?.lipSyncController
                      if (lipSyncController) {
                        lipSyncController.stop()
                      }
                    }}
                    disabled={!isReady}
                  >
                    Stop
                  </Button>
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => {
                      if (rendererRef.current) {
                        rendererRef.current.printAllBlendShapes()
                        alert('Blend shapes printed to console (F12)')
                      }
                    }}
                    disabled={!isReady}
                    title="Print all available blend shapes to console"
                  >
                    🎭
                  </Button>
                </div>
                
                {/* Quick Test Presets */}
                <div className="text-xs text-muted-foreground mb-1">
                  Example sequences:
                </div>
                <div className="grid grid-cols-2 gap-1">
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => {
                      setLipSyncTestJson('[{"Type": "Aa", "Time": 500, "max": "0.93"}]')
                      setTimeout(() => testLipSync(), 50)
                    }}
                    disabled={!isReady}
                    className="text-xs"
                  >
                    Single Aa
                  </Button>
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => {
                      setLipSyncTestJson('[{"Type": "Aa", "Time": 300, "max": "0.9"}, {"Type": "Oh", "Time": 300, "max": "0.8"}, {"Type": "Ee", "Time": 300, "max": "0.6"}]')
                      setTimeout(() => testLipSync(), 50)
                    }}
                    disabled={!isReady}
                    className="text-xs"
                  >
                    3 Vowels
                  </Button>
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => {
                      const userExample = '[{"Type": "Ee", "Time": 500, "max": "0.63"}, {"Type": "Ee", "Time": 500, "max": "0.63"}, {"Type": "Aa", "Time": 500, "max": "0.93"}, {"Type": "Oh", "Time": 500, "max": "0.78"}, {"Type": "Ee", "Time": 500, "max": "0.63"}, {"Type": "Ee", "Time": 500, "max": "0.63"}, {"Type": "Ee", "Time": 500, "max": "0.63"}, {"Type": "Aa", "Time": 500, "max": "0.93"}, {"Type": "Aa", "Time": 500, "max": "0.93"}, {"Type": "Ee", "Time": 500, "max": "0.63"}]'
                      setLipSyncTestJson(userExample)
                      setTimeout(() => testLipSync(), 50)
                    }}
                    disabled={!isReady}
                    className="text-xs"
                  >
                    User Example
                  </Button>
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => {
                      setLipSyncTestJson('[{"Type": "Ih", "Time": 200, "max": "0.5"}, {"Type": "Aa", "Time": 200, "max": "0.9"}, {"Type": "Oh", "Time": 200, "max": "0.7"}, {"Type": "Ee", "Time": 200, "max": "0.6"}, {"Type": "Ou", "Time": 200, "max": "0.8"}]')
                      setTimeout(() => testLipSync(), 50)
                    }}
                    disabled={!isReady}
                    className="text-xs"
                  >
                    Fast Test
                  </Button>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
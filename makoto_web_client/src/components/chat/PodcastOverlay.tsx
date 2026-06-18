import { useState, useEffect, useRef } from 'react'
import { X, Mic, Play, Pause, Download, Loader2, Sparkles, Search, TrendingUp, Merge, Volume2, Calendar, Hash } from 'lucide-react'
import { Button } from '../ui/Button'
import { cn } from '../../utils/cn'
import { generatePodcast, fetchRecentPodcasts, fetchPodcastDetail, fetchPodcastKeywords, getWebSocketClient } from '../../api/makotoApi'
import { AuthService } from '../../utils/auth'
import { API_CONFIG } from '../../config/api.config'

interface PodcastOverlayProps {
  isOpen: boolean
  onClose: () => void
}

interface WorkflowStage {
  id: string
  name: string
  icon: React.ComponentType<{ className?: string }>
  status: 'pending' | 'processing' | 'completed' | 'error'
  progress?: number
  detail?: string
}

// Mock data for demonstration
// const MOCK_WORKFLOW_STAGES: WorkflowStage[] = [
//   {
//     id: 'search',
//     name: '搜索新闻',
//     icon: Search,
//     status: 'completed',
//     progress: 100,
//     detail: '找到 15 条相关新闻'
//   },
//   {
//     id: 'tone',
//     name: '语气处理',
//     icon: Sparkles,
//     status: 'completed',
//     progress: 100,
//     detail: '4 个类别处理完成'
//   },
//   {
//     id: 'merge',
//     name: '内容合并',
//     icon: Merge,
//     status: 'processing',
//     progress: 65,
//     detail: '正在生成脚本...'
//   },
//   {
//     id: 'tts',
//     name: '音频生成',
//     icon: Volume2,
//     status: 'pending',
//     progress: 0,
//     detail: '等待中'
//   }
// ]

// const MOCK_SCRIPT = `【开场白】
// 欢迎收听今日AI播报，我是您的智能主播。今天我们为您带来科技和金融领域的最新动态。
// 
// 【科技新闻】
// 首先让我们关注人工智能领域。OpenAI最新发布的GPT-5模型在多项基准测试中取得突破性进展，其推理能力相比前代提升了40%。这一进展预示着AI技术正在向通用人工智能迈进...
// 
// 【金融市场】
// 转到金融市场方面，纳斯达克指数今日收盘上涨1.2%，科技股普遍走强。特斯拉股价大涨5%，主要受益于其最新季度财报超预期表现...
// 
// 【结束语】
// 以上就是今天的主要新闻，感谢您的收听，我们下期再见。`

export function PodcastOverlay({ isOpen, onClose }: PodcastOverlayProps) {
  const [keywords, setKeywords] = useState<string[]>([])
  const [inputValue, setInputValue] = useState('')
  const [isGenerating, setIsGenerating] = useState(false)
  const [workflowStages, setWorkflowStages] = useState<WorkflowStage[]>([])
  const [generatedScript, setGeneratedScript] = useState('')
  const [audioUrl, setAudioUrl] = useState<string | null>(null)
  const [isPlaying, setIsPlaying] = useState(false)
  const [currentTime, setCurrentTime] = useState(0)
  const [duration, setDuration] = useState(180) // 3 minutes in seconds
  const [taskId, setTaskId] = useState<string | null>(null)
  const [suggestedKeywords, setSuggestedKeywords] = useState<string[]>([])
  const [isLoadingKeywords, setIsLoadingKeywords] = useState(false)
  const [placeholderKeyword, setPlaceholderKeyword] = useState<string>('')
  
  // New states for history tab
  const [activeTab, setActiveTab] = useState<'generate' | 'history'>('generate')
  const [recentPodcasts, setRecentPodcasts] = useState<any[]>([])
  const [selectedPodcastIndex, setSelectedPodcastIndex] = useState<number | null>(null)
  const [isLoadingHistory, setIsLoadingHistory] = useState(false)
  const [selectedPodcastContent, setSelectedPodcastContent] = useState<string | null>(null)
  const [isLoadingContent, setIsLoadingContent] = useState(false)
  
  // Audio playback states
  const audioRef = useRef<HTMLAudioElement | null>(null)
  const realtimeAudioRef = useRef<HTMLAudioElement | null>(null)
  const [isAudioPlaying, setIsAudioPlaying] = useState(false)
  const [audioCurrentTime, setAudioCurrentTime] = useState(0)
  const [audioDuration, setAudioDuration] = useState(0)
  const [audioLoading, setAudioLoading] = useState(false)
  const [playingPodcastId, setPlayingPodcastId] = useState<string | null>(null)

  // Listen to WebSocket events for podcast progress
  useEffect(() => {
    if (!isGenerating || !taskId) return
    
    const wsClient = getWebSocketClient()
    if (!wsClient) {
      console.log('[PodcastOverlay] No WebSocket client available')
      return
    }
    
    // Handler for podcast progress events
    const handlePodcastProgress = (data: any) => {
      console.log('[PodcastOverlay] Received progress:', data)
      
      const node = data.node
      const status = data.status // 实际的状态消息，如"正在搜索"
      const additionalData = data.data || {}
      
      // Initialize workflow stages if not already done
      if (workflowStages.length === 0) {
        setWorkflowStages([
          {
            id: 'search',
            name: '搜索新闻',
            icon: Search,
            status: 'pending',
            progress: 0,
            detail: '等待中'
          },
          {
            id: 'learn',
            name: '学习整理',
            icon: Sparkles,
            status: 'pending',
            progress: 0,
            detail: '等待中'
          },
          {
            id: 'tone',
            name: '语气处理',
            icon: Sparkles,
            status: 'pending',
            progress: 0,
            detail: '等待中'
          },
          {
            id: 'merge',
            name: '内容朗读',
            icon: Volume2,
            status: 'pending',
            progress: 0,
            detail: '等待中'
          },
          {
            id: 'tts',
            name: '音频生成',
            icon: Volume2,
            status: 'pending',
            progress: 0,
            detail: '等待中'
          }
        ])
      }
      
      // Update stages based on node progress
      setWorkflowStages(stages => {
        const newStages = [...stages]
        
        // Map node names to stage IDs - map to correct stages based on status
        const nodeToStage: { [key: string]: string } = {
          'prepare_context': 'search', // 正在搜索
          'search': 'learn',           // 正在学习
          'tone_processor': 'tone',    // 正在总结
          'merge': 'merge',            // 正在朗读
          'tts': 'tts'                // 完成
        }
        
        const stageId = nodeToStage[node]
        if (!stageId) return stages
        
        const stageIndex = newStages.findIndex(s => s.id === stageId)
        if (stageIndex === -1) return stages
        
        // 根据不同节点生成详细信息
        let detailText = status // 默认使用状态消息
        if (node === 'prepare_context' && additionalData.keywords) {
          detailText = `正在搜索: ${additionalData.keywords.join(', ')}`
        } else if (node === 'search' && additionalData.news_count) {
          detailText = `找到 ${additionalData.news_count} 条新闻`
        } else if (node === 'tone_processor' && additionalData.segments_count) {
          detailText = `处理 ${additionalData.segments_count} 个段落，共 ${additionalData.total_chars} 字`
        } else if (node === 'merge' && additionalData.content_length) {
          detailText = `合并完成，共 ${additionalData.content_length} 字`
        } else if (node === 'tts' && additionalData.duration_ms) {
          const seconds = Math.round(additionalData.duration_ms / 1000)
          detailText = `生成完成，时长 ${seconds} 秒`
        }
        
        // 标记之前的所有阶段为完成
        for (let i = 0; i < stageIndex; i++) {
          if (newStages[i].status !== 'completed') {
            newStages[i] = {
              ...newStages[i],
              status: 'completed',
              progress: 100,
              detail: newStages[i]?.detail?.startsWith('等待') ? '已完成' : newStages[i]?.detail || ''
            }
          }
        }
        
        // 更新当前阶段为处理中
        newStages[stageIndex] = {
          ...newStages[stageIndex],
          status: 'processing',
          progress: 75,
          detail: detailText
        }
        
        // 如果是最后一个节点(tts)且状态是"完成"，标记为完成
        if (node === 'tts' && status === '完成') {
          newStages[stageIndex] = {
            ...newStages[stageIndex],
            status: 'completed',
            progress: 100,
            detail: detailText
          }
          setIsGenerating(false)
          
          // 从 additional_data 获取 user_id 和 execution_id
          const userId = additionalData.user_id || data.user_id
          const executionId = additionalData.execution_id || data.execution_id
          
          if (userId && executionId) {
            console.log('[PodcastOverlay] Podcast completed, fetching detail:', userId, executionId)
            
            // 第一个请求：获取元数据
            fetchPodcastDetail(userId, executionId).then(result => {
              if (result.success && result.data) {
                console.log('[PodcastOverlay] Got podcast detail:', result.data)
                
                // 设置生成的脚本内容
                setGeneratedScript(result.data.final_content || '播客生成完成！')
                
                // 第二个请求：准备音频 URL（用于播放）
                if (result.data.audio_upload?.object_id) {
                  const token = AuthService.getAccessToken()
                  const audioUrl = API_CONFIG.PODCAST.AUDIO(result.data.audio_upload.object_id, token || undefined)
                  console.log('[PodcastOverlay] Audio URL ready:', audioUrl)
                  setAudioUrl(audioUrl)
                } else {
                  console.warn('[PodcastOverlay] No audio_upload info in response')
                }
              } else {
                console.error('[PodcastOverlay] Failed to fetch detail:', result.error)
                setGeneratedScript('播客生成完成，但获取详情失败。')
              }
            }).catch(err => {
              console.error('[PodcastOverlay] Error fetching detail:', err)
              setGeneratedScript('播客生成完成，但获取详情出错。')
            })
          } else {
            console.warn('[PodcastOverlay] Missing user_id or execution_id in completion data')
            setGeneratedScript('播客生成完成！')
          }
        }
        
        return newStages
      })
    }
    
    // Handler for podcast completion
    const handlePodcastComplete = (data: any) => {
      console.log('[PodcastOverlay] Podcast complete:', data)
      setIsGenerating(false)
      
      // Mark all stages as completed
      setWorkflowStages(stages => 
        stages.map(stage => ({ ...stage, status: 'completed', progress: 100 }))
      )
      
      // TODO: Fetch the actual results from the server
      setGeneratedScript('播客生成完成！')
    }
    
    // Handler for podcast error
    const handlePodcastError = (data: any) => {
      console.log('[PodcastOverlay] Podcast error:', data)
      setIsGenerating(false)
      
      // Mark current processing stage as error
      setWorkflowStages(stages => {
        const newStages = [...stages]
        const processingIndex = newStages.findIndex(s => s.status === 'processing')
        if (processingIndex !== -1) {
          newStages[processingIndex] = {
            ...newStages[processingIndex],
            status: 'error',
            detail: data.error || '处理失败'
          }
        }
        return newStages
      })
      
      // Show error message
      setGeneratedScript(`生成失败：${data.error || '未知错误'}\n\n请检查输入并重试。`)
    }
    
    // Subscribe to events
    wsClient.on('podcast-progress', handlePodcastProgress)
    wsClient.on('podcast-complete', handlePodcastComplete)
    wsClient.on('podcast-error', handlePodcastError)
    
    // Cleanup
    return () => {
      wsClient.off('podcast-progress', handlePodcastProgress)
      wsClient.off('podcast-complete', handlePodcastComplete)
      wsClient.off('podcast-error', handlePodcastError)
    }
  }, [isGenerating, taskId])

  // Clean up audio on unmount
  useEffect(() => {
    return () => {
      if (audioRef.current) {
        audioRef.current.pause()
        audioRef.current.src = ''
        audioRef.current.load()
        audioRef.current = null
      }
    }
  }, [])
  
  // Stop audio when switching podcasts
  useEffect(() => {
    if (selectedPodcastIndex !== null && audioRef.current && recentPodcasts[selectedPodcastIndex]) {
      const currentPodcast = recentPodcasts[selectedPodcastIndex]
      if (playingPodcastId && playingPodcastId !== currentPodcast.execution_id) {
        audioRef.current.pause()
        setIsAudioPlaying(false)
      }
    }
  }, [selectedPodcastIndex, playingPodcastId, recentPodcasts])
  
  // Load recent podcasts and keywords when overlay opens
  useEffect(() => {
    if (!isOpen) return
    
    const loadData = async () => {
      const user = AuthService.getCurrentUser()
      if (!user) return
      
      // Load keywords for suggestions
      setIsLoadingKeywords(true)
      const keywordsResult = await fetchPodcastKeywords(user.user_id)
      if (keywordsResult.success && keywordsResult.data && keywordsResult.data.keywords.length > 0) {
        console.log('[PodcastOverlay] Loaded keywords:', keywordsResult.data.keywords)
        const allKeywords = keywordsResult.data.keywords
        
        // Use up to 10 keywords as suggestions
        setSuggestedKeywords(allKeywords.slice(0, 10))
        
        // If no keywords are selected yet, randomly select 1 keyword as default
        let selectedKeyword = ''
        if (keywords.length === 0 && allKeywords.length > 0) {
          const randomIndex = Math.floor(Math.random() * Math.min(allKeywords.length, 5)) // Pick from first 5
          selectedKeyword = allKeywords[randomIndex]
          setKeywords([selectedKeyword])
        }
        
        // Set a random placeholder keyword (different from the selected one)
        const availableForPlaceholder = allKeywords.filter(k => k !== selectedKeyword && !keywords.includes(k))
        if (availableForPlaceholder.length > 0) {
          const placeholderIndex = Math.floor(Math.random() * Math.min(availableForPlaceholder.length, 5))
          setPlaceholderKeyword(availableForPlaceholder[placeholderIndex])
        } else if (allKeywords.length > 0) {
          // If somehow no available keywords, just use any from the list
          setPlaceholderKeyword(allKeywords[allKeywords.length - 1])
        }
      } else {
        console.error('[PodcastOverlay] Failed to load keywords:', keywordsResult.error)
        // Fallback to default suggestions if API fails
        const fallback = ['ChatGPT', '量子计算', '元宇宙', '区块链', '新能源汽车']
        setSuggestedKeywords(fallback)
        // Random default from fallback
        const randomIndex = Math.floor(Math.random() * fallback.length)
        if (keywords.length === 0) {
          setKeywords([fallback[randomIndex]])
        }
        // Set placeholder from remaining fallback keywords
        const availableFallback = fallback.filter(k => k !== fallback[randomIndex])
        const placeholderIndex = Math.floor(Math.random() * availableFallback.length)
        setPlaceholderKeyword(availableFallback[placeholderIndex])
      }
      setIsLoadingKeywords(false)
      
      // Load recent podcasts
      setIsLoadingHistory(true)
      const result = await fetchRecentPodcasts(user.user_id, 5)
      
      if (result.success && result.data) {
        console.log('[PodcastOverlay] Loaded recent podcasts:', result.data.count)
        setRecentPodcasts(result.data.podcasts)
        // Auto-select the first podcast if available
        if (result.data.podcasts.length > 0) {
          setSelectedPodcastIndex(0)
          // Load the first podcast's content
          loadPodcastContent(result.data.podcasts[0].execution_id)
        }
      } else {
        console.error('[PodcastOverlay] Failed to load recent podcasts:', result.error)
      }
      setIsLoadingHistory(false)
    }
    
    loadData()
  }, [isOpen])
  
  // Clean up audio when closing
  const handleClose = () => {
    // Clean up history tab audio
    if (audioRef.current) {
      audioRef.current.pause()
      audioRef.current.src = ''
    }
    // Clean up real-time tab audio
    if (realtimeAudioRef.current) {
      realtimeAudioRef.current.pause()
      realtimeAudioRef.current.src = ''
      realtimeAudioRef.current = null
    }
    setIsPlaying(false)
    setIsAudioPlaying(false)
    onClose()
  }
  
  // Handle escape key
  useEffect(() => {
    if (!isOpen) return
    
    const handleEscape = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        handleClose()
      }
    }
    
    document.addEventListener('keydown', handleEscape)
    return () => document.removeEventListener('keydown', handleEscape)
  }, [isOpen])
  
  // Enable horizontal scroll with mouse wheel for podcast cards
  useEffect(() => {
    if (activeTab !== 'history' || !isOpen) return
    
    let scrollContainer: Element | null = null
    let wheelHandler: ((e: WheelEvent) => void) | null = null
    
    // 需要延迟一下等待 DOM 更新
    const timer = setTimeout(() => {
      scrollContainer = document.querySelector('.podcast-cards-container')
      if (!scrollContainer) {
        console.log('[PodcastOverlay] Cannot find podcast cards container')
        return
      }
      
      console.log('[PodcastOverlay] Adding wheel handler to podcast cards')
      
      wheelHandler = (e: WheelEvent) => {
        // 如果有垂直滚动，转换为横向滚动
        if (Math.abs(e.deltaY) > Math.abs(e.deltaX)) {
          e.preventDefault()
          e.stopPropagation()
          scrollContainer!.scrollLeft += e.deltaY * 2 // 加快滚动速度
        }
      }
      
      scrollContainer.addEventListener('wheel', wheelHandler as EventListener, { passive: false })
    }, 100)
    
    // 清理函数
    return () => {
      clearTimeout(timer)
      if (scrollContainer && wheelHandler) {
        scrollContainer.removeEventListener('wheel', wheelHandler as EventListener)
      }
    }
  }, [activeTab, isOpen, recentPodcasts])

  const handleAddKeyword = () => {
    if (inputValue.trim() && !keywords.includes(inputValue.trim())) {
      setKeywords([...keywords, inputValue.trim()])
      setInputValue('')
    }
  }

  const handleRemoveKeyword = (keyword: string) => {
    setKeywords(keywords.filter(k => k !== keyword))
  }

  const handleGenerate = async () => {
    if (keywords.length === 0) return
    
    // Get current user
    const user = AuthService.getCurrentUser()
    if (!user) {
      console.error('[PodcastOverlay] No user logged in')
      return
    }
    
    setIsGenerating(true)
    setGeneratedScript('')
    setAudioUrl(null)
    // Clean up real-time audio if it exists
    if (realtimeAudioRef.current) {
      realtimeAudioRef.current.pause()
      realtimeAudioRef.current.src = ''
      realtimeAudioRef.current = null
    }
    setWorkflowStages([])
    setTaskId(null)
    
    // Call the API to generate podcast
    const result = await generatePodcast(user.user_id, keywords)
    
    if (result.status === 'success' && result.task_id) {
      console.log('[PodcastOverlay] Task created successfully:', result.task_id)
      console.log('[PodcastOverlay] Assigned to agent:', (result as any).agent_id)
      setTaskId(result.task_id)
      
      // Initialize the first stage as processing
      setWorkflowStages([
        {
          id: 'search',
          name: '搜索新闻',
          icon: Search,
          status: 'processing',
          progress: 25,
          detail: '正在搜索相关新闻...'
        },
        {
          id: 'tone',
          name: '语气处理',
          icon: Sparkles,
          status: 'pending',
          progress: 0,
          detail: '等待中'
        },
        {
          id: 'merge',
          name: '内容合并',
          icon: Merge,
          status: 'pending',
          progress: 0,
          detail: '等待中'
        },
        {
          id: 'tts',
          name: '音频生成',
          icon: Volume2,
          status: 'pending',
          progress: 0,
          detail: '等待中'
        }
      ])
      
      // WebSocket events will update the progress
      console.log('[PodcastOverlay] Waiting for WebSocket progress updates...')
    } else {
      console.error('[PodcastOverlay] Failed to create task:', result.error)
      setIsGenerating(false)
      // You could show an error message to the user here
    }
  }

  const formatTime = (seconds: number) => {
    const mins = Math.floor(seconds / 60)
    const secs = Math.floor(seconds % 60)
    return `${mins}:${secs.toString().padStart(2, '0')}`
  }
  
  // Handle real-time audio playback
  const handleRealtimeAudioPlay = () => {
    if (!audioUrl) return
    
    if (!realtimeAudioRef.current) {
      // Create audio element for real-time playback
      const audio = new Audio(audioUrl)
      realtimeAudioRef.current = audio
      
      // Set up event listeners
      audio.onplay = () => {
        setIsPlaying(true)
      }
      
      audio.onpause = () => {
        setIsPlaying(false)
      }
      
      audio.ontimeupdate = () => {
        setCurrentTime(audio.currentTime)
      }
      
      audio.ondurationchange = () => {
        setDuration(audio.duration)
      }
      
      audio.onended = () => {
        setIsPlaying(false)
        setCurrentTime(0)
      }
      
      audio.onerror = (e) => {
        console.error('[PodcastOverlay] Real-time audio error:', e)
        setIsPlaying(false)
      }
    }
    
    // Toggle play/pause
    if (realtimeAudioRef.current.paused) {
      realtimeAudioRef.current.play().catch(err => {
        console.error('[PodcastOverlay] Failed to play real-time audio:', err)
      })
    } else {
      realtimeAudioRef.current.pause()
    }
  }
  
  // Load full content for a specific podcast
  const loadPodcastContent = async (executionId: string) => {
    const user = AuthService.getCurrentUser()
    if (!user) return
    
    setIsLoadingContent(true)
    setSelectedPodcastContent(null)
    
    const result = await fetchPodcastDetail(user.user_id, executionId)
    
    if (result.success && result.data) {
      console.log('[PodcastOverlay] Loaded podcast content for:', executionId)
      console.log('[PodcastOverlay] Audio upload info:', result.data.audio_upload)
      setSelectedPodcastContent(result.data.final_content || null)
      
      // Update the podcast in the list with audio_upload info
      setRecentPodcasts(prev => prev.map(p => 
        p.execution_id === executionId 
          ? { ...p, audio_upload: result.data?.audio_upload, final_content: result.data?.final_content }
          : p
      ))
    } else {
      console.error('[PodcastOverlay] Failed to load podcast content:', result.error)
    }
    
    setIsLoadingContent(false)
  }
  
  // Handle podcast selection
  const handlePodcastSelect = (index: number) => {
    setSelectedPodcastIndex(index)
    if (recentPodcasts[index]) {
      loadPodcastContent(recentPodcasts[index].execution_id)
    }
  }
  
  // Initialize audio element
  const initAudio = (objectId: string, executionId: string): HTMLAudioElement => {
    // Clean up previous audio
    if (audioRef.current) {
      console.log('[PodcastOverlay] Cleaning up previous audio')
      audioRef.current.pause()
      audioRef.current.src = ''
      // Remove all event listeners
      audioRef.current.onloadstart = null
      audioRef.current.oncanplay = null
      audioRef.current.onplay = null
      audioRef.current.onpause = null
      audioRef.current.ontimeupdate = null
      audioRef.current.ondurationchange = null
      audioRef.current.onended = null
      audioRef.current.onerror = null
    }
    
    // Create new audio element - use broker proxy endpoint with token
    const token = AuthService.getAccessToken()
    const audioUrl = API_CONFIG.PODCAST.AUDIO(objectId, token || undefined)
    console.log('[PodcastOverlay] Creating new audio element with URL:', audioUrl)
    const audio = new Audio(audioUrl)
    
    // Set up event listeners
    audio.onloadstart = () => {
      console.log('[PodcastOverlay] Audio loading started')
      setAudioLoading(true)
    }
    
    audio.oncanplay = () => {
      console.log('[PodcastOverlay] Audio can play')
      setAudioLoading(false)
    }
    
    audio.onplay = () => {
      console.log('[PodcastOverlay] Audio playing')
      setIsAudioPlaying(true)
    }
    
    audio.onpause = () => {
      console.log('[PodcastOverlay] Audio paused')
      setIsAudioPlaying(false)
    }
    
    audio.ontimeupdate = () => {
      setAudioCurrentTime(audio.currentTime)
    }
    
    audio.ondurationchange = () => {
      console.log('[PodcastOverlay] Audio duration:', audio.duration)
      setAudioDuration(audio.duration)
    }
    
    audio.onended = () => {
      console.log('[PodcastOverlay] Audio ended')
      setIsAudioPlaying(false)
      setPlayingPodcastId(null)
      setAudioCurrentTime(0)
    }
    
    audio.onerror = (e) => {
      console.error('[PodcastOverlay] Audio error event:', e)
      console.error('[PodcastOverlay] Audio src:', audio.src)
      console.error('[PodcastOverlay] Audio network state:', audio.networkState)
      console.error('[PodcastOverlay] Audio error code:', audio.error?.code)
      console.error('[PodcastOverlay] Audio error message:', audio.error?.message)
      setAudioLoading(false)
      setIsAudioPlaying(false)
    }
    
    audioRef.current = audio
    setPlayingPodcastId(executionId)
    return audio
  }
  
  // Play podcast audio
  const playPodcast = async (podcast: any) => {
    const objectId = podcast.audio_upload?.object_id
    if (!objectId) {
      console.error('[PodcastOverlay] No audio available for this podcast')
      return
    }
    
    console.log('[PodcastOverlay] Playing podcast:', podcast.execution_id, 'object_id:', objectId)
    console.log('[PodcastOverlay] Audio URL:', API_CONFIG.PODCAST.AUDIO(objectId))
    
    const audio = initAudio(objectId, podcast.execution_id)
    
    // Add more detailed error handling
    audio.addEventListener('loadedmetadata', () => {
      console.log('[PodcastOverlay] Audio metadata loaded, duration:', audio.duration)
    })
    
    audio.addEventListener('canplaythrough', () => {
      console.log('[PodcastOverlay] Audio can play through')
    })
    
    try {
      // Preload the audio
      audio.load()
      console.log('[PodcastOverlay] Audio load() called')
      
      // Wait a bit before playing
      await new Promise(resolve => setTimeout(resolve, 100))
      
      const playPromise = audio.play()
      console.log('[PodcastOverlay] Audio play() called')
      
      await playPromise
      console.log('[PodcastOverlay] Audio playing successfully')
    } catch (error) {
      console.error('[PodcastOverlay] Failed to play audio:', error)
      setAudioLoading(false)
      setIsAudioPlaying(false)
    }
  }
  
  // Toggle play/pause
  const toggleAudioPlayPause = () => {
    console.log('[PodcastOverlay] Toggle play/pause, audioElement:', !!audioRef.current, 'isPlaying:', isAudioPlaying)
    if (audioRef.current) {
      if (isAudioPlaying) {
        console.log('[PodcastOverlay] Pausing audio')
        audioRef.current.pause()
      } else {
        console.log('[PodcastOverlay] Playing audio')
        audioRef.current.play().catch(err => {
          console.error('[PodcastOverlay] Play error:', err)
        })
      }
    } else {
      console.error('[PodcastOverlay] No audio element to toggle')
    }
  }
  
  // Seek to specific time
  const seekAudio = (time: number) => {
    if (audioRef.current && !isNaN(time)) {
      audioRef.current.currentTime = time
    }
  }

  if (!isOpen) return null

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center">
      {/* Backdrop */}
      <div 
        className="absolute inset-0 bg-black/60 backdrop-blur-sm"
        onClick={handleClose}
      />
      
      {/* Main Container - Larger but not fullscreen */}
      <div className="relative w-[90vw] max-w-7xl h-[90vh] bg-background rounded-2xl shadow-2xl overflow-hidden flex">
        
        {/* Left Panel - Input & Controls */}
        <div className="w-2/5 border-r p-8 flex flex-col">
          <div className="flex items-center justify-between mb-6">
            <h2 className="text-2xl font-bold flex items-center gap-2">
              <Mic className="h-6 w-6 text-primary" />
              AI 播客生成
            </h2>
            <Button
              variant="ghost"
              size="icon"
              onClick={handleClose}
              className="h-8 w-8"
            >
              <X className="h-4 w-4" />
            </Button>
          </div>
          
          {/* Keywords Input Section */}
          <div className="space-y-4 flex-1">
            <div>
              <label className="text-sm font-medium text-muted-foreground">
                输入关键词
              </label>
              <div className="flex gap-2 mt-2">
                <input
                  type="text"
                  value={inputValue}
                  onChange={(e) => setInputValue(e.target.value)}
                  onKeyPress={(e) => e.key === 'Enter' && handleAddKeyword()}
                  placeholder={
                    placeholderKeyword 
                      ? `单个词语为一组效果更好哦：${placeholderKeyword}` 
                      : "单个词语为一组效果更好哦：人工智能"
                  }
                  className="flex-1 px-3 py-2 bg-secondary/50 border border-border rounded-lg focus:outline-none focus:ring-2 focus:ring-primary/50"
                />
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={handleAddKeyword}
                >
                  添加
                </Button>
              </div>
            </div>
            
            {/* Keywords Tags */}
            <div className="flex flex-wrap gap-2">
              {keywords.map((keyword) => (
                <div
                  key={keyword}
                  className="px-3 py-1.5 bg-primary/10 text-primary rounded-full text-sm flex items-center gap-2 group hover:bg-primary/20 transition-colors"
                >
                  <span>{keyword}</span>
                  <button
                    onClick={() => handleRemoveKeyword(keyword)}
                    className="opacity-60 hover:opacity-100 transition-opacity"
                  >
                    <X className="h-3 w-3" />
                  </button>
                </div>
              ))}
            </div>
            
            {/* Suggestions */}
            <div className="pt-4 border-t">
              <p className="text-xs text-muted-foreground mb-2">
                推荐关键词 {isLoadingKeywords && <Loader2 className="h-3 w-3 inline-block ml-1 animate-spin" />}
              </p>
              <div className="flex flex-wrap gap-1.5">
                {suggestedKeywords.map((suggestion) => (
                  <button
                    key={suggestion}
                    onClick={() => !keywords.includes(suggestion) && setKeywords([...keywords, suggestion])}
                    className="px-2 py-1 text-xs bg-secondary hover:bg-secondary/80 rounded-md transition-colors"
                    disabled={keywords.includes(suggestion)}
                  >
                    {suggestion}
                  </button>
                ))}
              </div>
            </div>
          </div>
          
          {/* Generate Button */}
          <Button
            className="w-full mt-6"
            size="lg"
            onClick={handleGenerate}
            disabled={keywords.length === 0 || isGenerating}
          >
            {isGenerating ? (
              <>
                <Loader2 className="h-4 w-4 mr-2 animate-spin" />
                生成中...
              </>
            ) : (
              <>
                <Sparkles className="h-4 w-4 mr-2" />
                生成播客
              </>
            )}
          </Button>
        </div>
        
        {/* Right Panel - Results */}
        <div className="flex-1 p-8 flex flex-col overflow-hidden">
          {/* Tab Switcher */}
          <div className="flex items-center gap-2 mb-6 border-b">
            <button
              onClick={() => setActiveTab('generate')}
              className={cn(
                "px-4 py-2 text-sm font-medium transition-colors relative",
                activeTab === 'generate'
                  ? "text-primary"
                  : "text-muted-foreground hover:text-foreground"
              )}
            >
              实时生成
              {activeTab === 'generate' && (
                <div className="absolute bottom-0 left-0 right-0 h-0.5 bg-primary" />
              )}
            </button>
            <button
              onClick={() => setActiveTab('history')}
              className={cn(
                "px-4 py-2 text-sm font-medium transition-colors relative",
                activeTab === 'history'
                  ? "text-primary"
                  : "text-muted-foreground hover:text-foreground"
              )}
            >
              历史播客 {recentPodcasts.length > 0 && `(${recentPodcasts.length})`}
              {activeTab === 'history' && (
                <div className="absolute bottom-0 left-0 right-0 h-0.5 bg-primary" />
              )}
            </button>
          </div>
          
          {/* Tab Content */}
          <div className="flex-1 flex flex-col min-h-0">
            {activeTab === 'generate' ? (
              // Generate Tab Content
              <>
              {/* Workflow Status Bar */}
              {isGenerating && workflowStages.length > 0 && (
            <div className="mb-6 px-4 py-3 bg-primary/5 rounded-lg border border-primary/20">
              <div className="flex items-center gap-3">
                <Loader2 className="h-4 w-4 animate-spin text-primary" />
                <div className="flex-1">
                  <p className="text-sm font-medium text-primary">
                    {workflowStages.find(s => s.status === 'processing')?.id === 'search' && 'Makoto 正在搜索...'}
                    {workflowStages.find(s => s.status === 'processing')?.id === 'tone' && 'Makoto 正在学习...'}
                    {workflowStages.find(s => s.status === 'processing')?.id === 'merge' && 'Makoto 正在整理...'}
                    {workflowStages.find(s => s.status === 'processing')?.id === 'tts' && 'Makoto 正在朗读...'}
                  </p>
                  <p className="text-xs text-muted-foreground mt-0.5">
                    {workflowStages.find(s => s.status === 'processing')?.detail}
                    {taskId && ` • Task ID: ${taskId}`}
                  </p>
                </div>
                {/* Mini progress indicators */}
                <div className="flex gap-1">
                  {workflowStages.map((stage) => (
                    <div
                      key={stage.id}
                      className={cn(
                        "w-2 h-2 rounded-full transition-all",
                        stage.status === 'completed' && "bg-green-500",
                        stage.status === 'processing' && "bg-primary animate-pulse",
                        stage.status === 'pending' && "bg-muted"
                      )}
                      title={stage.name}
                    />
                  ))}
                </div>
              </div>
            </div>
          )}
          
          {generatedScript ? (
            <>
              {/* Audio Player */}
              {audioUrl && (
                <div className="bg-primary/5 rounded-lg p-4 mb-4">
                  <div className="flex items-center justify-between mb-3">
                    <div className="flex items-center gap-3">
                      <Button
                        variant="ghost"
                        size="icon"
                        onClick={handleRealtimeAudioPlay}
                        className="h-10 w-10 rounded-full bg-primary text-primary-foreground hover:bg-primary/90"
                      >
                        {isPlaying ? (
                          <Pause className="h-4 w-4" />
                        ) : (
                          <Play className="h-4 w-4 ml-0.5" />
                        )}
                      </Button>
                      <div>
                        <p className="text-sm font-medium">AI 生成播客</p>
                        <p className="text-xs text-muted-foreground">
                          {formatTime(currentTime)} / {formatTime(duration)}
                        </p>
                      </div>
                    </div>
                    <Button
                      variant="ghost"
                      size="icon"
                      className="h-8 w-8"
                    >
                      <Download className="h-4 w-4" />
                    </Button>
                  </div>
                  
                  {/* Progress Bar */}
                  <div className="h-1 bg-secondary rounded-full overflow-hidden">
                    <div
                      className="h-full bg-primary transition-all duration-300"
                      style={{ width: `${(currentTime / duration) * 100}%` }}
                    />
                  </div>
                </div>
              )}
              
              {/* Script Display */}
              <div className="flex-1 bg-secondary/30 rounded-lg p-4 overflow-y-auto min-h-0 scrollbar-hide">
                <h4 className="text-sm font-medium mb-3 text-muted-foreground">播报脚本</h4>
                <div className="prose prose-sm max-w-none dark:prose-invert">
                  <pre className="whitespace-pre-wrap font-sans text-sm leading-relaxed">
                    {generatedScript}
                  </pre>
                </div>
              </div>
              
              {/* Action Buttons */}
              <div className="flex gap-2 mt-4">
                <Button variant="secondary" className="flex-1">
                  复制脚本
                </Button>
                <Button variant="secondary" className="flex-1">
                  下载音频
                </Button>
                <Button onClick={handleGenerate} className="flex-1">
                  重新生成
                </Button>
              </div>
            </>
          ) : (
                <div className="flex-1 flex items-center justify-center text-muted-foreground">
                  <div className="text-center">
                    <TrendingUp className="h-12 w-12 mx-auto mb-3 opacity-30" />
                    <p className="text-sm">生成的播客内容将在这里显示</p>
                  </div>
                </div>
                )}
              </>
            ) : (
            // History Tab Content
            <div className="flex-1 flex flex-col min-h-0">
              {isLoadingHistory ? (
                <div className="flex-1 flex items-center justify-center">
                  <Loader2 className="h-8 w-8 animate-spin text-muted-foreground" />
                </div>
              ) : recentPodcasts.length === 0 ? (
                <div className="flex-1 flex items-center justify-center text-muted-foreground">
                  <div className="text-center">
                    <Hash className="h-12 w-12 mx-auto mb-3 opacity-30" />
                    <p className="text-sm">暂无历史播客</p>
                  </div>
                </div>
              ) : (
                <>
                  {/* Podcast Cards */}
                  <div className="podcast-cards-container flex gap-3 mb-4 overflow-x-auto pb-2 scrollbar-hide flex-shrink-0" style={{ minHeight: '120px' }}>
                    {recentPodcasts.map((podcast, index) => {
                      const createdDate = new Date(podcast.created_at)
                      const dateStr = createdDate.toLocaleDateString('zh-CN', { 
                        month: 'short', 
                        day: 'numeric',
                        hour: '2-digit',
                        minute: '2-digit'
                      })
                      
                      // Get preview text from summary or keywords
                      let previewText = ''
                      if (podcast.keywords && podcast.keywords.length > 0) {
                        previewText = podcast.keywords.slice(0, 2).join('、')
                        if (podcast.keywords.length > 2) previewText += '...'
                      } else if (podcast.summary) {
                        // Extract first 20 characters from summary as preview
                        previewText = podcast.summary.substring(0, 20) + '...'
                      } else {
                        previewText = '播客 #' + (index + 1)
                      }
                      
                      return (
                        <button
                          key={podcast.execution_id}
                          onClick={() => handlePodcastSelect(index)}
                          className={cn(
                            "flex-shrink-0 p-3 rounded-lg border transition-all min-w-[160px] relative",
                            selectedPodcastIndex === index
                              ? "bg-primary/10 border-primary shadow-sm"
                              : "bg-secondary/50 border-border hover:bg-secondary/80"
                          )}
                        >
                          {/* Playing indicator */}
                          {playingPodcastId === podcast.execution_id && isAudioPlaying && (
                            <div className="absolute top-2 right-2">
                              <Volume2 className="h-3 w-3 text-primary animate-pulse" />
                            </div>
                          )}
                          
                          <div className="text-left">
                            <div className="flex items-center gap-1 mb-1">
                              <Hash className="h-3 w-3 text-muted-foreground" />
                              <span className="text-xs font-mono text-muted-foreground">
                                {index + 1}
                              </span>
                            </div>
                            <div className="text-xs font-medium mb-1 line-clamp-2 h-8">
                              {previewText}
                            </div>
                            <div className="flex items-center gap-1 text-xs text-muted-foreground">
                              <Calendar className="h-3 w-3" />
                              {dateStr}
                            </div>
                          </div>
                        </button>
                      )
                    })}
                  </div>
                  
                  {/* Selected Podcast Content */}
                  {selectedPodcastIndex !== null && recentPodcasts[selectedPodcastIndex] && (
                    <div className="flex-1 bg-secondary/30 rounded-lg p-4 overflow-y-auto min-h-0 scrollbar-hide">
                      <div className="mb-3">
                        <h4 className="text-sm font-medium mb-1">播客内容</h4>
                        {recentPodcasts[selectedPodcastIndex].keywords && recentPodcasts[selectedPodcastIndex].keywords.length > 0 && (
                          <p className="text-xs text-muted-foreground">
                            关键词：{recentPodcasts[selectedPodcastIndex].keywords.join('、')}
                          </p>
                        )}
                      </div>
                      
                      {/* Audio Player */}
                      {recentPodcasts[selectedPodcastIndex].audio_upload && (
                        <div className="bg-gradient-to-r from-primary/10 to-primary/5 rounded-lg p-4 mb-4">
                          <div className="flex items-center gap-4">
                            {/* Play/Pause Button */}
                            <Button
                              variant="ghost"
                              size="icon"
                              onClick={() => {
                                const currentPodcast = recentPodcasts[selectedPodcastIndex]
                                if (playingPodcastId === currentPodcast.execution_id && audioRef.current) {
                                  toggleAudioPlayPause()
                                } else {
                                  playPodcast(currentPodcast)
                                }
                              }}
                              disabled={audioLoading}
                              className="h-12 w-12 rounded-full bg-primary text-primary-foreground hover:bg-primary/90 transition-all"
                            >
                              {audioLoading ? (
                                <Loader2 className="h-5 w-5 animate-spin" />
                              ) : isAudioPlaying && playingPodcastId === recentPodcasts[selectedPodcastIndex].execution_id ? (
                                <Pause className="h-5 w-5" />
                              ) : (
                                <Play className="h-5 w-5 ml-0.5" />
                              )}
                            </Button>
                            
                            {/* Progress and Time */}
                            <div className="flex-1">
                              <div className="flex items-center justify-between mb-2">
                                <span className="text-sm font-medium">播客音频</span>
                                <span className="text-xs text-muted-foreground">
                                  {formatTime(playingPodcastId === recentPodcasts[selectedPodcastIndex].execution_id ? audioCurrentTime : 0)} / {formatTime(playingPodcastId === recentPodcasts[selectedPodcastIndex].execution_id ? audioDuration : 0)}
                                </span>
                              </div>
                              
                              {/* Progress Bar */}
                              <div 
                                className="h-2 bg-secondary rounded-full cursor-pointer relative group"
                                onClick={(e) => {
                                  if (!audioRef.current || !audioDuration || playingPodcastId !== recentPodcasts[selectedPodcastIndex].execution_id) return
                                  const rect = e.currentTarget.getBoundingClientRect()
                                  const percentage = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width))
                                  seekAudio(audioDuration * percentage)
                                }}
                              >
                                <div 
                                  className="h-full bg-primary rounded-full transition-all"
                                  style={{ 
                                    width: playingPodcastId === recentPodcasts[selectedPodcastIndex].execution_id 
                                      ? `${(audioCurrentTime / (audioDuration || 1)) * 100}%` 
                                      : '0%' 
                                  }}
                                />
                                {/* Hover effect */}
                                <div className="absolute inset-0 rounded-full bg-primary/10 opacity-0 group-hover:opacity-100 transition-opacity" />
                              </div>
                            </div>
                            
                            {/* Volume Icon (decorative) */}
                            <div className="flex items-center gap-2">
                              <Volume2 className="h-4 w-4 text-muted-foreground" />
                            </div>
                          </div>
                          
                          {/* Audio Status */}
                          {playingPodcastId === recentPodcasts[selectedPodcastIndex].execution_id && (
                            <div className="mt-2 text-xs text-muted-foreground text-center">
                              {audioLoading ? '正在加载音频...' : isAudioPlaying ? '正在播放' : '已暂停'}
                            </div>
                          )}
                        </div>
                      )}
                      {isLoadingContent ? (
                        <div className="flex items-center justify-center py-8">
                          <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
                          <span className="ml-2 text-sm text-muted-foreground">加载完整内容中...</span>
                        </div>
                      ) : (
                        <div className="prose prose-sm max-w-none dark:prose-invert">
                          <pre className="whitespace-pre-wrap font-sans text-sm leading-relaxed">
                            {selectedPodcastContent || 
                             recentPodcasts[selectedPodcastIndex].final_content || 
                             recentPodcasts[selectedPodcastIndex].summary || 
                             '内容加载中...'}
                          </pre>
                        </div>
                      )}
                    </div>
                  )}
                </>
              )}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}
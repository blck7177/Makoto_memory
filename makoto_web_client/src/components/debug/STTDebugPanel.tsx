// import React from 'react'
import { Activity, AlertCircle, CheckCircle, Volume2 } from 'lucide-react'
import type { STTChunk } from '../../lib/audio/STTManager'

export interface STTDebugInfo {
  isListening: boolean
  isRecognizing: boolean
  recognitionStartTime: Date | null
  lastSpeechTime: Date | null
  silenceTimer: boolean
  currentTranscript: string
  interimTranscript: string
  chunks: STTChunk[]
  errors: Array<{ time: Date; error: string }>
  stats: {
    totalChunks: number
    totalDuration: number
    averageChunkDuration: number
    longestSilence: number
  }
  audio: {
    decibel: number
    isActive: boolean
    visualLevel: number
  }
  logs: Array<{ time: Date; message: string; type: 'info' | 'warn' | 'error' }>
}

interface STTDebugPanelProps {
  debugInfo: STTDebugInfo
  className?: string
}

export function STTDebugPanel({ debugInfo, className = '' }: STTDebugPanelProps) {
  const formatTime = (date: Date | null) => {
    if (!date) return '--:--:--'
    return date.toLocaleTimeString('zh-CN')
  }

  const formatDuration = (ms: number) => {
    if (ms < 1000) return `${ms}ms`
    return `${(ms / 1000).toFixed(1)}s`
  }

  const getListeningDuration = () => {
    if (!debugInfo.recognitionStartTime) return '0s'
    const duration = Date.now() - debugInfo.recognitionStartTime.getTime()
    return formatDuration(duration)
  }

  const getSilenceDuration = () => {
    if (!debugInfo.lastSpeechTime) return '0s'
    const duration = Date.now() - debugInfo.lastSpeechTime.getTime()
    return formatDuration(duration)
  }

  return (
    <div className={`bg-black/90 backdrop-blur rounded-lg p-4 text-white text-xs space-y-3 ${className}`}>
      <div className="text-sm font-bold text-yellow-400 mb-2">🔍 STT Debug Panel</div>
      
      {/* 主要状态 */}
      <div className="grid grid-cols-2 gap-2">
        <div className="flex items-center space-x-2">
          <div className={`w-2 h-2 rounded-full ${debugInfo.isListening ? 'bg-green-500 animate-pulse' : 'bg-red-500'}`} />
          <span>监听状态:</span>
          <span className={debugInfo.isListening ? 'text-green-400' : 'text-red-400'}>
            {debugInfo.isListening ? '监听中' : '已停止'}
          </span>
        </div>
        
        <div className="flex items-center space-x-2">
          <Activity className={`h-3 w-3 ${debugInfo.isRecognizing ? 'text-blue-400 animate-pulse' : 'text-gray-400'}`} />
          <span>识别状态:</span>
          <span className={debugInfo.isRecognizing ? 'text-blue-400' : 'text-gray-400'}>
            {debugInfo.isRecognizing ? '识别中' : '空闲'}
          </span>
        </div>
      </div>
      
      {/* 音频监测 */}
      <div className="border-t border-gray-700 pt-2">
        <div className="flex items-center justify-between mb-1">
          <div className="flex items-center space-x-2">
            <Volume2 className={`h-3 w-3 ${debugInfo.audio.isActive ? 'text-green-400' : 'text-gray-400'}`} />
            <span className="text-gray-400">音频输入:</span>
          </div>
          <span className={`text-xs ${debugInfo.audio.isActive ? 'text-green-400' : 'text-gray-400'}`}>
            {debugInfo.audio.decibel.toFixed(1)} dB
          </span>
        </div>
        <div className="w-full h-2 bg-gray-800 rounded-full overflow-hidden">
          <div 
            className={`h-full transition-all duration-100 ${
              debugInfo.audio.isActive ? 'bg-green-500' : 'bg-gray-600'
            }`}
            style={{ width: `${debugInfo.audio.visualLevel}%` }}
          />
        </div>
        <div className="text-[10px] text-gray-500 mt-1">
          {debugInfo.audio.isActive ? '🎤 检测到语音活动' : '🔇 静音中'}
        </div>
      </div>

      {/* 时间信息 */}
      <div className="border-t border-gray-700 pt-2 space-y-1">
        <div className="flex justify-between">
          <span className="text-gray-400">开始时间:</span>
          <span>{formatTime(debugInfo.recognitionStartTime)}</span>
        </div>
        <div className="flex justify-between">
          <span className="text-gray-400">监听时长:</span>
          <span className="text-cyan-400">{getListeningDuration()}</span>
        </div>
        <div className="flex justify-between">
          <span className="text-gray-400">最后语音:</span>
          <span>{formatTime(debugInfo.lastSpeechTime)}</span>
        </div>
        <div className="flex justify-between">
          <span className="text-gray-400">静音时长:</span>
          <span className={`${parseFloat(getSilenceDuration()) > 1500 ? 'text-orange-400' : 'text-green-400'}`}>
            {getSilenceDuration()}
          </span>
        </div>
        <div className="flex justify-between">
          <span className="text-gray-400">静音计时器:</span>
          <span className={debugInfo.silenceTimer ? 'text-yellow-400' : 'text-gray-500'}>
            {debugInfo.silenceTimer ? '计时中' : '未激活'}
          </span>
        </div>
      </div>

      {/* 当前识别内容 */}
      <div className="border-t border-gray-700 pt-2">
        <div className="text-gray-400 mb-1">当前识别内容:</div>
        {debugInfo.currentTranscript || debugInfo.interimTranscript ? (
          <div className="bg-gray-800/50 rounded p-2">
            <span className="text-white">{debugInfo.currentTranscript}</span>
            <span className="text-gray-500 italic">{debugInfo.interimTranscript}</span>
          </div>
        ) : (
          <div className="text-gray-500">（无内容）</div>
        )}
      </div>

      {/* Chunks 列表 */}
      <div className="border-t border-gray-700 pt-2">
        <div className="flex items-center justify-between mb-2">
          <span className="text-gray-400">语音块 (Chunks):</span>
          <span className="text-cyan-400">{debugInfo.chunks.length}</span>
        </div>
        <div className="max-h-32 overflow-y-auto space-y-1">
          {debugInfo.chunks.length > 0 ? (
            debugInfo.chunks.map((chunk, index) => (
              <div key={chunk.id} className="bg-gray-800/50 rounded p-2 border-l-2 border-blue-500">
                <div className="flex justify-between items-start mb-1">
                  <span className="text-gray-400">#{index + 1}</span>
                  <span className="text-gray-500 text-[10px]">{formatTime(chunk.timestamp)}</span>
                </div>
                <div className="text-white text-[11px] break-all">{chunk.text}</div>
                <div className="flex justify-between mt-1">
                  <span className="text-gray-500 text-[10px]">时长: {formatDuration(chunk.duration)}</span>
                  {chunk.isFinal && <CheckCircle className="h-3 w-3 text-green-400" />}
                </div>
              </div>
            ))
          ) : (
            <div className="text-gray-500">（无语音块）</div>
          )}
        </div>
      </div>

      {/* 统计信息 */}
      <div className="border-t border-gray-700 pt-2">
        <div className="text-gray-400 mb-1">统计信息:</div>
        <div className="grid grid-cols-2 gap-2 text-[10px]">
          <div className="flex justify-between">
            <span className="text-gray-500">总块数:</span>
            <span>{debugInfo.stats.totalChunks}</span>
          </div>
          <div className="flex justify-between">
            <span className="text-gray-500">总时长:</span>
            <span>{formatDuration(debugInfo.stats.totalDuration)}</span>
          </div>
          <div className="flex justify-between">
            <span className="text-gray-500">平均时长:</span>
            <span>{formatDuration(debugInfo.stats.averageChunkDuration)}</span>
          </div>
          <div className="flex justify-between">
            <span className="text-gray-500">最长静音:</span>
            <span>{formatDuration(debugInfo.stats.longestSilence)}</span>
          </div>
        </div>
      </div>

      {/* 错误信息 */}
      {debugInfo.errors.length > 0 && (
        <div className="border-t border-gray-700 pt-2">
          <div className="flex items-center text-red-400 mb-1">
            <AlertCircle className="h-3 w-3 mr-1" />
            <span>错误 ({debugInfo.errors.length})</span>
          </div>
          <div className="max-h-20 overflow-y-auto space-y-1">
            {debugInfo.errors.slice(-3).map((err, index) => (
              <div key={index} className="bg-red-900/20 rounded p-1 text-[10px]">
                <span className="text-gray-500">{formatTime(err.time)}</span>
                <span className="text-red-300 ml-2">{err.error}</span>
              </div>
            ))}
          </div>
        </div>
      )}
      
      {/* 系统日志 */}
      <div className="border-t border-gray-700 pt-2">
        <div className="flex items-center justify-between mb-1">
          <span className="text-gray-400 text-xs">系统日志</span>
          <span className="text-gray-500 text-[10px]">{debugInfo.logs.length} 条</span>
        </div>
        <div className="max-h-24 overflow-y-auto space-y-0.5 bg-gray-900/50 rounded p-1">
          {debugInfo.logs.slice(-10).map((log, index) => (
            <div key={index} className="text-[10px] font-mono">
              <span className="text-gray-600">{formatTime(log.time).split(' ')[1]}</span>
              <span className={`ml-1 ${
                log.type === 'error' ? 'text-red-400' : 
                log.type === 'warn' ? 'text-yellow-400' : 
                'text-gray-400'
              }`}>
                {log.message}
              </span>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}
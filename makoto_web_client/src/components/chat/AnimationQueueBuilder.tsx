import React, { useState, useEffect, useRef } from 'react'
import { Button } from '../ui/Button'
import { AnimationSequencer } from '../../lib/vrmRenderer/AnimationSequencer'
import type { AnimationController } from '../../lib/vrmRenderer/AnimationController'
import type {
  SegmentConfig,
  AnimationSequence,
  PlaybackState
} from '../../lib/vrmRenderer/types/sequenceTypes'
import { Play, Square, Plus, Trash2, RotateCcw, Copy } from 'lucide-react'

interface AnimationQueueBuilderProps {
  animationController: AnimationController | null
  availableAnimations: string[]
}

// Simple queue item
interface QueueItem {
  animation: string
  duration: number  // Natural duration in ms
}

export function AnimationQueueBuilder({
  animationController,
  availableAnimations
}: AnimationQueueBuilderProps) {
  // Queue state
  const [queue, setQueue] = useState<QueueItem[]>([])
  const [selectedAnimation, setSelectedAnimation] = useState<string>('')

  // Global settings
  const [fadeDuration, setFadeDuration] = useState<number>(400)
  const [transitionType, setTransitionType] = useState<'separate'>('separate')

  // Animation metadata
  const [animationDurations, setAnimationDurations] = useState<Record<string, number>>({})

  // Playback state
  const [playbackState, setPlaybackState] = useState<PlaybackState | null>(null)
  const [isPlaying, setIsPlaying] = useState(false)

  // Sequencer
  const sequencerRef = useRef<AnimationSequencer | null>(null)
  const updateIntervalRef = useRef<number | null>(null)

  // Fetch animation durations
  useEffect(() => {
    if (!animationController) return

    const controller = animationController as any
    const vrmaLoader = controller.vrmaUniversalLoader

    if (vrmaLoader) {
      const durations: Record<string, number> = {}

      availableAnimations.forEach(animName => {
        const info = vrmaLoader.getAnimationInfo(animName)
        if (info) {
          durations[animName] = Math.round(info.duration * 1000)
        }
      })

      setAnimationDurations(durations)

      // Set default selection
      if (availableAnimations.length > 0 && !selectedAnimation) {
        setSelectedAnimation(availableAnimations[0])
      }
    }
  }, [animationController, availableAnimations, selectedAnimation])

  // Initialize sequencer
  useEffect(() => {
    const sequencer = new AnimationSequencer({
      onSegmentStart: (_index, segment) => {
        console.log('[QueueBuilder] Segment started:', segment.animation)
      },
      onSegmentEnd: (_index, segment) => {
        console.log('[QueueBuilder] Segment ended:', segment.animation)
      },
      onSequenceComplete: () => {
        console.log('[QueueBuilder] Sequence complete')
        setIsPlaying(false)
      }
    })

    if (animationController) {
      sequencer.setAnimationController(animationController)
    }

    sequencerRef.current = sequencer

    return () => {
      sequencer.dispose()
      if (updateIntervalRef.current !== null) {
        clearInterval(updateIntervalRef.current)
      }
    }
  }, [animationController])

  // Update playback state
  useEffect(() => {
    if (updateIntervalRef.current !== null) {
      clearInterval(updateIntervalRef.current)
    }

    updateIntervalRef.current = window.setInterval(() => {
      if (sequencerRef.current) {
        const state = sequencerRef.current.getPlaybackState()
        setPlaybackState(state)
      }
    }, 50)

    return () => {
      if (updateIntervalRef.current !== null) {
        clearInterval(updateIntervalRef.current)
      }
    }
  }, [])

  // Add animation to queue
  const addToQueue = () => {
    if (!selectedAnimation) return

    const duration = animationDurations[selectedAnimation]
    if (!duration) return

    setQueue([...queue, {
      animation: selectedAnimation,
      duration
    }])
  }

  // Remove from queue
  const removeFromQueue = (index: number) => {
    setQueue(queue.filter((_, i) => i !== index))
  }

  // Clear queue
  const clearQueue = () => {
    setQueue([])
  }

  // Build full sequence (with rest at start and end)
  const buildSequence = (): AnimationSequence => {
    const segments: SegmentConfig[] = []

    // Start with rest
    segments.push({
      animation: 'rest',
      duration: 2000,  // 2 seconds rest at start
      timeScale: 1.0,
      transition: { type: 'cut' }  // No fade in for first
    })

    // Add queue items
    queue.forEach((item) => {
      segments.push({
        animation: item.animation,
        duration: item.duration,
        timeScale: 1.0,
        transition: {
          type: transitionType,
          fadeInDuration: fadeDuration,
          fadeOutDuration: fadeDuration
        }
      })
    })

    // End with rest (loop) - full bidirectional fade
    segments.push({
      animation: 'rest',
      duration: 0,  // Loop forever
      timeScale: 1.0,
      transition: {
        type: transitionType,
        fadeInDuration: fadeDuration,    // Rest fades in
        fadeOutDuration: fadeDuration    // Last animation fades out
      }
    })

    const totalDuration = segments.reduce((sum, seg) => {
      return seg.duration > 0 ? sum + seg.duration : sum
    }, 0)

    return {
      segments,
      totalDuration,
      loop: false
    }
  }

  // Play sequence
  const playSequence = () => {
    if (!sequencerRef.current || queue.length === 0) return

    const sequence = buildSequence()
    sequencerRef.current.play(sequence)
    setIsPlaying(true)
  }

  // Stop sequence
  const stopSequence = () => {
    sequencerRef.current?.stop()
    setIsPlaying(false)
  }

  // Copy JSON
  const copyJSON = () => {
    const sequence = buildSequence()
    navigator.clipboard.writeText(JSON.stringify(sequence, null, 2))
    alert('Sequence JSON copied to clipboard!')
  }

  // Calculate total time
  const totalTime = queue.reduce((sum, item) => sum + item.duration, 0) + 2000  // +2s for initial rest

  return (
    <div className="space-y-4 p-4 border rounded-lg bg-background">
      <div className="flex items-center justify-between">
        <h3 className="text-lg font-semibold">🎬 Animation Queue Builder</h3>
      </div>

      {/* Global Settings */}
      <div className="border rounded-lg p-3 bg-muted/30">
        <h4 className="text-sm font-medium mb-2">Global Settings</h4>

        <div className="space-y-2">
          {/* Fade Duration */}
          <div>
            <label className="text-xs text-muted-foreground">Fade Duration (ms)</label>
            <input
              type="number"
              value={fadeDuration}
              onChange={(e) => setFadeDuration(parseInt(e.target.value) || 400)}
              min={50}
              max={2000}
              step={50}
              className="w-full px-2 py-1 text-sm border rounded bg-background"
            />
          </div>

          {/* Transition Type */}
          <div>
            <label className="text-xs text-muted-foreground">Transition Type</label>
            <div className="flex gap-2 mt-1">
              <label className="flex items-center text-xs">
                <input
                  type="radio"
                  value="separate"
                  checked={transitionType === 'separate'}
                  onChange={() => setTransitionType('separate')}
                  className="mr-2"
                />
                Separate Fade (recommended)
              </label>
            </div>
          </div>
        </div>
      </div>

      {/* Queue Display */}
      <div className="border rounded-lg p-3 bg-muted/30">
        <div className="flex items-center justify-between mb-2">
          <h4 className="text-sm font-medium">Animation Queue</h4>
          {queue.length > 0 && (
            <Button
              size="sm"
              variant="ghost"
              onClick={clearQueue}
              className="text-xs"
            >
              <Trash2 className="h-3 w-3 mr-1" />
              Clear All
            </Button>
          )}
        </div>

        <div className="space-y-2">
          {/* Start rest */}
          <div className="flex items-center gap-2 text-xs text-muted-foreground bg-muted/50 px-2 py-1 rounded">
            <span className="font-medium">[Start]</span>
            <span>→ rest (2.0s)</span>
          </div>

          {/* Queue items */}
          {queue.length === 0 ? (
            <div className="text-sm text-muted-foreground text-center py-4 border border-dashed rounded">
              Queue is empty. Add animations below.
            </div>
          ) : (
            queue.map((item, index) => (
              <div
                key={index}
                className={`flex items-center justify-between gap-2 px-2 py-2 rounded border ${
                  playbackState?.isPlaying && playbackState?.currentSegmentIndex === index + 1
                    ? 'border-primary bg-primary/5'
                    : 'border-border'
                }`}
              >
                <div className="flex items-center gap-2 flex-1">
                  <span className="text-sm font-medium">{index + 1}.</span>
                  <span className="text-sm">{item.animation}</span>
                  <span className="text-xs text-muted-foreground">
                    ({(item.duration / 1000).toFixed(1)}s)
                  </span>
                  {playbackState?.isPlaying && playbackState?.currentSegmentIndex === index + 1 && (
                    <span className="text-xs text-primary">● Playing</span>
                  )}
                </div>
                <Button
                  size="sm"
                  variant="ghost"
                  onClick={() => removeFromQueue(index)}
                  disabled={isPlaying}
                >
                  <Trash2 className="h-4 w-4 text-destructive" />
                </Button>
              </div>
            ))
          )}

          {/* End rest */}
          <div className="flex items-center gap-2 text-xs text-muted-foreground bg-muted/50 px-2 py-1 rounded">
            <span className="font-medium">[End]</span>
            <span>→ rest (loop)</span>
          </div>
        </div>
      </div>

      {/* Add Animation */}
      <div className="border rounded-lg p-3 bg-muted/30">
        <h4 className="text-sm font-medium mb-2">Add Animation</h4>

        <div className="flex gap-2">
          <select
            value={selectedAnimation}
            onChange={(e) => setSelectedAnimation(e.target.value)}
            className="flex-1 px-2 py-1 text-sm border rounded bg-background"
            disabled={isPlaying}
          >
            {availableAnimations.map(anim => {
              const dur = animationDurations[anim]
              const durSec = dur ? (dur / 1000).toFixed(1) : '?'
              return (
                <option key={anim} value={anim}>
                  {anim} ({durSec}s)
                </option>
              )
            })}
          </select>
          <Button
            size="sm"
            onClick={addToQueue}
            disabled={!selectedAnimation || isPlaying}
          >
            <Plus className="h-4 w-4 mr-1" />
            Add
          </Button>
        </div>
      </div>

      {/* Playback Controls */}
      <div className="border rounded-lg p-3 bg-muted/30">
        <h4 className="text-sm font-medium mb-2">Playback</h4>

        <div className="flex gap-2 mb-2">
          {!isPlaying ? (
            <Button
              onClick={playSequence}
              disabled={queue.length === 0}
            >
              <Play className="h-4 w-4 mr-1" />
              Play Sequence
            </Button>
          ) : (
            <Button
              onClick={stopSequence}
              variant="outline"
            >
              <Square className="h-4 w-4 mr-1" />
              Stop
            </Button>
          )}

          <Button
            variant="outline"
            onClick={copyJSON}
            disabled={queue.length === 0}
          >
            <Copy className="h-4 w-4 mr-1" />
            Copy JSON
          </Button>
        </div>

        <div className="text-xs text-muted-foreground">
          Total Duration: {(totalTime / 1000).toFixed(1)}s
          {queue.length > 0 && (
            <span className="ml-2">
              ({queue.length} animation{queue.length > 1 ? 's' : ''} + rest)
            </span>
          )}
        </div>

        {/* Playback progress */}
        {playbackState && playbackState.isPlaying && (
          <div className="mt-2 text-xs text-muted-foreground">
            Progress: {Math.floor(playbackState.totalElapsedTime)}ms / {totalTime}ms
          </div>
        )}
      </div>

      {/* Info */}
      <div className="text-xs text-muted-foreground bg-blue-50 dark:bg-blue-950 p-3 rounded">
        <strong>💡 Tip:</strong> All animations use their natural duration.
        Sequence starts with 2s rest, ends with looping rest.
        All transitions use the fade duration set above.
      </div>
    </div>
  )
}
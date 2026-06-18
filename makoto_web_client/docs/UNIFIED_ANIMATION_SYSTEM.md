# 统一动画管理系统 (UnifiedAnimationManager)

## 📋 目录

- [系统概述](#系统概述)
- [核心架构](#核心架构)
- [关键特性](#关键特性)
- [技术实现](#技术实现)
- [使用方法](#使用方法)
- [配置选项](#配置选项)
- [故障排除](#故障排除)

---

## 系统概述

UnifiedAnimationManager 是一个统一的动画管理系统，负责协调和调度所有 VRM 角色的动作和表情，确保平滑、自然的动画过渡。

### 设计目标

- ✅ **双时间线管理**：动作线（Idle + 特定动作）+ 表情线（眨眼 + 口型 + 表情）
- ✅ **平滑过渡**：所有动画切换使用 400ms separate fade（fadeOut 和 fadeIn 并行）
- ✅ **无缝衔接**：动画结束前提前触发回到 idle，避免 T-pose 闪现
- ✅ **优先级管理**：Specific > Occasional > Idle，支持动画打断
- ✅ **精确时钟**：基于 AudioContext.currentTime 实现高精度时间同步

---

## 核心架构

### 双时间线架构

```
UnifiedAnimationManager
├── Animation Timeline (动作线)
│   ├── Idle Layer (基础层)
│   │   ├── rest (循环)
│   │   └── weight-shift (循环)
│   └── Action Layer (动作层)
│       ├── Specific Actions (优先级 2)
│       └── Occasional Actions (优先级 1)
│
└── Expression Timeline (表情线)
    ├── Blink Layer (眨眼 - 自动)
    ├── LipSync Layer (口型 - 来自 audio)
    └── Emotion Layer (表情 - 触发式)
```

### 优先级系统

```typescript
enum AnimationPriority {
  IDLE = 0,           // 空闲动画（可随时打断）
  OCCASIONAL = 1,     // 偶发动画（排队等待）
  SPECIFIC = 2        // 指定动画（立即打断）
}
```

---

## 关键特性

### 1. Separate Fade 平滑过渡

所有动画切换使用 **并行 fade**（学习自 AnimationSequencer）：

```
Timeline (fadeOut: 400ms, fadeIn: 400ms):

0ms ────────────────────────────────── 400ms
│                                      │
│  旧动画 fadeOut (权重 1.0 → 0.0)    │
│  新动画 fadeIn  (权重 0.0 → 1.0)    │
│  并行执行（Three.js 自动混合）      │
└──────────────────────────────────────
         总过渡时间：400ms
```

**关键**：
- ❌ **不是**串行（先 fadeOut 等待 400ms，再 fadeIn 400ms = 800ms）
- ✅ **是**并行（同时进行，总计 400ms）

### 2. 动画循环播放避免 T-pose

所有动画（包括非 idle）都设置为 `loop: true`：

```typescript
vrmaLoader.play(animation, {
  loop: true,  // 🎯 关键！避免动画结束时回到 T-pose
  fadeIn: 0.4,
  fadeOut: 0.4,
  crossFade: false
})
```

**原因**：
- `loop: false` 时，动画播放完毕会停止
- Three.js AnimationMixer 在无活跃动画时显示绑定姿态（T-pose）
- `loop: true` 让动画持续播放，在 fadeOut 期间仍有权重，平滑过渡

### 3. 提前触发回到 Idle

动画结束前 400ms（fadeOut 时长）开始触发回到 idle：

```
动画时长 2000ms，fadeOut 400ms:

0ms ───────────────────── 1600ms ─────── 2000ms
│                          │             │
│  动画循环播放            │             │
│  (loop: true)            │ fadeOut     │ 完全结束
│                          │ 开始        │
│                          ↓             ↓
│                        Idle fadeIn    动画权重=0
│                        开始          idle权重=1
└────────────────────────────────────────
                         ↑
                  提前 400ms 触发
```

**代码**：
```typescript
const returnToIdleTime = (item.duration - item.fadeOut) * 1000
setTimeout(() => {
  if (this.scheduledAnimations.size === 1) {
    this.startIdle()  // 提前启动 idle
  }
}, returnToIdleTime)
```

### 4. Idle 之间的平滑切换

Idle 动画之间也使用同样的提前触发机制：

```typescript
// 在 startIdle() 中
const switchTime = duration - this.config.defaultFadeOut
setTimeout(() => {
  this.switchIdle()  // 提前切换到下一个 idle
}, switchTime * 1000)

// switchIdle() 直接播放，不重置状态
vrmaLoader.play(nextIdle, {
  loop: true,
  fadeIn: 0.4,
  fadeOut: 0.4,
  crossFade: false
})
```

### 5. 大小写不敏感匹配

所有动画名称匹配都支持大小写不敏感：

```typescript
const availableAnimations = vrmaLoader.getAnimationList() || []
const matchedAnimation = availableAnimations.find((anim: string) =>
  anim.toLowerCase() === animation.toLowerCase()
)
// "Thankful" → "thankful" ✅
// "HEAD-NOD" → "head-nod" ✅
```

### 6. 自动获取动画时长

如果后端没有提供 `duration_ms`，自动从 VRMA 文件获取：

```typescript
if (!duration) {
  const animInfo = vrmaLoader.getAnimationInfo(matchedAnimation)
  if (animInfo) {
    duration = animInfo.duration
    console.log(`⚠️ No duration provided, using natural duration: ${duration}s`)
  }
}
```

---

## 技术实现

### 文件结构

```
src/lib/vrmRenderer/
├── UnifiedAnimationManager.ts       # 核心管理器
├── types/
│   └── AnimationTypes.ts            # 类型定义
├── VRMRenderer.ts                   # 集成点
└── index.ts                         # 导出
```

### 核心类型

```typescript
// 动画时间线事件（从后端接收）
interface AnimationTimelineEvent {
  timestamp_ms: number        // 从音频开始的毫秒数
  animation: string          // 动画名称
  duration_ms?: number       // 动画持续时长（可选）
  intensity?: number         // 动画强度（可选）
  priority?: AnimationPriority
}

// 动画队列项（内部使用）
interface AnimationQueueItem {
  id: string
  animation: string
  priority: AnimationPriority
  triggerTime: number        // AudioContext.currentTime
  duration?: number          // 秒
  fadeIn: number            // 秒
  fadeOut: number           // 秒
  onComplete?: () => void
}

// 配置
interface UnifiedAnimationManagerConfig {
  idleConfig: {
    animations: string[]                    // ['rest', 'weight-shift']
    switchMode: 'random' | 'sequence'
    minDuration: number                     // 秒
    maxDuration: number                     // 秒
  }
  blinkConfig: {
    enabled: boolean
    minInterval: number                     // 秒
    maxInterval: number                     // 秒
    duration: number                        // 秒
    intensity: number                       // 0.0-1.0
  }
  defaultFadeIn: number                     // 0.4s
  defaultFadeOut: number                    // 0.4s
  expressionIntensityWhileTalking: number   // 0.35
}
```

### 关键方法

#### scheduleAnimationTimeline()

调度动画时间线：

```typescript
unifiedAnimManager.scheduleAnimationTimeline(
  [
    {
      timestamp_ms: 500,
      animation: "head-nod-yes",
      duration_ms: 2000,
      intensity: 0.8
    },
    {
      timestamp_ms: 2500,
      animation: "wave",
      duration_ms: 3000
    }
  ],
  audioStartTime  // AudioContext.currentTime
)
```

#### scheduleExpressionTimeline()

调度表情时间线：

```typescript
unifiedAnimManager.scheduleExpressionTimeline(
  [
    {
      timestamp_ms: 1000,
      expression: "happy",
      duration_ms: 2000,
      intensity: 1.0
    }
  ],
  audioStartTime
)
```

---

## 使用方法

### 1. 初始化

在 VRMRenderer 中自动初始化：

```typescript
// VRMRenderer.ts
this.unifiedAnimationManager = new UnifiedAnimationManager()

// 模型加载完成后设置控制器
this.unifiedAnimationManager.setControllers(
  vrm,
  this.animationController,
  this.expressionController,
  this.lipSyncController
)

// 动画加载完成后启动
this.animationController.setAnimationsLoadedCallback((animations) => {
  this.unifiedAnimationManager.onAnimationsReady()
})
```

### 2. 后端 JSON 格式

完整的测试 JSON 格式：

```json
{
  "test_info": {
    "timestamp": "2025-01-15T10:30:00Z",
    "version": "1.0"
  },
  "test_cases": [{
    "input": {
      "text": "你好，很高兴见到你！"
    },
    "audio": {
      "base64_mp3": "//uQxAAA...",
      "size_kb": 24.5
    },
    "lipsync": {
      "timeline": [
        {"viseme": "I", "start": 0.0, "end": 0.2, "weight": 0.6},
        {"viseme": "A", "start": 0.2, "end": 0.5, "weight": 0.9}
      ],
      "audio_duration": 2.5,
      "phoneme_count": 15
    },
    "animation_timeline": [
      {
        "timestamp_ms": 500,
        "animation": "head-nod-yes",
        "duration_ms": 2000,
        "intensity": 0.8
      },
      {
        "timestamp_ms": 2500,
        "animation": "wave",
        "duration_ms": 3000,
        "intensity": 0.7
      }
    ]
  }]
}
```

### 3. 在测试面板中使用

```typescript
// VideoChatAvatar.tsx
const unifiedAnimManager = rendererRef.current?.unifiedAnimationManager
if (unifiedAnimManager) {
  const audioStartTime = audioContext?.currentTime || (performance.now() / 1000)
  unifiedAnimManager.scheduleAnimationTimeline(
    animationTimeline,
    audioStartTime
  )
}
```

---

## 配置选项

### 默认配置

```typescript
const DEFAULT_ANIMATION_CONFIG = {
  idleConfig: {
    animations: ['rest', 'weight-shift'],
    switchMode: 'random',
    minDuration: 10,      // 10-30 秒随机切换 idle
    maxDuration: 30
  },
  blinkConfig: {
    enabled: true,
    minInterval: 2,       // 2-6 秒随机眨眼
    maxInterval: 6,
    duration: 0.15,       // 150ms 眨眼时长
    intensity: 1.0
  },
  defaultFadeIn: 0.4,              // 400ms
  defaultFadeOut: 0.4,             // 400ms
  clockSyncInterval: 1000,         // 1秒同步一次
  expressionIntensityWhileTalking: 0.35  // 说话时表情强度 35%
}
```

### 自定义配置

```typescript
const customConfig: Partial<UnifiedAnimationManagerConfig> = {
  idleConfig: {
    animations: ['rest'],  // 只用一个 idle
    switchMode: 'sequence',
    minDuration: 5,
    maxDuration: 10
  },
  defaultFadeIn: 0.5,  // 更长的过渡
  defaultFadeOut: 0.5
}

const manager = new UnifiedAnimationManager(customConfig)
```

---

## 故障排除

### 问题 1：动画结束时闪现 T-pose

**原因**：动画设置为 `loop: false`

**解决**：
```typescript
// ❌ 错误
vrmaLoader.play(animation, { loop: false })

// ✅ 正确
vrmaLoader.play(animation, { loop: true })
```

### 问题 2：动画切换有明显断层（800ms）

**原因**：使用了串行 fade

**解决**：
```typescript
// ❌ 错误（串行）
vrmaLoader.stop(fadeOut)
setTimeout(() => {
  vrmaLoader.play(newAnim, { fadeIn })
}, fadeOut * 1000)

// ✅ 正确（并行）
vrmaLoader.play(newAnim, {
  fadeIn,
  fadeOut,
  crossFade: false  // 使用 separate fade
})
```

### 问题 3：动画结束后不回到 idle

**原因**：
1. `duration` 未提供且无法自动获取
2. 时间单位计算错误

**解决**：
```typescript
// 检查日志是否有：
// "⚠️ No duration provided, using natural duration: X.Xs"

// 如果没有，手动提供 duration_ms
{
  "animation": "head-nod",
  "timestamp_ms": 500,
  "duration_ms": 2000  // 必须提供
}
```

### 问题 4：大小写不匹配警告

**原因**：JSON 中动画名称大小写与实际不符

**解决**：系统已支持大小写不敏感匹配，会自动修正：
```
"Thankful" → "thankful" ✅
"HEAD-NOD" → "head-nod" ✅
```

### 问题 5：Idle 之间切换有 T-pose

**原因**：未提前触发切换

**解决**：已在 `startIdle()` 和 `switchIdle()` 中实现提前触发

---

## 调试日志

### 正常流程日志示例

```
[UnifiedAnimationManager] Initialized with config: {...}
[UnifiedAnimationManager] Controllers set
✅ Successfully loaded 19/19 animations
[UnifiedAnimationManager] Animations ready, starting Idle
[UnifiedAnimationManager] 🔄 Starting Idle: rest
[UnifiedAnimationManager] ⏰ Will switch Idle in 14.6s (total: 15s, fadeOut: 0.4s)

--- 用户触发动画 ---

[UnifiedAnimationManager] Scheduling 1 animations
  [anim_xxx_0] head-nod-yes at +500ms (delay: 500ms)
  ⚠️ No duration provided, using natural duration: 2.5s

[UnifiedAnimationManager] 🎬 Triggering "head-nod-yes" (drift: 3ms)
  ⬇️⬆️ Separate fade: fadeOut 0.4s, fadeIn 0.4s (parallel)
  ⏰ Will return to Idle in 2100ms (duration: 2.5s, fadeOut: 0.4s)

--- 2.1秒后 ---

[UnifiedAnimationManager] ⏰ Animation ending soon, preparing to return to Idle
[UnifiedAnimationManager] 🔄 Starting Idle transition (parallel with fadeOut)
[UnifiedAnimationManager] 🔄 Starting Idle: rest

--- 0.4秒后 ---

[UnifiedAnimationManager] ✅ Animation anim_xxx_0 complete
[UnifiedAnimationManager] Remaining animations in queue: 0
```

---

## 性能优化

### 1. 时钟精度

使用 AudioContext.currentTime 作为主时钟：

```typescript
private getCurrentTime(): number {
  if (this.audioContext) {
    return this.audioContext.currentTime  // 高精度
  }
  return performance.now() / 1000
}
```

### 2. 内存管理

自动清理完成的动画：

```typescript
private onAnimationComplete(id: string): void {
  this.scheduledAnimations.delete(id)  // 释放内存
}

dispose(): void {
  this.stopUpdateLoop()
  this.clearAll()
  // 释放所有引用
}
```

### 3. 调度优化

使用 `setTimeout` 而非轮询：

```typescript
// ❌ 错误（轮询）
setInterval(() => {
  if (now >= triggerTime) trigger()
}, 16)

// ✅ 正确（精确调度）
setTimeout(() => trigger(), delay)
```

---

## 未来扩展

### 计划功能

- [ ] 动画预加载机制
- [ ] 动画混合权重控制
- [ ] 表情与动作的自动协调
- [ ] 时钟漂移补偿算法
- [ ] 性能监控和优化建议

---

## 总结

UnifiedAnimationManager 通过以下核心技术实现了平滑自然的动画系统：

1. ✅ **并行 Separate Fade**：400ms 平滑过渡
2. ✅ **Loop 循环播放**：避免 T-pose
3. ✅ **提前触发机制**：无缝回到 idle
4. ✅ **大小写容错**：健壮的动画匹配
5. ✅ **自动时长获取**：智能填充缺失数据

**关键要点**：所有动画切换都是**并行 fade**（400ms），而不是串行（800ms）！

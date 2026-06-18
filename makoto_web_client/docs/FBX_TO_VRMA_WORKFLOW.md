# FBX 到 VRMA 动画转换工作流程

## 概述

本文档记录了如何将 FBX 格式的动画文件转换为 VRMA 格式，并集成到项目的 VRM Avatar 系统中的完整流程。

## 工具介绍

### fbx2vrma-converter

- **GitHub**: https://github.com/tk256ailab/fbx2vrma-converter
- **功能**: 将 FBX 动画文件转换为 VRMA (VRM Animation) 格式
- **特性**:
  - 支持 Mixamo 动画（自动骨骼映射）
  - 嵌入式缓冲区（无外部依赖）
  - 完全兼容 `@pixiv/three-vrm-animation`
  - 支持自定义帧率

## 环境要求

- Node.js 18+
- macOS / Linux / Windows
- FBX2glTF 二进制文件（工具会自动下载）

## 步骤一：安装 fbx2vrma-converter

### 1.1 克隆仓库

```bash
cd /tmp
git clone https://github.com/tk256ailab/fbx2vrma-converter.git
cd fbx2vrma-converter
```

### 1.2 安装依赖

```bash
# 忽略脚本安装（避免平台检查问题）
npm install --force --ignore-scripts
```

### 1.3 下载 FBX2glTF 二进制文件

```bash
# 添加执行权限
chmod +x setup.sh

# 运行设置脚本下载二进制文件
./setup.sh
```

**注意**:
- macOS ARM64 (M1/M2) 芯片可能遇到平台不匹配警告，使用 `--force` 参数强制安装
- setup.sh 会自动检测系统并下载对应的 FBX2glTF 版本

## 步骤二：转换 FBX 文件到 VRMA

### 2.1 准备 FBX 文件

确保你的 FBX 文件路径正确。例如：
```
/Users/jieye/Memory/client/dist/Sitting Talking.fbx
```

### 2.2 执行转换

```bash
cd /tmp/fbx2vrma-converter

node fbx2vrma-converter.js \
  -i "/path/to/your/animation.fbx" \
  -o "/path/to/output/animation.vrma" \
  --framerate 30
```

**实际案例**:
```bash
node fbx2vrma-converter.js \
  -i "/Users/jieye/Memory/client/dist/Sitting Talking.fbx" \
  -o "/Users/jieye/Memory/client/dist/sitting-talking.vrma" \
  --framerate 30
```

### 2.3 转换输出示例

```
Converting /Users/jieye/Memory/client/dist/Sitting Talking.fbx to /Users/jieye/Memory/client/dist/sitting-talking.vrma...
Processing animation 0: mixamo.com
  Sampler 0: 1080 frames, max time: 44.9583320617676s
  Sampler 1: 1080 frames, max time: 44.9583320617676s
  ...
Calculated max animation duration: 44.9583320617676 seconds
Generated VRMA with 22 bones and 44.9583320617676s duration
Successfully converted to /Users/jieye/Memory/client/dist/sitting-talking.vrma
```

### 2.4 验证输出文件

```bash
ls -lh /path/to/output/animation.vrma
# 输出: -rw-r--r--  1 user  staff  1.2M Oct 4 01:06 sitting-talking.vrma
```

## 步骤三：集成到项目中

### 3.1 移动文件到 public 目录

```bash
mv /path/to/output/animation.vrma /Users/jieye/Memory/client/public/vrma/
```

**实际案例**:
```bash
mv "/Users/jieye/Memory/client/dist/sitting-talking.vrma" \
   "/Users/jieye/Memory/client/public/vrma/sitting-talking.vrma"
```

### 3.2 更新配置文件

编辑 `src/lib/vrmRenderer/vrmaConfig.ts`，添加新动画：

```typescript
export const VRMA_ANIMATIONS = [
  { name: 'rest', path: '/vrma/rest.vrma' },
  { name: 'waving', path: '/vrma/waving.vrma' },
  { name: 'angry', path: '/vrma/angry.vrma' },
  { name: 'dance', path: '/vrma/dance.vrma' },
  { name: 'thoughts', path: '/vrma/thoughts.vrma' },
  { name: 'thankful', path: '/vrma/Thankful.vrma' },
  { name: 'blowkiss', path: '/vrma/blowkiss.vrma' },
  { name: 'no', path: '/vrma/no.vrma' },
  { name: 'surprised', path: '/vrma/surprised.vrma' },
  { name: 'talking', path: '/vrma/talking.vrma' },
  { name: 'sitting-talking', path: '/vrma/sitting-talking.vrma' }  // 新添加
]
```

**配置说明**:
- `name`: 动画名称，会显示在控制面板的按钮上
- `path`: 相对于 `public` 目录的路径

## 步骤四：测试动画

### 4.1 启动开发服务器

```bash
npm run dev
```

### 4.2 测试步骤

1. 打开浏览器访问应用
2. 点击视频聊天按钮进入 Avatar Overlay
3. 等待 VRM 模型和动画加载完成
4. 在控制面板（Control Panel）中找到 Animations 部分
5. 点击 `sitting-talking` 按钮
6. 观察 Avatar 是否正确播放新动画

### 4.3 测试验证点

- ✅ 动画文件加载成功（控制台无报错）
- ✅ 动画按钮出现在控制面板
- ✅ 点击按钮后动画正确播放
- ✅ 动画平滑循环（如果是循环动画）
- ✅ 骨骼映射正确（手臂、腿部、头部等动作自然）

## 常见问题与解决方案

### 问题 1: 平台不支持错误

```
npm error notsup Unsupported platform for fbx2vrma-converter@1.0.0
```

**解决方案**: 使用 `--force` 参数强制安装
```bash
npm install --force --ignore-scripts
```

### 问题 2: setup.sh 权限被拒绝

```
sh: ./setup.sh: Permission denied
```

**解决方案**: 添加执行权限
```bash
chmod +x setup.sh
./setup.sh
```

### 问题 3: 动画播放不正确或骨骼错位

**可能原因**:
- FBX 文件的骨骼命名与 VRM 标准不匹配
- 动画是为不同的骨骼架构创建的

**解决方案**:
- 使用 Mixamo 动画（工具已优化支持）
- 检查 FBX 文件的骨骼结构是否符合人形标准
- 调整转换器的骨骼映射配置

### 问题 4: 动画加载失败

**检查步骤**:
1. 确认 VRMA 文件在 `public/vrma/` 目录下
2. 检查 `vrmaConfig.ts` 中的路径是否正确
3. 查看浏览器控制台的错误信息
4. 验证 VRMA 文件大小是否合理（不为空）

## 技术细节

### VRMA 文件结构

VRMA 文件是基于 glTF 格式的扩展，包含：
- **Humanoid Tracks**: 人形骨骼动画轨道
- **Expression Tracks**: 表情动画轨道（可选）
- **LookAt Track**: 视线控制轨道（可选）

### 骨骼映射

fbx2vrma-converter 会自动将 FBX 骨骼映射到 VRM 标准骨骼：

| FBX 骨骼（Mixamo） | VRM 标准骨骼 |
|-------------------|-------------|
| Hips              | hips        |
| Spine             | spine       |
| LeftArm           | leftUpperArm|
| RightArm          | rightUpperArm|
| Head              | head        |
| ...               | ...         |

### 项目中的加载流程

1. **配置读取**: `vrmaConfig.ts` 定义动画列表
2. **加载器初始化**: `AnimationController` 创建 `VRMAUniversalLoader`
3. **VRMA 加载**: 使用 `GLTFLoader` + `VRMAnimationLoaderPlugin`
4. **剪辑创建**: 通过 `createVRMAnimationClip()` 生成 Three.js AnimationClip
5. **骨骼重定向**: 映射到实际 VRM 模型的骨骼节点
6. **动画播放**: 通过 `AnimationMixer` 播放和混合动画

相关代码文件：
- `src/lib/vrmRenderer/vrmaConfig.ts` - 动画配置
- `src/lib/vrmRenderer/AnimationController.ts` - 动画控制器
- `src/lib/vrmRenderer/VRMAUniversalLoader.ts` - VRMA 加载器
- `src/components/chat/VideoChatAvatar.tsx` - UI 控制面板

## 最佳实践

1. **命名规范**: 使用小写字母和连字符（kebab-case），如 `sitting-talking`
2. **文件大小**: VRMA 文件通常在 100KB - 2MB 之间，过大可能影响加载速度
3. **帧率选择**:
   - 30fps: 适合大多数情况，平衡质量和文件大小
   - 60fps: 更流畅但文件更大
4. **动画时长**: 建议 2-10 秒的循环动画，太长可能显得单调
5. **测试**: 每次添加新动画后都要测试所有过渡效果

## 参考资源

- **fbx2vrma-converter**: https://github.com/tk256ailab/fbx2vrma-converter
- **VRM 规范**: https://vrm.dev/
- **@pixiv/three-vrm**: https://github.com/pixiv/three-vrm
- **Mixamo 动画库**: https://www.mixamo.com/
- **FBX2glTF**: https://github.com/facebookincubator/FBX2glTF

## 更新日志

- **2025-10-04**: 首次测试成功 - Sitting Talking 动画转换和集成
  - FBX 文件: 3.6MB, 1080 帧, 44.96 秒
  - VRMA 输出: 1.2MB, 22 骨骼
  - 测试结果: ✅ 成功加载和播放

---

**测试人员**: jieye
**测试日期**: 2025-10-04
**测试状态**: ✅ 流程验证成功

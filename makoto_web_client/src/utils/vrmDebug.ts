// VRM Memory Debug Utilities

export function checkVRMMemoryLeaks() {
  const instances = (window as any).__vrmInstances || []
  const counts = (window as any).__vrmResourceCount || {}
  
  console.group('🔍 VRM Memory Analysis')
  
  // Check for leaked instances
  const activeInstances = instances.filter((i: any) => 
    i.stage !== 'dispose' && !i.isDisposed
  )
  
  console.log('Total instances created:', instances.length)
  console.log('Active (not disposed):', activeInstances.length)
  console.log('Resource counts:', counts)
  
  // Check for duplicate WebGL contexts
  const contexts = new Set()
  const canvases = document.querySelectorAll('canvas')
  canvases.forEach((canvas, i) => {
    const gl = canvas.getContext('webgl') || canvas.getContext('webgl2')
    if (gl) {
      contexts.add(gl)
      console.log(`Canvas ${i}:`, {
        width: canvas.width,
        height: canvas.height,
        parent: canvas.parentElement?.className,
        inDOM: document.body.contains(canvas)
      })
    }
  })
  
  console.log('Active WebGL contexts:', contexts.size)
  console.log('Canvas elements in DOM:', canvases.length)
  
  // Check for event listeners
  const resizeListeners = (window as any).getEventListeners ? 
    (window as any).getEventListeners(window).resize : 
    'Cannot check (use Chrome DevTools)'
  console.log('Window resize listeners:', resizeListeners)
  
  // Check animation frames
  let frameCount = 0
  const checkFrame = () => {
    frameCount++
    if (frameCount < 10) {
      requestAnimationFrame(checkFrame)
    } else {
      console.log('Animation frames still running:', frameCount > 1)
    }
  }
  requestAnimationFrame(checkFrame)
  
  console.groupEnd()
  
  return {
    totalInstances: instances.length,
    activeInstances: activeInstances.length,
    canvasCount: canvases.length,
    webglContexts: contexts.size
  }
}

// Attach to window for easy console access
(window as any).checkVRM = checkVRMMemoryLeaks
/**
 * Drop Zone Component
 * Handles drag and drop for image uploads
 */

import { useState, useCallback, type DragEvent } from 'react';
import { Upload } from 'lucide-react';
import { validateImageFile, quickCompress } from '../../lib/imageCompressor';
import type { CompressResult } from '../../lib/imageCompressor';

interface DropZoneProps {
  onImageSelect: (result: CompressResult) => void;
  onError?: (error: string) => void;
  disabled?: boolean;
  children: React.ReactNode;
}

export function DropZone({
  onImageSelect,
  onError,
  disabled = false,
  children,
}: DropZoneProps) {
  const [isDragging, setIsDragging] = useState(false);

  const handleDragEnter = useCallback((e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    e.stopPropagation();
    
    // Check if dragging files
    if (e.dataTransfer.items && e.dataTransfer.items.length > 0) {
      setIsDragging(true);
    }
  }, []);

  const handleDragLeave = useCallback((e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    e.stopPropagation();
    
    // Only set dragging to false if leaving the drop zone entirely
    const rect = e.currentTarget.getBoundingClientRect();
    const x = e.clientX;
    const y = e.clientY;
    
    if (x <= rect.left || x >= rect.right || y <= rect.top || y >= rect.bottom) {
      setIsDragging(false);
    }
  }, []);

  const handleDragOver = useCallback((e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    e.stopPropagation();
  }, []);

  const handleDrop = useCallback(async (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragging(false);

    if (disabled) return;

    const files = Array.from(e.dataTransfer.files);
    
    // Process only image files
    for (const file of files) {
      // Check if it's an image
      if (!file.type.startsWith('image/')) {
        continue;
      }

      // Validate file
      const validation = validateImageFile(file);
      if (!validation.valid) {
        onError?.(validation.error || 'Invalid file');
        continue;
      }

      try {
        console.log('[DropZone] Compressing dropped image...');
        
        // Compress the image
        const result = await quickCompress(file);
        
        // Log compression results
        const sizeMB = (result.compressedSize / (1024 * 1024)).toFixed(2);
        console.log(`[DropZone] Compression complete:
          Original: ${(file.size / (1024 * 1024)).toFixed(2)}MB
          Compressed: ${sizeMB}MB
          Ratio: ${result.compressionRatio}%`);

        // Check if still too large
        if (result.compressedSize > 2 * 1024 * 1024) {
          onError?.(`Image too large after compression: ${sizeMB}MB`);
          continue;
        }

        // Pass result to parent
        onImageSelect(result);
      } catch (error) {
        console.error('[DropZone] Compression failed:', error);
        onError?.('Failed to process image');
      }
    }
  }, [disabled, onImageSelect, onError]);

  return (
    <div
      onDragEnter={handleDragEnter}
      onDragLeave={handleDragLeave}
      onDragOver={handleDragOver}
      onDrop={handleDrop}
      className="relative h-full"
    >
      {children}
      
      {/* Overlay when dragging */}
      {isDragging && !disabled && (
        <div className="absolute inset-0 z-50 pointer-events-none">
          <div className="h-full flex items-center justify-center bg-background/95 backdrop-blur-sm rounded-lg border-2 border-dashed border-primary animate-in fade-in duration-200 pointer-events-auto">
            <div className="flex flex-col items-center gap-2 text-primary">
              <Upload className="h-8 w-8" />
              <p className="text-sm font-medium">Drop image here</p>
              <p className="text-xs text-muted-foreground">JPG, PNG, WebP (max 10MB)</p>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
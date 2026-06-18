/**
 * Image Upload Component
 * Handles file selection and compression
 */

import { useRef } from 'react';
import { Image } from 'lucide-react';
import { validateImageFile, quickCompress } from '../../lib/imageCompressor';
import type { CompressResult } from '../../lib/imageCompressor';
import { Button } from '../ui/Button';

interface ImageUploadProps {
  onImageSelect: (result: CompressResult) => void;
  onError?: (error: string) => void;
  disabled?: boolean;
  className?: string;
}

export function ImageUpload({
  onImageSelect,
  onError,
  disabled = false,
  className = '',
}: ImageUploadProps) {
  const inputRef = useRef<HTMLInputElement>(null);

  const handleFileSelect = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    // Reset input to allow selecting the same file again
    e.target.value = '';

    // Validate file
    const validation = validateImageFile(file);
    if (!validation.valid) {
      onError?.(validation.error || 'Invalid file');
      return;
    }

    try {
      // Show loading state (could be passed up if needed)
      console.log('[ImageUpload] Compressing image...');
      
      // Compress the image
      const result = await quickCompress(file);
      
      // Log compression results
      const sizeMB = (result.compressedSize / (1024 * 1024)).toFixed(2);
      console.log(`[ImageUpload] Compression complete:
        Original: ${(file.size / (1024 * 1024)).toFixed(2)}MB
        Compressed: ${sizeMB}MB
        Ratio: ${result.compressionRatio}%
        Dimensions: ${result.width}x${result.height}
        Time: ${result.processingTime.toFixed(0)}ms`);

      // Check if still too large
      if (result.compressedSize > 2 * 1024 * 1024) {
        onError?.(`Compressed image still too large: ${sizeMB}MB`);
        return;
      }

      // Pass result to parent
      onImageSelect(result);
    } catch (error) {
      console.error('[ImageUpload] Compression failed:', error);
      onError?.('Failed to process image');
    }
  };

  const handleClick = () => {
    inputRef.current?.click();
  };

  return (
    <>
      <input
        ref={inputRef}
        type="file"
        accept="image/jpeg,image/jpg,image/png,image/webp"
        onChange={handleFileSelect}
        className="hidden"
        disabled={disabled}
      />
      
      <Button
        type="button"
        variant="outline"
        size="icon"
        onClick={handleClick}
        disabled={disabled}
        title="Add image"
        aria-label="Add image"
        className={className}
      >
        <Image className="h-4 w-4" />
      </Button>
    </>
  );
}
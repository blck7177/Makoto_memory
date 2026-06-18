/**
 * Image Preview Component
 * Displays uploaded images with delete functionality
 */

import { X } from 'lucide-react';
// import { formatFileSize } from '../../lib/imageCompressor';

interface ImagePreviewProps {
  id: string;
  base64: string;
  size: number;
  dimensions?: {
    width: number;
    height: number;
  };
  onRemove: (id: string) => void;
}

export function ImagePreview({
  id,
  base64,
  // size,
  // dimensions,
  onRemove,
}: ImagePreviewProps) {
  return (
    <div className="relative group inline-block p-1">
      {/* Image container */}
      <div className="relative rounded-lg overflow-hidden bg-muted border border-border">
        <img
          src={base64}
          alt="Uploaded image"
          className="w-20 h-20 object-cover"
        />
        
        {/* Delete button - visible on hover */}
        <button
          onClick={() => onRemove(id)}
          className="absolute top-1 right-1 bg-background border border-border rounded-full p-1 shadow-sm opacity-0 group-hover:opacity-100 transition-all hover:bg-foreground/10 hover:scale-110"
          aria-label="Remove image"
        >
          <X className="h-3 w-3" />
        </button>
      </div>
    </div>
  );
}

interface ImagePreviewListProps {
  images: Array<{
    id: string;
    base64: string;
    size: number;
    width?: number;
    height?: number;
  }>;
  onRemove: (id: string) => void;
}

export function ImagePreviewList({ images, onRemove }: ImagePreviewListProps) {
  if (images.length === 0) return null;

  return (
    <div className="flex gap-2 p-2 bg-muted/50 rounded-lg mb-2">
      {images.map((image) => (
        <ImagePreview
          key={image.id}
          id={image.id}
          base64={image.base64}
          size={image.size}
          dimensions={
            image.width && image.height
              ? { width: image.width, height: image.height }
              : undefined
          }
          onRemove={onRemove}
        />
      ))}
    </div>
  );
}
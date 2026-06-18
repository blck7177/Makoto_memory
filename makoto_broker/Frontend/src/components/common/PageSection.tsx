import React from 'react';
import { cn } from '../../utils/helpers';

interface PageSectionProps {
  children: React.ReactNode;
  title?: string;
  description?: string;
  className?: string;
  spacing?: 'none' | 'sm' | 'md' | 'lg';
}

export const PageSection: React.FC<PageSectionProps> = ({
  children,
  title,
  description,
  className,
  spacing = 'md'
}) => {
  const spacingClasses = {
    none: '',
    sm: 'space-y-3',
    md: 'space-y-6',
    lg: 'space-y-8'
  };

  return (
    <div className={cn(spacingClasses[spacing], className)}>
      {(title || description) && (
        <div className="mb-4">
          {title && (
            <h2 className="text-lg font-semibold text-gray-900">{title}</h2>
          )}
          {description && (
            <p className="text-sm text-gray-500 mt-1">{description}</p>
          )}
        </div>
      )}
      {children}
    </div>
  );
};
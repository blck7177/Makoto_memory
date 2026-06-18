import React from 'react';
import { cn } from '../../utils/helpers';

interface CardProps {
  children: React.ReactNode;
  className?: string;
  padding?: 'none' | 'sm' | 'md' | 'lg';
  shadow?: 'none' | 'soft' | 'md' | 'lg';
  border?: boolean;
  header?: React.ReactNode;
  footer?: React.ReactNode;
}

export const Card: React.FC<CardProps> = ({
  children,
  className,
  padding = 'md',
  shadow = 'soft',
  border = true,
  header,
  footer
}) => {
  const paddingClasses = {
    none: '',
    sm: 'p-4',
    md: 'p-6',
    lg: 'p-8'
  };

  const shadowClasses = {
    none: '',
    soft: 'shadow-soft',
    md: 'shadow-md',
    lg: 'shadow-lg'
  };

  return (
    <div className={cn(
      "bg-white rounded-xl",
      shadowClasses[shadow],
      border && "border border-gray-200",
      !header && !footer && paddingClasses[padding],
      className
    )}>
      {header && (
        <div className={cn(
          "border-b border-gray-200",
          paddingClasses[padding]
        )}>
          {header}
        </div>
      )}

      <div className={cn(
        header || footer ? paddingClasses[padding] : ''
      )}>
        {children}
      </div>

      {footer && (
        <div className={cn(
          "border-t border-gray-200",
          paddingClasses[padding]
        )}>
          {footer}
        </div>
      )}
    </div>
  );
};
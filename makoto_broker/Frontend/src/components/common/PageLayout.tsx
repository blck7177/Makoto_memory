import React from 'react';
import { cn } from '../../utils/helpers';

interface PageLayoutProps {
  children: React.ReactNode;
  className?: string;
}

export const PageLayout: React.FC<PageLayoutProps> = ({
  children,
  className
}) => {
  return (
    <div className={cn("space-y-6", className)}>
      {children}
    </div>
  );
};
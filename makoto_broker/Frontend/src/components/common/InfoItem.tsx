import React from 'react';
import { cn } from '../../utils/helpers';

interface InfoItemProps {
  label: string;
  value: React.ReactNode;
  icon?: React.ComponentType<{ className?: string }>;
  className?: string;
}

export const InfoItem: React.FC<InfoItemProps> = ({
  label,
  value,
  icon: Icon,
  className
}) => {
  return (
    <div className={cn('flex items-center justify-between', className)}>
      <span className="text-sm text-gray-500">{label}</span>
      <div className="flex items-center space-x-1">
        {Icon && <Icon className="w-3 h-3 text-gray-400" />}
        <span className="text-sm font-medium text-gray-700">{value}</span>
      </div>
    </div>
  );
};
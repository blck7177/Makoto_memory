import React from 'react';
import { cn } from '../../utils/helpers';

export type StatusType =
  | 'connected'
  | 'disconnected'
  | 'checking'
  | 'active'
  | 'inactive'
  | 'confirmed'
  | 'registered'
  | 'unknown'
  | 'error'
  | 'pending'
  | 'success';

interface StatusBadgeProps {
  status: StatusType;
  size?: 'xs' | 'sm' | 'md' | 'lg';
  className?: string;
  label?: string;
}

const statusStyles: Record<StatusType, string> = {
  connected: 'bg-green-100 text-green-800 border-green-200',
  disconnected: 'bg-red-100 text-red-800 border-red-200',
  checking: 'bg-yellow-100 text-yellow-800 border-yellow-200',
  active: 'bg-green-100 text-green-800 border-green-200',
  inactive: 'bg-red-100 text-red-800 border-red-200',
  confirmed: 'bg-blue-100 text-blue-800 border-blue-200',
  registered: 'bg-yellow-100 text-yellow-800 border-yellow-200',
  unknown: 'bg-gray-100 text-gray-800 border-gray-200',
  error: 'bg-red-100 text-red-800 border-red-200',
  pending: 'bg-orange-100 text-orange-800 border-orange-200',
  success: 'bg-green-100 text-green-800 border-green-200',
};

const sizeStyles = {
  xs: 'text-xs px-1.5 py-0.5',
  sm: 'text-sm px-2 py-0.5',
  md: 'text-sm px-2.5 py-1',
  lg: 'text-base px-3 py-1.5',
};

export const StatusBadge: React.FC<StatusBadgeProps> = ({
  status,
  size = 'sm',
  className,
  label
}) => {
  return (
    <span
      className={cn(
        'inline-flex items-center font-medium rounded-full border capitalize',
        statusStyles[status] || statusStyles.unknown,
        sizeStyles[size],
        className
      )}
    >
      {label || status}
    </span>
  );
};
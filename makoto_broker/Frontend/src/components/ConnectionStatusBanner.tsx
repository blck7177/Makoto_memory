import React from 'react';
import { Server } from 'lucide-react';
import { cn } from '../utils/helpers';

type ConnectionStatus = 'live' | 'connected' | 'disconnected' | 'unknown';

interface ConnectionStatusBannerProps {
  containerId: string | null;
  titlePrefix?: string;
  subtitlePrefix?: string;
  connectionStatus?: ConnectionStatus;
  padding?: string;
  iconSize?: 'small' | 'large';
}

export const ConnectionStatusBanner: React.FC<ConnectionStatusBannerProps> = ({
  containerId,
  titlePrefix = "Connected to:",
  subtitlePrefix = "API Endpoint:",
  connectionStatus = 'live',
  padding = 'p-6',
  iconSize = 'large'
}) => {
  if (!containerId) {
    return null;
  }

  const statusMap: Record<ConnectionStatus, { color: string; text: string }> = {
    live: { color: 'bg-success-500', text: 'Live Connection' },
    connected: { color: 'bg-success-500', text: 'Connected' },
    disconnected: { color: 'bg-error-500', text: 'Disconnected' },
    unknown: { color: 'bg-warning-500', text: 'Unknown' },
  };

  const { color, text } = statusMap[connectionStatus];

  const iconContainerSize = iconSize === 'large' ? 'w-12 h-12' : 'w-10 h-10';
  const iconItselfSize = iconSize === 'large' ? 'w-6 h-6' : 'w-5 h-5';
  const statusDotSize = iconSize === 'large' ? 'w-3 h-3' : 'w-2 h-2';

  return (
    <div className={cn("bg-gradient-to-r from-blue-50 to-blue-100 rounded-xl border border-blue-200", padding)}>
      <div className="flex items-center justify-between">
        <div className="flex items-center space-x-4">
          <div className={cn("bg-blue-500 rounded-lg flex items-center justify-center", iconContainerSize)}>
            <Server className={cn("text-white", iconItselfSize)} />
          </div>
          <div>
            <h3 className="text-lg font-semibold text-blue-900">{titlePrefix} {containerId}</h3>
            <p className="text-sm text-blue-700">{subtitlePrefix} {containerId}</p>
          </div>
        </div>
        <div className="flex items-center space-x-2">
          <div className={cn("rounded-full", statusDotSize, color, connectionStatus === 'live' && 'animate-pulse')} />
          <span className="text-blue-800 font-medium capitalize">{text}</span>
        </div>
      </div>
    </div>
  );
}; 
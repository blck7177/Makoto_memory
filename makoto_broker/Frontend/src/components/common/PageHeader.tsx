import React from 'react';
import { Server } from 'lucide-react';
import { cn } from '../../utils/helpers';

interface Tab {
  key: string;
  label: string;
  icon?: React.ComponentType<{ className?: string }>;
}

interface PageHeaderProps {
  title: string;
  subtitle?: string;
  icon?: React.ComponentType<{ className?: string }>;
  iconGradient?: string;
  lastUpdate?: string;
  actions?: React.ReactNode;
  tabs?: Tab[];
  activeTab?: string;
  onTabChange?: (tab: string) => void;
  children?: React.ReactNode;
  className?: string;
  dataCount?: string | number;
  containerId?: string | null;
  containerStatus?: 'live' | 'connected' | 'disconnected' | 'unknown';
}

export const PageHeader: React.FC<PageHeaderProps> = ({
  title,
  subtitle,
  icon: Icon,
  iconGradient = "from-blue-500 to-purple-600",
  lastUpdate,
  actions,
  tabs,
  activeTab,
  onTabChange,
  children,
  className,
  dataCount,
  containerId,
  containerStatus = 'live'
}) => {
  const statusMap = {
    live: { color: 'bg-green-500', text: 'Live Connection' },
    connected: { color: 'bg-green-500', text: 'Connected' },
    disconnected: { color: 'bg-red-500', text: 'Disconnected' },
    unknown: { color: 'bg-yellow-500', text: 'Unknown' },
  };
  return (
    <div className={cn("bg-white rounded-xl shadow-soft p-6", className)}>
      <div className="flex items-center justify-between mb-6">
        <div className="flex items-center space-x-4">
          {Icon && (
            <div className={cn(
              "w-12 h-12 rounded-xl flex items-center justify-center",
              "bg-gradient-to-br text-white",
              iconGradient
            )}>
              <Icon className="w-6 h-6" />
            </div>
          )}
          <div>
            <h1 className="text-2xl font-bold text-gray-900">{title}</h1>
            {(subtitle || lastUpdate) && (
              <p className="text-sm text-gray-500">
                {subtitle}
                {subtitle && lastUpdate && ' • '}
                {lastUpdate && `Last updated: ${lastUpdate}`}
              </p>
            )}
            {containerId && (
              <div className="flex items-center space-x-2 mt-2">
                <Server className="w-4 h-4 text-blue-600" />
                <span className="text-sm text-blue-700">
                  Connected to: {containerId}
                </span>
                <div className="flex items-center space-x-1">
                  <div className={cn(
                    "w-2 h-2 rounded-full",
                    statusMap[containerStatus].color,
                    containerStatus === 'live' && 'animate-pulse'
                  )} />
                  <span className="text-xs text-gray-600">
                    {statusMap[containerStatus].text}
                  </span>
                </div>
              </div>
            )}
          </div>
        </div>

        {(actions || dataCount !== undefined) && (
          <div className="flex items-center space-x-3">
            {dataCount !== undefined && (
              <div className="px-3 py-1.5 bg-gray-100 rounded-lg text-sm text-gray-600">
                {dataCount}
              </div>
            )}
            {actions}
          </div>
        )}
      </div>

      {tabs && tabs.length > 0 && (
        <div className="flex space-x-1 bg-gray-100 p-1 rounded-lg">
          {tabs.map(tab => {
            const TabIcon = tab.icon;
            return (
              <button
                key={tab.key}
                onClick={() => onTabChange?.(tab.key)}
                className={cn(
                  "flex-1 flex items-center justify-center space-x-2 py-2 px-4 rounded-lg transition-all",
                  activeTab === tab.key
                    ? "bg-white text-primary-600 shadow-sm"
                    : "text-gray-600 hover:text-gray-900"
                )}
              >
                {TabIcon && <TabIcon className="w-4 h-4" />}
                <span className="font-medium">{tab.label}</span>
              </button>
            );
          })}
        </div>
      )}

      {children}
    </div>
  );
};
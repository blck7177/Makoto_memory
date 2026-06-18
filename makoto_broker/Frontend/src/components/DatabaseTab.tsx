import React from 'react';
import { 
  Database, 
  Users, 
  Hash, 
  CheckCircle, 
  XCircle,
  MessageSquare,
  Zap,
  Layers
} from 'lucide-react';
import { cn } from '../utils/helpers';
import type { DatabaseInfo } from '../types';

interface DatabaseTabProps {
  type: 'conversation' | 'qdrant' | 'mongodb';
  displayName: string;
  info: DatabaseInfo;
  isSelected: boolean;
  onClick: () => void;
}

const DatabaseTab: React.FC<DatabaseTabProps> = ({
  type,
  displayName,
  info,
  isSelected,
  onClick
}) => {
  const getTabIcon = () => {
    switch (type) {
      case 'conversation':
        return <MessageSquare className="w-6 h-6" />;
      case 'qdrant':
        return <Layers className="w-6 h-6" />;
      case 'mongodb':
        return <Database className="w-6 h-6" />;
      default:
        return <Database className="w-6 h-6" />;
    }
  };

  const getTabColor = () => {
    switch (type) {
      case 'conversation':
        return {
          bg: 'bg-green-500',
          border: 'border-green-500',
          text: 'text-green-600',
          bgLight: 'bg-green-50',
          borderLight: 'border-green-200'
        };
      case 'qdrant':
        return {
          bg: 'bg-purple-500',
          border: 'border-purple-500',
          text: 'text-purple-600',
          bgLight: 'bg-purple-50',
          borderLight: 'border-purple-200'
        };
      case 'mongodb':
        return {
          bg: 'bg-blue-500',
          border: 'border-blue-500',
          text: 'text-blue-600',
          bgLight: 'bg-blue-50',
          borderLight: 'border-blue-200'
        };
      default:
        return {
          bg: 'bg-gray-500',
          border: 'border-gray-500',
          text: 'text-gray-600',
          bgLight: 'bg-gray-50',
          borderLight: 'border-gray-200'
        };
    }
  };

  const colors = getTabColor();
  const isHealthy = info.status === 'available';
  const recordCount = info.total_records ?? 0;
  const userCount = info.distinct_users ?? 0;

  return (
    <button
      onClick={onClick}
      className={cn(
        "w-full p-6 rounded-xl border-2 transition-all duration-200 text-left",
        isSelected
          ? `${colors.bg} border-transparent shadow-lg text-white transform scale-105`
          : `bg-white ${colors.borderLight} hover:${colors.bgLight} hover:border-opacity-60 shadow-soft`,
        "focus:outline-none focus:ring-2 focus:ring-opacity-50",
        isSelected ? "focus:ring-white" : `focus:ring-${type === 'conversation' ? 'green' : type === 'mongodb' ? 'blue' : 'purple'}-500`
      )}
    >
      <div className="flex items-center justify-between mb-4">
        <div className="flex items-center space-x-3">
          <div className={cn(
            "w-10 h-10 rounded-lg flex items-center justify-center",
            isSelected ? "bg-white bg-opacity-20" : `${colors.bgLight} ${colors.borderLight} border`
          )}>
            <div className={cn(
              isSelected ? "text-white" : colors.text
            )}>
              {getTabIcon()}
            </div>
          </div>
          <div>
            <h3 className={cn(
              "text-lg font-semibold",
              isSelected ? "text-white" : "text-gray-900"
            )}>
              {displayName}
            </h3>
            <p className={cn(
              "text-sm",
              isSelected ? "text-white text-opacity-90" : "text-gray-500"
            )}>
              {info.description}
            </p>
          </div>
        </div>

        {/* Status Indicator */}
        <div className="flex items-center space-x-2">
          {isHealthy ? (
            <CheckCircle className={cn(
              "w-5 h-5",
              isSelected ? "text-white" : "text-success-500"
            )} />
          ) : (
            <XCircle className={cn(
              "w-5 h-5",
              isSelected ? "text-white" : "text-error-500"
            )} />
          )}
          <span className={cn(
            "text-sm font-medium",
            isSelected 
              ? "text-white"
              : isHealthy 
                ? "text-success-600" 
                : "text-error-600"
          )}>
            {isHealthy ? 'Online' : 'Offline'}
          </span>
        </div>
      </div>

      {/* Statistics Grid */}
      <div className="grid grid-cols-3 gap-4">
        <div className="text-center">
          <div className={cn(
            "text-2xl font-bold",
            isSelected ? "text-white" : "text-gray-900"
          )}>
            {recordCount.toLocaleString()}
          </div>
          <div className={cn(
            "text-xs uppercase tracking-wide",
            isSelected ? "text-white text-opacity-80" : "text-gray-500"
          )}>
            {type === 'qdrant' ? 'Collections' : 'Records'}
          </div>
        </div>

        <div className="text-center">
          <div className={cn(
            "text-2xl font-bold",
            isSelected ? "text-white" : "text-gray-900"
          )}>
            {userCount.toLocaleString()}
          </div>
          <div className={cn(
            "text-xs uppercase tracking-wide",
            isSelected ? "text-white text-opacity-80" : "text-gray-500"
          )}>
            Users
          </div>
        </div>

        <div className="text-center">
          <div className={cn(
            "w-8 h-8 rounded-full flex items-center justify-center mx-auto",
            isSelected ? "bg-white bg-opacity-20" : `${colors.bgLight}`
          )}>
            <Database className={cn(
              "w-4 h-4",
              isSelected ? "text-white" : colors.text
            )} />
          </div>
          <div className={cn(
            "text-xs uppercase tracking-wide mt-1",
            isSelected ? "text-white text-opacity-80" : "text-gray-500"
          )}>
            {info.type}
          </div>
        </div>
      </div>

      {/* Selection Indicator */}
      {isSelected && (
        <div className="mt-4 text-center">
          <div className="w-12 h-1 bg-white bg-opacity-50 rounded-full mx-auto" />
        </div>
      )}
    </button>
  );
};

export default DatabaseTab; 
import React from 'react';
import { Handle, Position } from '@xyflow/react';
import { BookOpen, ChevronDown, ChevronRight, Users } from 'lucide-react';
import { cn } from '../../../utils/helpers';
import type { MemoryNodeData } from '../../../types/memoryGraph';

interface TopicNodeProps {
  data: MemoryNodeData;
  selected: boolean;
}

export const TopicNode: React.FC<TopicNodeProps> = ({ data, selected }) => {
  const isExpanded = data.expanded ?? true;
  
  return (
    <div className={cn(
      "bg-white border-2 rounded-lg shadow-md transition-all duration-200 min-w-48",
      selected 
        ? "border-primary-500 shadow-primary-200 ring-2 ring-primary-200" 
        : "border-gray-200 hover:border-gray-300 hover:shadow-lg"
    )}>
      {/* Header */}
      <div className="bg-gradient-to-r from-blue-500 to-blue-600 text-white p-3 rounded-t-lg">
        <div className="flex items-center space-x-3">
          <div className="w-7 h-7 bg-white/20 rounded-lg flex items-center justify-center">
            <BookOpen className="w-4 h-4" />
          </div>
          <div className="flex-1">
            <div className="text-xs font-medium opacity-90">Topic</div>
            <div className="text-base font-bold truncate">{data.label}</div>
          </div>
          <button className="p-1 hover:bg-white/20 rounded transition-colors">
            {isExpanded ? (
              <ChevronDown className="w-3 h-3" />
            ) : (
              <ChevronRight className="w-3 h-3" />
            )}
          </button>
        </div>
      </div>

      {/* Content */}
      <div className="p-3">
        <div className="text-sm text-gray-600 mb-3 line-clamp-2">
          {data.content}
        </div>
        
        {/* Statistics */}
        <div className="grid grid-cols-2 gap-2 mb-3">
          <div className="bg-gray-50 rounded-md p-2">
            <div className="text-xs text-gray-500">Memories</div>
            <div className="text-base font-semibold text-gray-900">
              {data.childrenIds.length}
            </div>
          </div>
          <div className="bg-gray-50 rounded-md p-2">
            <div className="text-xs text-gray-500">Level</div>
            <div className="text-base font-semibold text-gray-900">
              {data.level}
            </div>
          </div>
        </div>

        {/* Key Entities (show top 3) */}
        {data.entities && (
          <div className="space-y-1">
            {(data.entities.Person?.length || 0) > 0 && (
              <div className="flex items-center space-x-2">
                <div className="w-1.5 h-1.5 bg-blue-500 rounded-full"></div>
                <span className="text-xs text-gray-600 truncate">
                  {data.entities.Person?.slice(0, 2).join(', ')}
                  {(data.entities.Person?.length || 0) > 2 && ` +${(data.entities.Person?.length || 0) - 2}`}
                </span>
              </div>
            )}
            {(data.entities.Emotion?.length || 0) > 0 && (
              <div className="flex items-center space-x-2">
                <div className="w-1.5 h-1.5 bg-red-500 rounded-full"></div>
                <span className="text-xs text-gray-600 truncate">
                  {data.entities.Emotion?.slice(0, 2).join(', ')}
                  {(data.entities.Emotion?.length || 0) > 2 && ` +${(data.entities.Emotion?.length || 0) - 2}`}
                </span>
              </div>
            )}
            {(data.entities.Concept?.length || 0) > 0 && (
              <div className="flex items-center space-x-2">
                <div className="w-1.5 h-1.5 bg-green-500 rounded-full"></div>
                <span className="text-xs text-gray-600 truncate">
                  {data.entities.Concept?.slice(0, 2).join(', ')}
                  {(data.entities.Concept?.length || 0) > 2 && ` +${(data.entities.Concept?.length || 0) - 2}`}
                </span>
              </div>
            )}
            {(data.entities.Tool?.length || 0) > 0 && (
              <div className="flex items-center space-x-2">
                <div className="w-1.5 h-1.5 bg-orange-500 rounded-full"></div>
                <span className="text-xs text-gray-600 truncate">
                  {data.entities.Tool?.slice(0, 2).join(', ')}
                  {(data.entities.Tool?.length || 0) > 2 && ` +${(data.entities.Tool?.length || 0) - 2}`}
                </span>
              </div>
            )}
          </div>
        )}

        {/* Timestamps */}
        {data.createdAt && (
          <div className="mt-2 pt-2 border-t border-gray-100">
            <div className="text-xs text-gray-500">
              {new Date(data.createdAt).toLocaleDateString()}
            </div>
          </div>
        )}
      </div>

      {/* Connection Handles */}
      <Handle
        type="target"
        position={Position.Top}
        id="topic-target"
        className="w-2.5 h-2.5 bg-blue-500 border-2 border-white"
      />
      
      <Handle
        type="source"
        position={Position.Bottom}
        id="topic-source"
        className="w-2.5 h-2.5 bg-blue-500 border-2 border-white"
      />
    </div>
  );
}; 
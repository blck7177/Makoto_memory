import React from 'react';
import { Handle, Position } from '@xyflow/react';
import { Database, ChevronDown, ChevronRight } from 'lucide-react';
import { cn } from '../../../utils/helpers';
import type { MemoryNodeData } from '../../../types/memoryGraph';

interface SchemaNodeProps {
  data: MemoryNodeData;
  selected: boolean;
}

export const SchemaNode: React.FC<SchemaNodeProps> = ({ data, selected }) => {
  const isExpanded = data.expanded ?? true;
  
  return (
    <div className={cn(
      "bg-white border-2 rounded-xl shadow-lg transition-all duration-200 min-w-64",
      selected 
        ? "border-primary-500 shadow-primary-200 ring-2 ring-primary-200" 
        : "border-gray-200 hover:border-gray-300 hover:shadow-xl"
    )}>
      {/* Header */}
      <div className="bg-gradient-to-r from-purple-500 to-purple-600 text-white p-4 rounded-t-xl">
        <div className="flex items-center space-x-3">
          <div className="w-8 h-8 bg-white/20 rounded-lg flex items-center justify-center">
            <Database className="w-5 h-5" />
          </div>
          <div className="flex-1">
            <div className="text-sm font-medium opacity-90">Schema</div>
            <div className="text-lg font-bold truncate">{data.label}</div>
          </div>
          <button className="p-1 hover:bg-white/20 rounded transition-colors">
            {isExpanded ? (
              <ChevronDown className="w-4 h-4" />
            ) : (
              <ChevronRight className="w-4 h-4" />
            )}
          </button>
        </div>
      </div>

      {/* Content */}
      <div className="p-4">
        <div className="text-sm text-gray-600 mb-3 line-clamp-2">
          {data.content}
        </div>
        
        {/* Statistics */}
        <div className="grid grid-cols-2 gap-3 mb-4">
          <div className="bg-gray-50 rounded-lg p-2">
            <div className="text-xs text-gray-500">Topics</div>
            <div className="text-lg font-semibold text-gray-900">
              {data.childrenIds.length}
            </div>
          </div>
          <div className="bg-gray-50 rounded-lg p-2">
            <div className="text-xs text-gray-500">Level</div>
            <div className="text-lg font-semibold text-gray-900">
              {data.level}
            </div>
          </div>
        </div>

        {/* Entity Indicators */}
        {data.entities && (
          <div className="space-y-2">
            {(data.entities.Person?.length || 0) > 0 && (
              <div className="flex items-center space-x-2">
                <div className="w-2 h-2 bg-blue-500 rounded-full"></div>
                <span className="text-xs text-gray-600">
                  {data.entities.Person?.length || 0} person(s)
                </span>
              </div>
            )}
            {(data.entities.Emotion?.length || 0) > 0 && (
              <div className="flex items-center space-x-2">
                <div className="w-2 h-2 bg-red-500 rounded-full"></div>
                <span className="text-xs text-gray-600">
                  {data.entities.Emotion?.length || 0} emotion(s)
                </span>
              </div>
            )}
            {(data.entities.Concept?.length || 0) > 0 && (
              <div className="flex items-center space-x-2">
                <div className="w-2 h-2 bg-green-500 rounded-full"></div>
                <span className="text-xs text-gray-600">
                  {data.entities.Concept?.length || 0} concept(s)
                </span>
              </div>
            )}
            {(data.entities.Tool?.length || 0) > 0 && (
              <div className="flex items-center space-x-2">
                <div className="w-2 h-2 bg-orange-500 rounded-full"></div>
                <span className="text-xs text-gray-600">
                  {data.entities.Tool?.length || 0} tool(s)
                </span>
              </div>
            )}
          </div>
        )}

        {/* Timestamps */}
        {data.createdAt && (
          <div className="mt-3 pt-3 border-t border-gray-100">
            <div className="text-xs text-gray-500">
              Created: {new Date(data.createdAt).toLocaleDateString()}
            </div>
          </div>
        )}
      </div>

      {/* Connection Handles */}
      <Handle
        type="source"
        position={Position.Bottom}
        id="schema-source"
        className="w-3 h-3 bg-purple-500 border-2 border-white"
      />
      
      {data.parentId && (
        <Handle
          type="target"
          position={Position.Top}
          id="schema-target"
          className="w-3 h-3 bg-purple-500 border-2 border-white"
        />
      )}
    </div>
  );
}; 
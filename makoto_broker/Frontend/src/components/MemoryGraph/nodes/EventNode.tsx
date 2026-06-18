import React from 'react';
import { Handle, Position } from '@xyflow/react';
import { Calendar, Clock, MapPin } from 'lucide-react';
import { cn } from '../../../utils/helpers';
import type { MemoryNodeData } from '../../../types/memoryGraph';

interface EventNodeProps {
  data: MemoryNodeData;
  selected: boolean;
}

export const EventNode: React.FC<EventNodeProps> = ({ data, selected }) => {
  const formatTime = (timestamp?: string) => {
    if (!timestamp) return '';
    return new Date(timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
  };

  const formatDate = (timestamp?: string) => {
    if (!timestamp) return '';
    return new Date(timestamp).toLocaleDateString();
  };

  const hasTimeline = (data['start-time-stamp'] && data['start-time-stamp'] !== '') || 
                       (data['end-time-stamp'] && data['end-time-stamp'] !== '');

  return (
    <div className={cn(
      "bg-white border-2 rounded-md shadow-sm transition-all duration-200 min-w-40 max-w-56",
      hasTimeline ? "border-l-4 border-l-yellow-400" : "",
      selected 
        ? "border-primary-500 shadow-primary-100 ring-1 ring-primary-200" 
        : "border-gray-200 hover:border-gray-300 hover:shadow-md"
    )}>
      {/* Header */}
      <div className="bg-gradient-to-r from-amber-500 to-amber-600 text-white p-2 rounded-t-md">
        <div className="flex items-center justify-between">
          <div className="flex items-center space-x-2">
            <div className="w-5 h-5 bg-white/20 rounded flex items-center justify-center">
              {hasTimeline ? (
                <Calendar className="w-3 h-3" />
              ) : (
                <MapPin className="w-3 h-3" />
              )}
            </div>
            <div className="flex-1 min-w-0">
              <div className="text-xs font-medium opacity-90">
                {hasTimeline ? 'Timeline Event' : 'Event'}
              </div>
            </div>
          </div>
          {/* Fact indicator */}
          {data.is_fact && (
            <div className="bg-white/30 px-1.5 py-0.5 rounded text-xs font-medium">
              Fact
            </div>
          )}
        </div>
      </div>

      {/* Content */}
      <div className="p-2">
        <div className="text-sm text-gray-800 font-medium mb-2 line-clamp-3">
          {data.label}
        </div>
        
        {/* Entity Tags (compact) */}
        {data.entities && (
          <div className="flex flex-wrap gap-1 mb-2">
            {data.entities.Person?.slice(0, 2).map((person, index) => (
              <span key={index} className="inline-flex items-center px-1.5 py-0.5 rounded text-xs bg-blue-100 text-blue-700">
                {person.length > 8 ? `${person.slice(0, 8)}...` : person}
              </span>
            ))}
            {data.entities.Emotion?.slice(0, 2).map((emotion, index) => (
              <span key={index} className="inline-flex items-center px-1.5 py-0.5 rounded text-xs bg-red-100 text-red-700">
                {emotion.length > 8 ? `${emotion.slice(0, 8)}...` : emotion}
              </span>
            ))}
            {data.entities.Concept?.slice(0, 1).map((concept, index) => (
              <span key={index} className="inline-flex items-center px-1.5 py-0.5 rounded text-xs bg-green-100 text-green-700">
                {concept.length > 8 ? `${concept.slice(0, 8)}...` : concept}
              </span>
            ))}
            {data.entities.Tool?.slice(0, 1).map((tool, index) => (
              <span key={index} className="inline-flex items-center px-1.5 py-0.5 rounded text-xs bg-orange-100 text-orange-700">
                {tool.length > 8 ? `${tool.slice(0, 8)}...` : tool}
              </span>
            ))}
          </div>
        )}

        {/* Overflow indicator */}
        {data.entities && (
          (data.entities.Person?.length || 0) + (data.entities.Emotion?.length || 0) + 
          (data.entities.Concept?.length || 0) + (data.entities.Tool?.length || 0)) > 6 && (
          <div className="text-xs text-gray-500 mb-2">
            +{((data.entities.Person?.length || 0) + (data.entities.Emotion?.length || 0) + 
               (data.entities.Concept?.length || 0) + (data.entities.Tool?.length || 0)) - 6} more
          </div>
        )}

        {/* Timeline indicator */}
        {hasTimeline && (
          <div className="bg-yellow-50 border border-yellow-200 rounded p-1.5 mb-2">
            <div className="flex items-center space-x-1 text-xs text-yellow-700">
              <Calendar className="w-3 h-3" />
              <span>Timeline Event</span>
            </div>
          </div>
        )}

        {/* Timestamps */}
        <div className="space-y-1">
          {data.logTimestamp && (
            <div className="flex items-center space-x-1 text-xs text-gray-500">
              <Clock className="w-3 h-3" />
              <span>Log: {formatTime(data.logTimestamp)}</span>
            </div>
          )}
          {data['start-time-stamp'] && (
            <div className="flex items-center space-x-1 text-xs text-gray-600 font-medium">
              <Calendar className="w-3 h-3" />
              <span>Start: {formatDate(data['start-time-stamp'])}</span>
            </div>
          )}
          {data['end-time-stamp'] && (
            <div className="flex items-center space-x-1 text-xs text-gray-600 font-medium">
              <Calendar className="w-3 h-3" />
              <span>End: {formatDate(data['end-time-stamp'])}</span>
            </div>
          )}
          {data['time-series-note'] && (
            <div className="text-xs text-gray-500 italic">
              {data['time-series-note']}
            </div>
          )}
        </div>
      </div>

      {/* Connection Handles */}
      <Handle
        type="target"
        position={Position.Top}
        id="event-target"
        className={cn(
          "w-2 h-2 border border-white",
          hasTimeline ? "bg-yellow-500" : "bg-amber-500"
        )}
      />
      
      <Handle
        type="source"
        position={Position.Bottom}
        id="event-source"
        className={cn(
          "w-2 h-2 border border-white",
          hasTimeline ? "bg-yellow-500" : "bg-amber-500"
        )}
      />
    </div>
  );
}; 
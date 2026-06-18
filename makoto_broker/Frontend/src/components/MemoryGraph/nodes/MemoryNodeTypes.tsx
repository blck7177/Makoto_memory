import React from 'react';
import { Handle, Position } from '@xyflow/react';
import { 
  Lightbulb, 
  Target, 
  Heart, 
  Activity, 
  Zap, 
  Sparkles,
  FileSearch,
  Clock,
  Brain
} from 'lucide-react';
import { cn } from '../../../utils/helpers';
import type { MemoryNodeData } from '../../../types/memoryGraph';

interface MemoryNodeProps {
  data: MemoryNodeData;
  selected: boolean;
}

// Common component for entity tags
const EntityTags: React.FC<{ data: MemoryNodeData }> = ({ data }) => {
  if (!data.entities) return null;
  
  return (
    <>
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
      
      {/* Overflow indicator */}
      {((data.entities.Person?.length || 0) + (data.entities.Emotion?.length || 0) + 
        (data.entities.Concept?.length || 0) + (data.entities.Tool?.length || 0)) > 6 && (
        <div className="text-xs text-gray-500 mb-2">
          +{((data.entities.Person?.length || 0) + (data.entities.Emotion?.length || 0) + 
             (data.entities.Concept?.length || 0) + (data.entities.Tool?.length || 0)) - 6} more
        </div>
      )}
    </>
  );
};

// Common component for timestamps
const Timestamps: React.FC<{ data: MemoryNodeData }> = ({ data }) => {
  const formatTime = (timestamp?: string) => {
    if (!timestamp) return '';
    return new Date(timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
  };

  const formatDate = (timestamp?: string) => {
    if (!timestamp) return '';
    return new Date(timestamp).toLocaleDateString();
  };

  return (
    <div className="space-y-1">
      {data.logTimestamp && (
        <div className="flex items-center space-x-1 text-xs text-gray-500">
          <Clock className="w-3 h-3" />
          <span>Log: {formatTime(data.logTimestamp)}</span>
        </div>
      )}
      {data.actualTimestamp && (
        <div className="flex items-center space-x-1 text-xs text-gray-500">
          <Clock className="w-3 h-3" />
          <span>Actual: {formatDate(data.actualTimestamp)}</span>
        </div>
      )}
    </div>
  );
};

// Evidence Node - Information that serves as proof or support
export const EvidenceNode: React.FC<MemoryNodeProps> = ({ data, selected }) => {
  return (
    <div className={cn(
      "bg-white border-2 rounded-md shadow-sm transition-all duration-200 min-w-40 max-w-56",
      selected 
        ? "border-blue-500 shadow-blue-100 ring-1 ring-blue-200" 
        : "border-gray-200 hover:border-gray-300 hover:shadow-md"
    )}>
      <div className="bg-gradient-to-r from-blue-500 to-blue-600 text-white p-2 rounded-t-md">
        <div className="flex items-center justify-between">
          <div className="flex items-center space-x-2">
            <div className="w-5 h-5 bg-white/20 rounded flex items-center justify-center">
              <FileSearch className="w-3 h-3" />
            </div>
            <div className="text-xs font-medium opacity-90">Evidence</div>
          </div>
          {data.is_fact && (
            <div className="bg-white/30 px-1.5 py-0.5 rounded text-xs font-medium">
              Fact
            </div>
          )}
        </div>
      </div>
      <div className="p-2">
        <div className="text-sm text-gray-800 font-medium mb-2 line-clamp-3">
          {data.label}
        </div>
        <EntityTags data={data} />
        <Timestamps data={data} />
      </div>
      <Handle type="target" position={Position.Top} className="w-2 h-2 bg-blue-500 border border-white" />
      <Handle type="source" position={Position.Bottom} className="w-2 h-2 bg-blue-500 border border-white" />
    </div>
  );
};

// Thoughts Node - Cognitive processes and reflections
export const ThoughtsNode: React.FC<MemoryNodeProps> = ({ data, selected }) => {
  return (
    <div className={cn(
      "bg-white border-2 rounded-md shadow-sm transition-all duration-200 min-w-40 max-w-56",
      selected 
        ? "border-purple-500 shadow-purple-100 ring-1 ring-purple-200" 
        : "border-gray-200 hover:border-gray-300 hover:shadow-md"
    )}>
      <div className="bg-gradient-to-r from-purple-500 to-purple-600 text-white p-2 rounded-t-md">
        <div className="flex items-center justify-between">
          <div className="flex items-center space-x-2">
            <div className="w-5 h-5 bg-white/20 rounded flex items-center justify-center">
              <Brain className="w-3 h-3" />
            </div>
            <div className="text-xs font-medium opacity-90">Thoughts</div>
          </div>
          {data.is_fact && (
            <div className="bg-white/30 px-1.5 py-0.5 rounded text-xs font-medium">
              Fact
            </div>
          )}
        </div>
      </div>
      <div className="p-2">
        <div className="text-sm text-gray-800 font-medium mb-2 line-clamp-3">
          {data.label}
        </div>
        <EntityTags data={data} />
        <Timestamps data={data} />
      </div>
      <Handle type="target" position={Position.Top} className="w-2 h-2 bg-purple-500 border border-white" />
      <Handle type="source" position={Position.Bottom} className="w-2 h-2 bg-purple-500 border border-white" />
    </div>
  );
};

// Intentions Node - Goals and purposes
export const IntentionsNode: React.FC<MemoryNodeProps> = ({ data, selected }) => {
  return (
    <div className={cn(
      "bg-white border-2 rounded-md shadow-sm transition-all duration-200 min-w-40 max-w-56",
      selected 
        ? "border-amber-500 shadow-amber-100 ring-1 ring-amber-200" 
        : "border-gray-200 hover:border-gray-300 hover:shadow-md"
    )}>
      <div className="bg-gradient-to-r from-amber-500 to-amber-600 text-white p-2 rounded-t-md">
        <div className="flex items-center justify-between">
          <div className="flex items-center space-x-2">
            <div className="w-5 h-5 bg-white/20 rounded flex items-center justify-center">
              <Target className="w-3 h-3" />
            </div>
            <div className="text-xs font-medium opacity-90">Intentions</div>
          </div>
          {data.is_fact && (
            <div className="bg-white/30 px-1.5 py-0.5 rounded text-xs font-medium">
              Fact
            </div>
          )}
        </div>
      </div>
      <div className="p-2">
        <div className="text-sm text-gray-800 font-medium mb-2 line-clamp-3">
          {data.label}
        </div>
        <EntityTags data={data} />
        <Timestamps data={data} />
      </div>
      <Handle type="target" position={Position.Top} className="w-2 h-2 bg-amber-500 border border-white" />
      <Handle type="source" position={Position.Bottom} className="w-2 h-2 bg-amber-500 border border-white" />
    </div>
  );
};

// Preferences Node - Likes and choices
export const PreferencesNode: React.FC<MemoryNodeProps> = ({ data, selected }) => {
  return (
    <div className={cn(
      "bg-white border-2 rounded-md shadow-sm transition-all duration-200 min-w-40 max-w-56",
      selected 
        ? "border-pink-500 shadow-pink-100 ring-1 ring-pink-200" 
        : "border-gray-200 hover:border-gray-300 hover:shadow-md"
    )}>
      <div className="bg-gradient-to-r from-pink-500 to-pink-600 text-white p-2 rounded-t-md">
        <div className="flex items-center justify-between">
          <div className="flex items-center space-x-2">
            <div className="w-5 h-5 bg-white/20 rounded flex items-center justify-center">
              <Heart className="w-3 h-3" />
            </div>
            <div className="text-xs font-medium opacity-90">Preferences</div>
          </div>
          {data.is_fact && (
            <div className="bg-white/30 px-1.5 py-0.5 rounded text-xs font-medium">
              Fact
            </div>
          )}
        </div>
      </div>
      <div className="p-2">
        <div className="text-sm text-gray-800 font-medium mb-2 line-clamp-3">
          {data.label}
        </div>
        <EntityTags data={data} />
        <Timestamps data={data} />
      </div>
      <Handle type="target" position={Position.Top} className="w-2 h-2 bg-pink-500 border border-white" />
      <Handle type="source" position={Position.Bottom} className="w-2 h-2 bg-pink-500 border border-white" />
    </div>
  );
};

// Habits Node - Repeated behaviors and patterns
export const HabitsNode: React.FC<MemoryNodeProps> = ({ data, selected }) => {
  return (
    <div className={cn(
      "bg-white border-2 rounded-md shadow-sm transition-all duration-200 min-w-40 max-w-56",
      selected 
        ? "border-teal-500 shadow-teal-100 ring-1 ring-teal-200" 
        : "border-gray-200 hover:border-gray-300 hover:shadow-md"
    )}>
      <div className="bg-gradient-to-r from-teal-500 to-teal-600 text-white p-2 rounded-t-md">
        <div className="flex items-center justify-between">
          <div className="flex items-center space-x-2">
            <div className="w-5 h-5 bg-white/20 rounded flex items-center justify-center">
              <Activity className="w-3 h-3" />
            </div>
            <div className="text-xs font-medium opacity-90">Habits</div>
          </div>
          {data.is_fact && (
            <div className="bg-white/30 px-1.5 py-0.5 rounded text-xs font-medium">
              Fact
            </div>
          )}
        </div>
      </div>
      <div className="p-2">
        <div className="text-sm text-gray-800 font-medium mb-2 line-clamp-3">
          {data.label}
        </div>
        <EntityTags data={data} />
        <Timestamps data={data} />
      </div>
      <Handle type="target" position={Position.Top} className="w-2 h-2 bg-teal-500 border border-white" />
      <Handle type="source" position={Position.Bottom} className="w-2 h-2 bg-teal-500 border border-white" />
    </div>
  );
};

// Capabilities Node - Skills and abilities
export const CapabilitiesNode: React.FC<MemoryNodeProps> = ({ data, selected }) => {
  return (
    <div className={cn(
      "bg-white border-2 rounded-md shadow-sm transition-all duration-200 min-w-40 max-w-56",
      selected 
        ? "border-indigo-500 shadow-indigo-100 ring-1 ring-indigo-200" 
        : "border-gray-200 hover:border-gray-300 hover:shadow-md"
    )}>
      <div className="bg-gradient-to-r from-indigo-500 to-indigo-600 text-white p-2 rounded-t-md">
        <div className="flex items-center justify-between">
          <div className="flex items-center space-x-2">
            <div className="w-5 h-5 bg-white/20 rounded flex items-center justify-center">
              <Zap className="w-3 h-3" />
            </div>
            <div className="text-xs font-medium opacity-90">Capabilities</div>
          </div>
          {data.is_fact && (
            <div className="bg-white/30 px-1.5 py-0.5 rounded text-xs font-medium">
              Fact
            </div>
          )}
        </div>
      </div>
      <div className="p-2">
        <div className="text-sm text-gray-800 font-medium mb-2 line-clamp-3">
          {data.label}
        </div>
        <EntityTags data={data} />
        <Timestamps data={data} />
      </div>
      <Handle type="target" position={Position.Top} className="w-2 h-2 bg-indigo-500 border border-white" />
      <Handle type="source" position={Position.Bottom} className="w-2 h-2 bg-indigo-500 border border-white" />
    </div>
  );
};

// Desires Node - Wants and wishes
export const DesiresNode: React.FC<MemoryNodeProps> = ({ data, selected }) => {
  return (
    <div className={cn(
      "bg-white border-2 rounded-md shadow-sm transition-all duration-200 min-w-40 max-w-56",
      selected 
        ? "border-rose-500 shadow-rose-100 ring-1 ring-rose-200" 
        : "border-gray-200 hover:border-gray-300 hover:shadow-md"
    )}>
      <div className="bg-gradient-to-r from-rose-500 to-rose-600 text-white p-2 rounded-t-md">
        <div className="flex items-center justify-between">
          <div className="flex items-center space-x-2">
            <div className="w-5 h-5 bg-white/20 rounded flex items-center justify-center">
              <Sparkles className="w-3 h-3" />
            </div>
            <div className="text-xs font-medium opacity-90">Desires</div>
          </div>
          {data.is_fact && (
            <div className="bg-white/30 px-1.5 py-0.5 rounded text-xs font-medium">
              Fact
            </div>
          )}
        </div>
      </div>
      <div className="p-2">
        <div className="text-sm text-gray-800 font-medium mb-2 line-clamp-3">
          {data.label}
        </div>
        <EntityTags data={data} />
        <Timestamps data={data} />
      </div>
      <Handle type="target" position={Position.Top} className="w-2 h-2 bg-rose-500 border border-white" />
      <Handle type="source" position={Position.Bottom} className="w-2 h-2 bg-rose-500 border border-white" />
    </div>
  );
};
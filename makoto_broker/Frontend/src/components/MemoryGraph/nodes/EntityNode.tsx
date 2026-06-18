import React from 'react';
import { Handle, Position } from '@xyflow/react';
import { User, Heart, Brain, Wrench } from 'lucide-react';
import { cn } from '../../../utils/helpers';
import type { MemoryNodeData } from '../../../types/memoryGraph';

interface EntityNodeProps {
  data: MemoryNodeData;
  selected: boolean;
}

const ENTITY_CONFIGS = {
  person: {
    icon: User,
    bgColor: 'bg-blue-50',
    borderColor: 'border-blue-200',
    textColor: 'text-blue-800',
    iconColor: 'text-blue-600',
    selectedBorderColor: 'border-blue-500',
    gradientFrom: 'from-blue-500',
    gradientTo: 'to-blue-600',
  },
  emotion: {
    icon: Heart,
    bgColor: 'bg-red-50',
    borderColor: 'border-red-200',
    textColor: 'text-red-800',
    iconColor: 'text-red-600',
    selectedBorderColor: 'border-red-500',
    gradientFrom: 'from-red-500',
    gradientTo: 'to-red-600',
  },
  concept: {
    icon: Brain,
    bgColor: 'bg-green-50',
    borderColor: 'border-green-200',
    textColor: 'text-green-800',
    iconColor: 'text-green-600',
    selectedBorderColor: 'border-green-500',
    gradientFrom: 'from-green-500',
    gradientTo: 'to-green-600',
  },
  tool: {
    icon: Wrench,
    bgColor: 'bg-orange-50',
    borderColor: 'border-orange-200',
    textColor: 'text-orange-800',
    iconColor: 'text-orange-600',
    selectedBorderColor: 'border-orange-500',
    gradientFrom: 'from-orange-500',
    gradientTo: 'to-orange-600',
  },
};

export const EntityNode: React.FC<EntityNodeProps> = ({ data, selected }) => {
  const entityType = data.type as keyof typeof ENTITY_CONFIGS;
  const config = ENTITY_CONFIGS[entityType];
  const IconComponent = config.icon;

  return (
    <div className={cn(
      "bg-white border-2 rounded-lg shadow-sm transition-all duration-200 min-w-24 max-w-32",
      selected
        ? `${config.selectedBorderColor} shadow-md ring-2 ring-opacity-50`
        : `${config.borderColor} hover:shadow-md hover:scale-105`
    )}>
      {/* Header */}
      <div className={cn(
        "text-white p-2 rounded-t-lg",
        `bg-gradient-to-r ${config.gradientFrom} ${config.gradientTo}`
      )}>
        <div className="flex items-center space-x-2">
          <div className="w-5 h-5 bg-white/20 rounded flex items-center justify-center">
            <IconComponent className="w-3 h-3" />
          </div>
          <div className="flex-1 min-w-0">
            <div className="text-xs font-medium opacity-90 capitalize truncate">
              {data.entityType}
            </div>
          </div>
        </div>
      </div>

      {/* Content */}
      <div className={cn("p-2", config.bgColor)}>
        <div className={cn(
          "text-sm font-medium text-center line-clamp-2",
          config.textColor
        )}>
          {data.entityValue || data.label}
        </div>

        {/* Level indicator */}
        <div className="mt-1 text-center">
          <div className="text-xs text-gray-500">
            L{data.level}
          </div>
        </div>
      </div>

      {/* Connection Handle - entities receive connections from memory nodes */}
      <Handle
        type="target"
        position={Position.Top}
        id="entity-target"
        className={cn(
          "w-2 h-2 border border-white",
          config.iconColor.replace('text-', 'bg-')
        )}
      />
      
      {/* Additional connection handles for better connectivity */}
      <Handle
        type="target"
        position={Position.Left}
        id="entity-target-left"
        className={cn(
          "w-2 h-2 border border-white",
          config.iconColor.replace('text-', 'bg-')
        )}
      />
      
      <Handle
        type="target"
        position={Position.Right}
        id="entity-target-right"
        className={cn(
          "w-2 h-2 border border-white",
          config.iconColor.replace('text-', 'bg-')
        )}
      />
    </div>
  );
};

// Individual entity node components for better type safety
export const PersonNode: React.FC<EntityNodeProps> = (props) => (
  <EntityNode {...props} />
);

export const EmotionNode: React.FC<EntityNodeProps> = (props) => (
  <EntityNode {...props} />
);

export const ConceptNode: React.FC<EntityNodeProps> = (props) => (
  <EntityNode {...props} />
);

export const ToolNode: React.FC<EntityNodeProps> = (props) => (
  <EntityNode {...props} />
); 
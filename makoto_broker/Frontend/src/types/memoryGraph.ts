// Memory Graph TypeScript Definitions
// Based on the memory system architecture: Schema → Topic → Situation/Event → Entities

import type { Node, Edge } from '@xyflow/react';

// Base entity types extracted from conversations
export interface MemoryEntity {
  Person: string[];
  Emotion: string[];
  Concept: string[];
  Tool: string[];
}

// Memory node types in the hierarchy
export type MemoryNodeType = 'schema' | 'topic' | 'situation' | 'event' | 
  'evidence' | 'thoughts' | 'intentions' | 'preferences' | 'habits' | 'capabilities' | 'desires' |
  'person' | 'emotion' | 'concept' | 'tool';

// Memory edge types for different relationships
export type MemoryEdgeType = 'default' | 'straight' | 'step' | 'smoothstep';

// Base memory node data structure
export interface MemoryNodeData extends Record<string, unknown> {
  // Core content
  label: string;
  content: string;
  
  // Hierarchy information
  type: MemoryNodeType;
  level: number;
  parentId?: string;
  childrenIds: string[];
  
  // Extracted entities (only for non-entity nodes)
  entities?: MemoryEntity;
  
  // Entity-specific fields (only for entity nodes)
  entityType?: 'Person' | 'Emotion' | 'Concept' | 'Tool';
  entityValue?: string;

  // Perception data (for entity nodes)
  perception?: Array<{
    content: string;
    generated_at: string;
  }>;

  // Timestamps
  logTimestamp?: string;
  actualTimestamp?: string;
  createdAt: string;
  updatedAt: string;
  
  // Additional time-related fields
  'time-series-note'?: string;
  'start-time-stamp'?: string;
  'end-time-stamp'?: string;
  
  // Node type field from new structure
  node_type?: string;
  
  // Fact indicator
  is_fact?: boolean;
  
  // User context
  userId: string;
  
  // Visual properties
  color?: string;
  size?: number;
  expanded?: boolean;
  
  // Metadata
  metadata?: Record<string, any>;
}

// React Flow compatible memory node
export interface MemoryNode extends Node {
  id: string;
  type: MemoryNodeType;
  position: { x: number; y: number };
  data: MemoryNodeData;
  width?: number;
  height?: number;
  selected?: boolean;
  dragging?: boolean;
}

// Memory edge data structure
export interface MemoryEdgeData extends Record<string, unknown> {
  relationshipType: 'hierarchy' | 'reference' | 'similarity'; // Semantic relationship
  label?: string;
  strength?: number; // For similarity edges
  metadata?: Record<string, any>;
}

// React Flow compatible memory edge
export interface MemoryEdge extends Edge {
  id: string;
  source: string;
  target: string;
  type?: MemoryEdgeType;
  data?: MemoryEdgeData;
  animated?: boolean;
  style?: React.CSSProperties;
}

// Graph layout configuration
export interface GraphLayoutConfig {
  type: 'hierarchical' | 'force' | 'circular' | 'dagre';
  direction?: 'TB' | 'BT' | 'LR' | 'RL'; // Top-Bottom, Bottom-Top, Left-Right, Right-Left
  spacing: {
    node: number;
    level: number;
    sibling: number;
  };
  animation: {
    duration: number;
    easing: string;
  };
}

// Filter and search configuration
export interface GraphFilters {
  // Node type filters
  showSchemas: boolean;
  showTopics: boolean;
  showSituations: boolean;
  showEvents: boolean;
  showEntityNodes: boolean; // New filter for entity nodes
  
  // Entity filters
  entityTypes: ('Person' | 'Emotion' | 'Concept' | 'Tool')[];
  entityValues: string[];
  
  // Time filters
  dateRange?: {
    start: string;
    end: string;
  };
  
  // Text search
  searchQuery?: string;
  
  // User filter
  userIds: string[];
}

// Graph statistics
export interface GraphStatistics {
  totalNodes: number;
  nodesByType: Record<MemoryNodeType, number>;
  totalEdges: number;
  edgesByRelationship: Record<'hierarchy' | 'reference' | 'similarity', number>;
  entityCounts: Record<keyof MemoryEntity, number>;
  averageConnections: number;
  maxDepth: number;
  userCount: number;
}

// API request/response types
export interface MemoryGraphRequest {
  userId: string;
  filters?: Partial<GraphFilters>;
  includeStatistics?: boolean;
  layoutConfig?: Partial<GraphLayoutConfig>;
}

export interface MemoryGraphResponse {
  nodes: MemoryNode[];
  edges: MemoryEdge[];
  statistics?: GraphStatistics;
  totalCount: number;
  hasMore: boolean;
  timestamp: string;
}

// User selection for graph
export interface UserInfo {
  id: string;
  name?: string;
  email?: string;
  memoryCount: number;
  lastActivity: string;
}

export interface UsersListResponse {
  users: UserInfo[];
  total: number;
}

// Graph interaction events
export interface NodeClickEvent {
  node: MemoryNode;
  event: React.MouseEvent;
}

export interface EdgeClickEvent {
  edge: MemoryEdge;
  event: React.MouseEvent;
}

export interface GraphViewportChange {
  x: number;
  y: number;
  zoom: number;
}

// Component prop types
export interface MemoryGraphDashboardProps {
  userId?: string;
  initialFilters?: Partial<GraphFilters>;
  height?: number;
  enableMinimap?: boolean;
  enableControls?: boolean;
  onNodeClick?: (event: NodeClickEvent) => void;
  onEdgeClick?: (event: EdgeClickEvent) => void;
  onViewportChange?: (viewport: GraphViewportChange) => void;
} 
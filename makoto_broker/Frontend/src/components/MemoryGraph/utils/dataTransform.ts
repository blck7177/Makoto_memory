import type { 
  MemoryNode, 
  MemoryEdge, 
  MemoryNodeData, 
  MemoryGraphResponse,
  MemoryNodeType,
  MemoryEntity
} from '../../../types/memoryGraph';
import type { DatabaseExtractionResponse } from '../../../types';

// Raw data interfaces (from API responses)
interface RawSchema {
  id: string;
  user_id: string;
  schema_label: string;
  created_at: string;
  updated_at?: string;
}

interface RawTopic {
  id: string;
  user_id: string;
  topic_label: string;
  created_at: string;
  updated_at?: string;
}

interface RawMemoryNode {
  id: string;
  label: string;
  type: MemoryNodeType;
  'log-time-stamp'?: string;
  'actual-time-stamp'?: string;
  'start-time-stamp'?: string;
  'end-time-stamp'?: string;
  'time-series-note'?: string;
  'is_fact'?: boolean;
  'node_type'?: string;
  Person: string[];
  Emotion: string[];
  Concept: string[];
  Tool: string[];
  schema: string;
  topic: string;
}

// New Qdrant record types
interface QdrantSchema {
  record_type: 'schema';
  label: string;
  description?: string;
  node_count?: number;
  topic_count?: number;
  created_at: string;
  updated_at: string;
}

interface QdrantTopic {
  record_type: 'topic';
  label: string;
  schema: string;
  node_count?: number;
  created_at: string;
  updated_at: string;
}

interface QdrantNode {
  record_type: 'node';
  label: string;
  schema: string;
  topic: string;
  node_type?: string;
  Person?: string[];
  Emotion?: string[];
  Concept?: string[];
  Tool?: string[];
  log_time_stamp?: string;
  start_time_stamp?: string;
  end_time_stamp?: string;
  time_series_note?: string;
  is_fact?: boolean;
  has_time_value?: boolean;
  source_conversation_id?: string;
  original_uuid?: string;
  processing_version?: string;
  created_at: string;
  updated_at: string;
}

interface QdrantEntity {
  record_type: 'entity';
  label: string;
  entity_type: 'Person' | 'Emotion' | 'Concept' | 'Tool';
  frequency?: number;
  node_count?: number;
  first_mention?: string;
  last_mention?: string;
  perception?: Array<{
    content: string;
    generated_at: string;
  }>;
  created_at: string;
  updated_at: string;
}

type QdrantRecord = QdrantSchema | QdrantTopic | QdrantNode | QdrantEntity;

interface RawMemoryData {
  schemas: RawSchema[];
  topics: RawTopic[];
  nodes: RawMemoryNode[];
  entities?: QdrantEntity[];
}

/**
 * Transform raw API data into React Flow compatible nodes and edges
 */
export function transformMemoryDataToGraph(
  rawData: RawMemoryData
): { nodes: MemoryNode[]; edges: MemoryEdge[] } {
  const nodes: MemoryNode[] = [];
  const edges: MemoryEdge[] = [];

  // Global entity tracking for deduplication
  const globalEntities = new Map<string, {
    type: string;
    value: string;
    referencedBy: string[];
    perception?: Array<{ content: string; generated_at: string }>;
    created_at?: string;
    updated_at?: string;
  }>();

  // If we have entities from Qdrant, use them (they have perception data)
  if (rawData.entities && rawData.entities.length > 0) {
    rawData.entities.forEach((entity) => {
      const entityKey = `${entity.entity_type}-${entity.label}`;
      globalEntities.set(entityKey, {
        type: entity.entity_type,
        value: entity.label,
        referencedBy: [],
        perception: entity.perception,
        created_at: entity.created_at,
        updated_at: entity.updated_at
      });
    });

    // Then add references from memory nodes
    rawData.nodes.forEach((memoryNode) => {
      Object.entries(memoryNode).forEach(([key, value]) => {
        if (['Person', 'Emotion', 'Concept', 'Tool'].includes(key) && Array.isArray(value)) {
          value.forEach((item: string) => {
            const entityKey = `${key}-${item}`;
            if (globalEntities.has(entityKey)) {
              globalEntities.get(entityKey)!.referencedBy.push(`memory-${memoryNode.id}`);
            }
          });
        }
      });
    });
  } else {
    // Fallback: Collect all entities from nodes for deduplication
    rawData.nodes.forEach((memoryNode) => {
      Object.entries(memoryNode).forEach(([key, value]) => {
        if (['Person', 'Emotion', 'Concept', 'Tool'].includes(key) && Array.isArray(value)) {
          value.forEach((item: string) => {
            const entityKey = `${key}-${item}`;
            if (!globalEntities.has(entityKey)) {
              globalEntities.set(entityKey, {
                type: key,
                value: item,
                referencedBy: []
              });
            }
            globalEntities.get(entityKey)!.referencedBy.push(`memory-${memoryNode.id}`);
          });
        }
      });
    });
  }

  // Count nodes for dynamic radius calculation
  const allSchemas = rawData.schemas;
  const allTopics = rawData.topics;
  const allMemories = rawData.nodes;
  const allEntities = Array.from(globalEntities.entries());

  // Dynamic radius calculation based on node counts
  const NODE_SIZE = 120; // Approximate node width/height
  const MIN_SPACING = 80; // Minimum spacing between nodes
  const CENTER_X = 0;
  const CENTER_Y = 0;

  // Calculate required radius for each circle to fit all nodes comfortably
  function calculateMinRadius(nodeCount: number, nodeSize: number = NODE_SIZE, spacing: number = MIN_SPACING): number {
    if (nodeCount <= 1) return 0;
    
    // Calculate circumference needed: nodeCount * (nodeSize + spacing)
    const requiredCircumference = nodeCount * (nodeSize + spacing);
    
    // Calculate radius from circumference: C = 2πr, so r = C/(2π)
    const minRadius = requiredCircumference / (2 * Math.PI);
    
    // Add some padding
    return Math.max(minRadius, 100);
  }

  const SCHEMA_RADIUS = calculateMinRadius(allSchemas.length, NODE_SIZE * 0.8, MIN_SPACING);
  const TOPIC_RADIUS = Math.max(calculateMinRadius(allTopics.length), SCHEMA_RADIUS + 200);
  const MEMORY_RADIUS = Math.max(calculateMinRadius(allMemories.length), TOPIC_RADIUS + 250);
  const ENTITY_RADIUS = Math.max(calculateMinRadius(allEntities.length, NODE_SIZE * 0.7, MIN_SPACING * 0.8), MEMORY_RADIUS + 300);

  console.log('Dynamic radius calculation:', {
    schemas: allSchemas.length, schemaRadius: SCHEMA_RADIUS,
    topics: allTopics.length, topicRadius: TOPIC_RADIUS,
    memories: allMemories.length, memoryRadius: MEMORY_RADIUS,
    entities: allEntities.length, entityRadius: ENTITY_RADIUS
  });

  // Create entity nodes in outermost circle
  const entityNodes = new Map<string, MemoryNode>();
  
  allEntities.forEach(([entityKey, entityData], index) => {
    const angle = (index / allEntities.length) * 2 * Math.PI;
    const entityX = CENTER_X + Math.cos(angle) * ENTITY_RADIUS;
    const entityY = CENTER_Y + Math.sin(angle) * ENTITY_RADIUS;

    const entityNodeData: MemoryNodeData = {
      label: entityData.value,
      content: entityData.value,
      type: entityData.type.toLowerCase() as MemoryNodeType,
      level: 3,
      childrenIds: [],
      entityType: entityData.type as keyof MemoryEntity,
      entityValue: entityData.value,
      perception: entityData.perception,
      createdAt: entityData.created_at || new Date().toISOString(),
      updatedAt: entityData.updated_at || new Date().toISOString(),
      userId: rawData.schemas[0]?.user_id || 'unknown'
    };

    const entityNode: MemoryNode = {
      id: `entity-${entityKey}`,
      type: entityData.type.toLowerCase() as MemoryNodeType,
      position: { x: entityX, y: entityY },
      data: entityNodeData
    };

    entityNodes.set(entityKey, entityNode);
    nodes.push(entityNode);
  });

  // Create schema nodes in center circle
  allSchemas.forEach((schemaData, schemaIndex) => {
    let schemaX = CENTER_X;
    let schemaY = CENTER_Y;
    
    // If multiple schemas, arrange them in a small circle
    if (allSchemas.length > 1) {
      const schemaAngle = (schemaIndex / allSchemas.length) * 2 * Math.PI;
      schemaX = CENTER_X + Math.cos(schemaAngle) * SCHEMA_RADIUS;
      schemaY = CENTER_Y + Math.sin(schemaAngle) * SCHEMA_RADIUS;
    }

    // Get topics for this schema
    const schemaTopics = allTopics.filter(topic => 
      allMemories.some(memory => memory.schema === schemaData.schema_label && memory.topic === topic.topic_label)
    );

    const schemaNodeData: MemoryNodeData = {
      label: schemaData.schema_label,
      content: schemaData.schema_label,
      type: 'schema',
      level: 0,
      childrenIds: schemaTopics.map(t => `topic-${t.id}`),
      entities: {
        Person: [],
        Emotion: [],
        Concept: [],
        Tool: []
      },
      createdAt: schemaData.created_at,
      updatedAt: schemaData.updated_at || schemaData.created_at,
      userId: schemaData.user_id
    };

    const schemaNode: MemoryNode = {
      id: `schema-${schemaData.id}`,
      type: 'schema',
      position: { x: schemaX, y: schemaY },
      data: schemaNodeData
    };

    nodes.push(schemaNode);
  });

  // Create topic nodes in first circle
  allTopics.forEach((topicData, topicIndex) => {
    const topicAngle = (topicIndex / allTopics.length) * 2 * Math.PI;
    const topicX = CENTER_X + Math.cos(topicAngle) * TOPIC_RADIUS;
    const topicY = CENTER_Y + Math.sin(topicAngle) * TOPIC_RADIUS;

    // Get memories for this topic
    const topicMemories = allMemories.filter(memory => memory.topic === topicData.topic_label);
    
    // Find parent schema
    const parentSchema = allSchemas.find(schema => 
      topicMemories.some(memory => memory.schema === schema.schema_label)
    );

    const topicNodeData: MemoryNodeData = {
      label: topicData.topic_label,
      content: topicData.topic_label,
      type: 'topic',
      level: 1,
      parentId: parentSchema ? `schema-${parentSchema.id}` : undefined,
      childrenIds: topicMemories.map(m => `memory-${m.id}`),
      entities: {
        Person: [],
        Emotion: [],
        Concept: [],
        Tool: []
      },
      createdAt: topicData.created_at,
      updatedAt: topicData.updated_at || topicData.created_at,
      userId: topicData.user_id
    };

    const topicNode: MemoryNode = {
      id: `topic-${topicData.id}`,
      type: 'topic',
      position: { x: topicX, y: topicY },
      data: topicNodeData
    };

    nodes.push(topicNode);

    // Create edge from schema to topic
    if (parentSchema) {
      edges.push({
        id: `edge-schema-${parentSchema.id}-to-topic-${topicData.id}`,
        source: `schema-${parentSchema.id}`,
        target: `topic-${topicData.id}`,
        type: 'smoothstep',
        animated: false,
        style: { 
          stroke: '#0ea5e9',
          strokeWidth: 2
        },
        data: {
          relationshipType: 'hierarchy',
          label: 'includes'
        }
      });
    }
  });

  // Create memory nodes in second circle
  allMemories.forEach((memoryData, memoryIndex) => {
    const memoryAngle = (memoryIndex / allMemories.length) * 2 * Math.PI;
    const memoryX = CENTER_X + Math.cos(memoryAngle) * MEMORY_RADIUS;
    const memoryY = CENTER_Y + Math.sin(memoryAngle) * MEMORY_RADIUS;

    // Find parent topic
    const parentTopic = allTopics.find(topic => topic.topic_label === memoryData.topic);

    const memoryNodeData: MemoryNodeData = {
      label: memoryData.label,
      content: memoryData.label,
      type: memoryData.type,
      level: 2,
      parentId: parentTopic ? `topic-${parentTopic.id}` : undefined,
      childrenIds: [],
      entities: {
        Person: memoryData.Person || [],
        Emotion: memoryData.Emotion || [],
        Concept: memoryData.Concept || [],
        Tool: memoryData.Tool || []
      },
      createdAt: memoryData['log-time-stamp'] || new Date().toISOString(),
      updatedAt: memoryData['actual-time-stamp'] || new Date().toISOString(),
      userId: rawData.schemas[0]?.user_id || 'unknown',
      // Pass through additional fields including time-series-note
      logTimestamp: memoryData['log-time-stamp'],
      actualTimestamp: memoryData['actual-time-stamp'],
      'start-time-stamp': memoryData['start-time-stamp'],
      'end-time-stamp': memoryData['end-time-stamp'],
      'time-series-note': memoryData['time-series-note'],
      'node_type': memoryData['node_type'],
      is_fact: memoryData['is_fact'] || false
    };

    const memoryNode: MemoryNode = {
      id: `memory-${memoryData.id}`,
      type: memoryData.type,
      position: { x: memoryX, y: memoryY },
      data: memoryNodeData
    };

    nodes.push(memoryNode);

    // Create edge from topic to memory
    if (parentTopic) {
      edges.push({
        id: `edge-topic-${parentTopic.id}-to-memory-${memoryData.id}`,
        source: `topic-${parentTopic.id}`,
        target: `memory-${memoryData.id}`,
        type: 'smoothstep',
        animated: false,
        style: { 
          stroke: '#0ea5e9',
          strokeWidth: 2
        },
        data: {
          relationshipType: 'hierarchy',
          label: 'contains'
        }
      });
    }

    // Create edges from memory node to its referenced entities
    Object.entries(memoryNodeData.entities!).forEach(([entityType, entityValues]) => {
      entityValues.forEach((value: string) => {
        const entityKey = `${entityType}-${value}`;
        const entityNode = entityNodes.get(entityKey);
        if (entityNode) {
          edges.push({
            id: `edge-${memoryNode.id}-to-${entityNode.id}`,
            source: memoryNode.id,
            target: entityNode.id,
            type: 'straight',
            animated: false,
            style: { 
              stroke: '#94a3b8',
              strokeWidth: 1,
              strokeDasharray: '3,3'
            },
            data: {
              relationshipType: 'reference',
              label: 'references'
            }
          });
          
          memoryNode.data.childrenIds.push(entityNode.id);
        }
      });
    });
  });

  return { nodes, edges };
}

/**
 * Transform real API data from Qdrant (new structure) into memory graph format
 */
export async function transformRealApiDataToGraph(
  userId: string,
  conversationData: DatabaseExtractionResponse,
  vectorData: DatabaseExtractionResponse | null,
  qdrantData: DatabaseExtractionResponse
): Promise<MemoryGraphResponse> {
  try {
    // All data now comes from Qdrant
    const schemas: RawSchema[] = [];
    const topics: RawTopic[] = [];
    const memoryNodes: RawMemoryNode[] = [];
    const entities: QdrantEntity[] = [];

    console.log('Qdrant data structure:', qdrantData);

    // Parse Qdrant data - all record types are now in Qdrant
    if (qdrantData.data && typeof qdrantData.data === 'object') {
      const userQdrantData = qdrantData.data[userId];
      if (userQdrantData && userQdrantData.points && Array.isArray(userQdrantData.points)) {
        console.log('Processing Qdrant points:', userQdrantData.points.length);
        
        // First pass: separate records by type
        userQdrantData.points.forEach((item: any) => {
          const payload = item.payload;
          if (!payload) return;
          
          // Parse based on record_type
          switch (payload.record_type) {
            case 'schema':
              schemas.push({
                id: item.id || `schema-${schemas.length + 1}`,
                user_id: userId,
                schema_label: payload.label,
                created_at: payload.created_at || new Date().toISOString(),
                updated_at: payload.updated_at
              });
              break;
              
            case 'topic':
              topics.push({
                id: item.id || `topic-${topics.length + 1}`,
                user_id: userId,
                topic_label: payload.label,
                created_at: payload.created_at || new Date().toISOString(),
                updated_at: payload.updated_at,
                // Store schema reference for later linking
                schema: payload.schema
              } as RawTopic & { schema: string });
              break;
              
            case 'node':
              // Map node_type to our memory node type
              let nodeType: MemoryNodeType = 'situation'; // default
              
              // Map the node_type field to our types
              if (payload.node_type) {
                const nodeTypeMap: { [key: string]: MemoryNodeType } = {
                  'Evidence': 'evidence',
                  'Thoughts': 'thoughts',
                  'Intentions': 'intentions',
                  'Preferences': 'preferences',
                  'Habits': 'habits',
                  'Capabilities': 'capabilities',
                  'Desires': 'desires',
                  'Events': 'event',
                  'event': 'event',
                  'situation': 'situation'
                };
                
                nodeType = nodeTypeMap[payload.node_type] || 'situation';
              }
              
              memoryNodes.push({
                id: item.id || `memory-${memoryNodes.length + 1}`,
                label: payload.label,
                type: nodeType,
                'log-time-stamp': payload.log_time_stamp,
                'actual-time-stamp': payload.start_time_stamp || payload.end_time_stamp,
                'start-time-stamp': payload.start_time_stamp,
                'end-time-stamp': payload.end_time_stamp,
                'time-series-note': payload.time_series_note,
                'is_fact': payload.is_fact || false,
                'node_type': payload.node_type, // Keep original node_type for reference
                Person: Array.isArray(payload.Person) ? payload.Person : [],
                Emotion: Array.isArray(payload.Emotion) ? payload.Emotion : [],
                Concept: Array.isArray(payload.Concept) ? payload.Concept : [],
                Tool: Array.isArray(payload.Tool) ? payload.Tool : [],
                schema: payload.schema || '默认分类',
                topic: payload.topic || '默认主题'
              });
              break;
              
            case 'entity':
              entities.push({
                record_type: 'entity',
                label: payload.label,
                entity_type: payload.entity_type as 'Person' | 'Emotion' | 'Concept' | 'Tool',
                frequency: payload.frequency,
                node_count: payload.node_count,
                first_mention: payload.first_mention,
                last_mention: payload.last_mention,
                perception: payload.perception,
                created_at: payload.created_at || new Date().toISOString(),
                updated_at: payload.updated_at || new Date().toISOString()
              });
              break;
              
            default:
              console.warn('Unknown record type:', payload.record_type, payload);
          }
        });
      } else {
        console.log('No Qdrant points found for user:', userId);
      }
    } else {
      console.log('No Qdrant data found');
    }

    // If no data found, provide default structure
    if (schemas.length === 0) {
      schemas.push({
        id: 'default-schema',
        user_id: userId,
        schema_label: '默认分类',
        created_at: new Date().toISOString()
      });
    }

    if (topics.length === 0) {
      topics.push({
        id: 'default-topic',
        user_id: userId,
        topic_label: '默认主题',
        created_at: new Date().toISOString()
      });
    }

    // Transform the data using existing function
    const rawData: RawMemoryData = {
      schemas,
      topics,
      nodes: memoryNodes,
      entities: entities // Pass entities with perception data
    };

    // Transform to graph - entities with perception data will be used
    const { nodes, edges } = transformMemoryDataToGraph(rawData);

    return {
      nodes,
      edges,
      statistics: {
        totalNodes: nodes.length,
        nodesByType: {
          schema: nodes.filter(n => n.type === 'schema').length,
          topic: nodes.filter(n => n.type === 'topic').length,
          situation: nodes.filter(n => n.type === 'situation').length,
          event: nodes.filter(n => n.type === 'event').length,
          person: nodes.filter(n => n.type === 'person').length,
          emotion: nodes.filter(n => n.type === 'emotion').length,
          concept: nodes.filter(n => n.type === 'concept').length,
          tool: nodes.filter(n => n.type === 'tool').length
        },
        totalEdges: edges.length,
        edgesByRelationship: {
          hierarchy: edges.filter(e => e.data?.relationshipType === 'hierarchy').length,
          reference: edges.filter(e => e.data?.relationshipType === 'reference').length,
          similarity: 0
        },
        entityCounts: {
          Person: memoryNodes.reduce((sum, n) => sum + n.Person.length, 0),
          Emotion: memoryNodes.reduce((sum, n) => sum + n.Emotion.length, 0),
          Concept: memoryNodes.reduce((sum, n) => sum + n.Concept.length, 0),
          Tool: memoryNodes.reduce((sum, n) => sum + n.Tool.length, 0)
        },
        averageConnections: edges.length / nodes.length,
        maxDepth: 3,
        userCount: 1
      },
      totalCount: nodes.length,
      hasMore: false,
      timestamp: new Date().toISOString()
    };
  } catch (error) {
    console.error('Error transforming real API data:', error);
    // Fallback to mock data if transformation fails
    return createMockMemoryGraph(userId || 'unknown-user');
  }
}

/**
 * Create mock data for testing
 */
export function createMockMemoryGraph(userId: string): MemoryGraphResponse {
  const mockRawData: RawMemoryData = {
    schemas: [
      {
        id: 'schema-1',
        user_id: userId,
        schema_label: '工作压力',
        created_at: '2024-01-15T10:00:00Z'
      },
      {
        id: 'schema-2',
        user_id: userId,
        schema_label: '人际关系',
        created_at: '2024-01-16T11:00:00Z'
      }
    ],
    topics: [
      {
        id: 'topic-1',
        user_id: userId,
        topic_label: '项目管理挑战',
        created_at: '2024-01-15T10:30:00Z'
      },
      {
        id: 'topic-2',
        user_id: userId,
        topic_label: '团队协作问题',
        created_at: '2024-01-15T11:00:00Z'
      },
      {
        id: 'topic-3',
        user_id: userId,
        topic_label: '朋友聚会',
        created_at: '2024-01-16T11:30:00Z'
      }
    ],
    nodes: [
      {
        id: 'memory-1',
        label: '项目截止日期临近导致焦虑',
        type: 'situation',
        'log-time-stamp': '2024-01-15T14:30:00Z',
        'actual-time-stamp': '2024-01-15T14:00:00Z',
        Person: ['张三', '李四'],
        Emotion: ['焦虑', '压力'],
        Concept: ['项目管理', '时间管理'],
        Tool: ['Trello', 'Slack'],
        schema: '工作压力',
        topic: '项目管理挑战'
      },
      {
        id: 'memory-2',
        label: '团队成员沟通不畅',
        type: 'situation',
        'log-time-stamp': '2024-01-15T15:00:00Z',
        Person: ['王五'],
        Emotion: ['失望', '困惑'],
        Concept: ['沟通技巧', '团队协作'],
        Tool: ['Teams', '邮件'],
        schema: '工作压力',
        topic: '团队协作问题'
      },
      {
        id: 'memory-3',
        label: '项目里程碑完成',
        type: 'event',
        'log-time-stamp': '2024-01-16T09:00:00Z',
        'actual-time-stamp': '2024-01-16T09:00:00Z',
        Person: ['团队'],
        Emotion: ['开心', '成就感'],
        Concept: ['里程碑', '项目进度'],
        Tool: ['Jira'],
        schema: '工作压力',
        topic: '项目管理挑战'
      },
      {
        id: 'memory-4',
        label: '和朋友周末聚餐',
        type: 'event',
        'log-time-stamp': '2024-01-16T12:00:00Z',
        'actual-time-stamp': '2024-01-16T19:00:00Z',
        Person: ['小明', '小红'],
        Emotion: ['快乐', '放松'],
        Concept: ['友谊', '休闲'],
        Tool: ['微信'],
        schema: '人际关系',
        topic: '朋友聚会'
      }
    ]
  };

  const { nodes, edges } = transformMemoryDataToGraph(mockRawData);

  return {
    nodes,
    edges,
    statistics: {
      totalNodes: nodes.length,
      nodesByType: {
        schema: nodes.filter(n => n.type === 'schema').length,
        topic: nodes.filter(n => n.type === 'topic').length,
        situation: nodes.filter(n => n.type === 'situation').length,
        event: nodes.filter(n => n.type === 'event').length,
        person: nodes.filter(n => n.type === 'person').length,
        emotion: nodes.filter(n => n.type === 'emotion').length,
        concept: nodes.filter(n => n.type === 'concept').length,
        tool: nodes.filter(n => n.type === 'tool').length
      },
      totalEdges: edges.length,
              edgesByRelationship: {
          hierarchy: edges.filter(e => e.data?.relationshipType === 'hierarchy').length,
          reference: edges.filter(e => e.data?.relationshipType === 'reference').length,
          similarity: 0
        },
      entityCounts: {
        Person: mockRawData.nodes.reduce((sum, n) => sum + n.Person.length, 0),
        Emotion: mockRawData.nodes.reduce((sum, n) => sum + n.Emotion.length, 0),
        Concept: mockRawData.nodes.reduce((sum, n) => sum + n.Concept.length, 0),
        Tool: mockRawData.nodes.reduce((sum, n) => sum + n.Tool.length, 0)
      },
      averageConnections: edges.length / nodes.length,
      maxDepth: 3,
      userCount: 1
    },
    totalCount: nodes.length,
    hasMore: false,
    timestamp: new Date().toISOString()
  };
}

/**
 * Apply automatic layout to existing nodes
 */
export function applyHierarchicalLayout(
  nodes: MemoryNode[], 
  edges: MemoryEdge[]
): MemoryNode[] {
  // Group nodes by level
  const nodesByLevel = new Map<number, MemoryNode[]>();

  nodes.forEach(node => {
    const level = node.data.level;
    if (!nodesByLevel.has(level)) {
      nodesByLevel.set(level, []);
    }
    nodesByLevel.get(level)!.push(node);
  });

  // Dynamic radius calculation based on actual node counts
  const NODE_SIZE = 120;
  const MIN_SPACING = 80;
  const CENTER_X = 0;
  const CENTER_Y = 0;

  function calculateMinRadius(nodeCount: number, nodeSize: number = NODE_SIZE, spacing: number = MIN_SPACING): number {
    if (nodeCount <= 1) return 0;
    
    const requiredCircumference = nodeCount * (nodeSize + spacing);
    const minRadius = requiredCircumference / (2 * Math.PI);
    
    return Math.max(minRadius, 100);
  }

  const schemaNodes = nodesByLevel.get(0) || [];
  const topicNodes = nodesByLevel.get(1) || [];
  const memoryNodes = nodesByLevel.get(2) || [];
  const entityNodes = nodesByLevel.get(3) || [];

  const SCHEMA_RADIUS = calculateMinRadius(schemaNodes.length, NODE_SIZE * 0.8, MIN_SPACING);
  const TOPIC_RADIUS = Math.max(calculateMinRadius(topicNodes.length), SCHEMA_RADIUS + 200);
  const MEMORY_RADIUS = Math.max(calculateMinRadius(memoryNodes.length), TOPIC_RADIUS + 250);
  const ENTITY_RADIUS = Math.max(calculateMinRadius(entityNodes.length, NODE_SIZE * 0.7, MIN_SPACING * 0.8), MEMORY_RADIUS + 300);

  console.log('Dynamic layout radius calculation:', {
    schemas: schemaNodes.length, schemaRadius: SCHEMA_RADIUS,
    topics: topicNodes.length, topicRadius: TOPIC_RADIUS,
    memories: memoryNodes.length, memoryRadius: MEMORY_RADIUS,
    entities: entityNodes.length, entityRadius: ENTITY_RADIUS
  });

  const layoutedNodes: MemoryNode[] = [];

  // Process each level in concentric circles
  Array.from(nodesByLevel.keys()).sort().forEach(level => {
    const levelNodes = nodesByLevel.get(level)!;

    if (level === 0) {
      // Schema level (level 0) - center or small circle for multiple schemas
      levelNodes.forEach((node, index) => {
        let schemaX = CENTER_X;
        let schemaY = CENTER_Y;
        
        if (levelNodes.length > 1) {
          const schemaAngle = (index / levelNodes.length) * 2 * Math.PI;
          schemaX = CENTER_X + Math.cos(schemaAngle) * SCHEMA_RADIUS;
          schemaY = CENTER_Y + Math.sin(schemaAngle) * SCHEMA_RADIUS;
        }
        
        layoutedNodes.push({
          ...node,
          position: { x: schemaX, y: schemaY }
        });
      });
    } else if (level === 1) {
      // Topic level (level 1) - first circle, all topics distributed evenly
      levelNodes.forEach((node, index) => {
        const topicAngle = (index / levelNodes.length) * 2 * Math.PI;
        const topicX = CENTER_X + Math.cos(topicAngle) * TOPIC_RADIUS;
        const topicY = CENTER_Y + Math.sin(topicAngle) * TOPIC_RADIUS;
        
        layoutedNodes.push({
          ...node,
          position: { x: topicX, y: topicY }
        });
      });
    } else if (level === 2) {
      // Memory level (level 2) - second circle, all memories distributed evenly
      levelNodes.forEach((node, index) => {
        const memoryAngle = (index / levelNodes.length) * 2 * Math.PI;
        const memoryX = CENTER_X + Math.cos(memoryAngle) * MEMORY_RADIUS;
        const memoryY = CENTER_Y + Math.sin(memoryAngle) * MEMORY_RADIUS;
        
        layoutedNodes.push({
          ...node,
          position: { x: memoryX, y: memoryY }
        });
      });
    } else if (level === 3) {
      // Entity level (level 3) - outermost circle, all entities distributed evenly
      levelNodes.forEach((node, index) => {
        const angle = (index / levelNodes.length) * 2 * Math.PI;
        const entityX = CENTER_X + Math.cos(angle) * ENTITY_RADIUS;
        const entityY = CENTER_Y + Math.sin(angle) * ENTITY_RADIUS;
        
        layoutedNodes.push({
          ...node,
          position: { x: entityX, y: entityY }
        });
      });
    }
  });

  return layoutedNodes;
} 
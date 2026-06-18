import React, { useState, useCallback, useMemo } from 'react';
import {
  ReactFlow,
  Controls,
  MiniMap,
  Background,
  BackgroundVariant,
  Handle,
  Position,
  useNodesState,
  useEdgesState,
  Panel,
} from '@xyflow/react';
import type { Node, Edge, NodeProps } from '@xyflow/react';
import '@xyflow/react/dist/style.css';
import {
  Brain,
  Search,
  Gavel,
  GitBranch,
  Zap,
  MessageSquare,
  FileText,
  ChevronRight,
  Info,
  Play,
  Layers,
  Eye,
  Clock,
  Activity,
} from 'lucide-react';
import { cn } from '../utils/helpers';
import type { GraphNode, GraphState } from '../types/makotoGraph';

// Custom Node Components
const MemoryNode: React.FC<NodeProps> = ({ data, selected }) => {
  const [showDetails, setShowDetails] = useState(false);
  
  return (
    <div className={cn(
      "bg-white border-2 rounded-lg shadow-lg transition-all duration-200 min-w-[200px]",
      selected ? "border-blue-500 shadow-blue-200" : "border-blue-300"
    )}>
      <Handle type="target" position={Position.Top} className="w-3 h-3" />
      
      <div className="bg-gradient-to-r from-blue-500 to-blue-600 text-white p-3 rounded-t-lg">
        <div className="flex items-center justify-between">
          <div className="flex items-center space-x-2">
            <Search className="w-5 h-5" />
            <span className="font-semibold">{data.label}</span>
          </div>
          <button
            onClick={() => setShowDetails(!showDetails)}
            className="p-1 hover:bg-white/20 rounded"
          >
            <Info className="w-4 h-4" />
          </button>
        </div>
      </div>
      
      <div className="p-3">
        <p className="text-sm text-gray-600 mb-2">{data.description}</p>
        {showDetails && (
          <div className="mt-3 pt-3 border-t border-gray-200 text-xs space-y-1">
            <div className="font-semibold text-gray-700">State Output:</div>
            <div className="bg-gray-50 p-2 rounded font-mono">
              <div>• memory_context: MemoryContext[]</div>
              <div>• retrieval_metadata: Object</div>
              <div>• performance: NodePerformance</div>
            </div>
          </div>
        )}
      </div>
      
      <Handle type="source" position={Position.Bottom} className="w-3 h-3" />
    </div>
  );
};

const JudgeNode: React.FC<NodeProps> = ({ data, selected }) => {
  const [showDetails, setShowDetails] = useState(false);
  
  return (
    <div className={cn(
      "bg-white border-2 rounded-lg shadow-lg transition-all duration-200 min-w-[200px]",
      selected ? "border-purple-500 shadow-purple-200" : "border-purple-300"
    )}>
      <Handle type="target" position={Position.Top} className="w-3 h-3" />
      
      <div className="bg-gradient-to-r from-purple-500 to-purple-600 text-white p-3 rounded-t-lg">
        <div className="flex items-center justify-between">
          <div className="flex items-center space-x-2">
            <Gavel className="w-5 h-5" />
            <span className="font-semibold">{data.label}</span>
          </div>
          <button
            onClick={() => setShowDetails(!showDetails)}
            className="p-1 hover:bg-white/20 rounded"
          >
            <Info className="w-4 h-4" />
          </button>
        </div>
      </div>
      
      <div className="p-3">
        <p className="text-sm text-gray-600 mb-2">{data.description}</p>
        <div className="flex flex-wrap gap-1 mt-2">
          {['chat', 'knowledge', 'task', 'personal_opinion', 'clarify'].map(type => (
            <span key={type} className="px-2 py-0.5 bg-purple-100 text-purple-700 rounded text-xs">
              {type}
            </span>
          ))}
        </div>
        {showDetails && (
          <div className="mt-3 pt-3 border-t border-gray-200 text-xs space-y-1">
            <div className="font-semibold text-gray-700">Intent Types:</div>
            <div className="bg-gray-50 p-2 rounded">
              <div>• chat: 闲聊对话</div>
              <div>• knowledge: 知识问答</div>
              <div>• task: 任务执行</div>
              <div>• personal_opinion: 个人观点</div>
              <div>• clarify: 需要澄清</div>
            </div>
          </div>
        )}
      </div>
      
      <Handle type="source" position={Position.Bottom} className="w-3 h-3" />
    </div>
  );
};

const TaskSubgraphNode: React.FC<NodeProps> = ({ data, selected }) => {
  const [expanded, setExpanded] = useState(false);
  
  return (
    <div className={cn(
      "bg-white border-2 rounded-lg shadow-lg transition-all duration-200",
      selected ? "border-green-500 shadow-green-200" : "border-green-300",
      expanded ? "min-w-[400px]" : "min-w-[200px]"
    )}>
      <Handle type="target" position={Position.Top} className="w-3 h-3" />
      
      <div className="bg-gradient-to-r from-green-500 to-green-600 text-white p-3 rounded-t-lg">
        <div className="flex items-center justify-between">
          <div className="flex items-center space-x-2">
            <GitBranch className="w-5 h-5" />
            <span className="font-semibold">{data.label}</span>
          </div>
          <button
            onClick={() => setExpanded(!expanded)}
            className="p-1 hover:bg-white/20 rounded"
          >
            <Layers className="w-4 h-4" />
          </button>
        </div>
      </div>
      
      <div className="p-3">
        <p className="text-sm text-gray-600 mb-2">{data.description}</p>
        {expanded && (
          <div className="mt-3 pt-3 border-t border-gray-200">
            <div className="text-sm font-semibold text-gray-700 mb-2">Subgraph Flow:</div>
            <div className="space-y-2">
              <div className="flex items-center space-x-2">
                <div className="w-8 h-8 bg-green-100 rounded flex items-center justify-center">
                  <Play className="w-4 h-4 text-green-600" />
                </div>
                <div className="text-xs">
                  <div className="font-semibold">task_entry</div>
                  <div className="text-gray-500">Create task_id & response_id</div>
                </div>
              </div>
              
              <div className="flex items-center space-x-2">
                <div className="w-8 h-8 bg-green-100 rounded flex items-center justify-center">
                  <Zap className="w-4 h-4 text-green-600" />
                </div>
                <div className="text-xs">
                  <div className="font-semibold">task_parallel</div>
                  <div className="text-gray-500">Immediate response + Analysis</div>
                </div>
              </div>
              
              <div className="flex items-center space-x-2">
                <div className="w-8 h-8 bg-green-100 rounded flex items-center justify-center">
                  <Activity className="w-4 h-4 text-green-600" />
                </div>
                <div className="text-xs">
                  <div className="font-semibold">task_execution</div>
                  <div className="text-gray-500">Execute identified tasks</div>
                </div>
              </div>
              
              <div className="flex items-center space-x-2">
                <div className="w-8 h-8 bg-green-100 rounded flex items-center justify-center">
                  <FileText className="w-4 h-4 text-green-600" />
                </div>
                <div className="text-xs">
                  <div className="font-semibold">task_summary</div>
                  <div className="text-gray-500">Summarize results</div>
                </div>
              </div>
            </div>
          </div>
        )}
      </div>
      
      <Handle type="source" position={Position.Bottom} className="w-3 h-3" />
    </div>
  );
};

const EgoNode: React.FC<NodeProps> = ({ data, selected }) => {
  const [showDetails, setShowDetails] = useState(false);
  
  return (
    <div className={cn(
      "bg-white border-2 rounded-lg shadow-lg transition-all duration-200 min-w-[250px]",
      selected ? "border-orange-500 shadow-orange-200" : "border-orange-300"
    )}>
      <Handle type="target" position={Position.Top} className="w-3 h-3" />
      
      <div className="bg-gradient-to-r from-orange-500 to-orange-600 text-white p-3 rounded-t-lg">
        <div className="flex items-center justify-between">
          <div className="flex items-center space-x-2">
            <Brain className="w-5 h-5" />
            <span className="font-semibold">{data.label}</span>
          </div>
          <button
            onClick={() => setShowDetails(!showDetails)}
            className="p-1 hover:bg-white/20 rounded"
          >
            <Info className="w-4 h-4" />
          </button>
        </div>
      </div>
      
      <div className="p-3">
        <p className="text-sm text-gray-600 mb-2">{data.description}</p>
        <div className="mt-2">
          <div className="text-xs font-semibold text-gray-700 mb-1">Parallel Execution:</div>
          <div className="flex space-x-2">
            <div className="flex-1 bg-orange-50 p-2 rounded text-xs text-center">
              <Brain className="w-4 h-4 mx-auto mb-1 text-orange-600" />
              <div>Rational</div>
            </div>
            <div className="flex-1 bg-orange-50 p-2 rounded text-xs text-center">
              <Search className="w-4 h-4 mx-auto mb-1 text-orange-600" />
              <div>Memory</div>
            </div>
            <div className="flex-1 bg-orange-50 p-2 rounded text-xs text-center">
              <Eye className="w-4 h-4 mx-auto mb-1 text-orange-600" />
              <div>Preconscious</div>
            </div>
          </div>
        </div>
        {showDetails && (
          <div className="mt-3 pt-3 border-t border-gray-200 text-xs space-y-1">
            <div className="font-semibold text-gray-700">Sequential After Parallel:</div>
            <div className="bg-gray-50 p-2 rounded">
              <div>→ followup_node (思考生成)</div>
              <div>→ response_node (响应生成)</div>
            </div>
          </div>
        )}
      </div>
      
      <Handle type="source" position={Position.Bottom} className="w-3 h-3" />
    </div>
  );
};

const ConditionalNode: React.FC<NodeProps> = ({ data }) => {
  return (
    <div className="bg-yellow-50 border-2 border-yellow-300 rounded-lg p-3 min-w-[150px]">
      <Handle type="target" position={Position.Top} className="w-3 h-3" />
      <div className="flex items-center justify-center space-x-2">
        <GitBranch className="w-4 h-4 text-yellow-600" />
        <span className="text-sm font-semibold text-yellow-700">{data.label}</span>
      </div>
      {data.conditions && (
        <div className="mt-2 text-xs space-y-1">
          {data.conditions.map((cond: any, idx: number) => (
            <div key={idx} className="text-gray-600">
              {cond.condition} → {cond.target}
            </div>
          ))}
        </div>
      )}
      <Handle type="source" position={Position.Bottom} className="w-3 h-3" />
    </div>
  );
};

const EndNode: React.FC<NodeProps> = ({ data }) => {
  return (
    <div className="bg-gray-100 border-2 border-gray-400 rounded-lg p-3 min-w-[100px]">
      <Handle type="target" position={Position.Top} className="w-3 h-3" />
      <div className="flex items-center justify-center">
        <span className="text-sm font-bold text-gray-700">{data.label}</span>
      </div>
    </div>
  );
};

// Node type mapping
const nodeTypes = {
  memory: MemoryNode,
  judge: JudgeNode,
  task: TaskSubgraphNode,
  ego: EgoNode,
  conditional: ConditionalNode,
  output: EndNode,
};

// Initial nodes and edges
const initialNodes: Node[] = [
  {
    id: 'memory',
    type: 'memory',
    position: { x: 400, y: 50 },
    data: {
      label: 'Memory Retrieval',
      description: 'Retrieves relevant context from conversation history',
    },
  },
  {
    id: 'judge',
    type: 'judge',
    position: { x: 400, y: 200 },
    data: {
      label: 'Judge Node',
      description: 'Analyzes user intent and determines routing',
    },
  },
  {
    id: 'router',
    type: 'conditional',
    position: { x: 400, y: 350 },
    data: {
      label: 'Intent Router',
      conditions: [
        { condition: 'if task', target: 'Task Subgraph' },
        { condition: 'else', target: 'Ego Node' },
      ],
    },
  },
  {
    id: 'task_subgraph',
    type: 'task',
    position: { x: 200, y: 450 },
    data: {
      label: 'Task Subgraph',
      description: 'Handles task execution with immediate response',
    },
  },
  {
    id: 'ego',
    type: 'ego',
    position: { x: 400, y: 600 },
    data: {
      label: 'Ego Node',
      description: 'Coordinates parallel processing and response generation',
    },
  },
  {
    id: 'end',
    type: 'output',
    position: { x: 400, y: 750 },
    data: {
      label: 'END',
    },
  },
];

const initialEdges: Edge[] = [
  {
    id: 'e1',
    source: 'memory',
    target: 'judge',
    animated: true,
  },
  {
    id: 'e2',
    source: 'judge',
    target: 'router',
    animated: true,
  },
  {
    id: 'e3',
    source: 'router',
    target: 'task_subgraph',
    label: 'intent=task',
    type: 'smoothstep',
    animated: true,
    style: { stroke: '#10b981' },
  },
  {
    id: 'e4',
    source: 'router',
    target: 'ego',
    label: 'other intents',
    type: 'smoothstep',
    animated: true,
    style: { stroke: '#f97316' },
  },
  {
    id: 'e5',
    source: 'task_subgraph',
    target: 'ego',
    animated: true,
  },
  {
    id: 'e6',
    source: 'ego',
    target: 'end',
    animated: true,
  },
];

export const MakotoGraphStructure: React.FC = () => {
  const [nodes, setNodes, onNodesChange] = useNodesState(initialNodes);
  const [edges, setEdges, onEdgesChange] = useEdgesState(initialEdges);
  const [selectedNode, setSelectedNode] = useState<Node | null>(null);

  const onNodeClick = useCallback((event: React.MouseEvent, node: Node) => {
    setSelectedNode(node);
  }, []);

  return (
    <div className="bg-white rounded-lg shadow-lg">
      <div className="border-b border-gray-200 p-4">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-xl font-semibold text-gray-900">Makoto v5 Graph Structure</h2>
            <p className="text-sm text-gray-500 mt-1">
              Interactive visualization of the LangGraph execution flow
            </p>
          </div>
          <div className="flex items-center space-x-2">
            <div className="flex items-center space-x-1 text-sm">
              <div className="w-3 h-3 bg-blue-500 rounded"></div>
              <span className="text-gray-600">Memory</span>
            </div>
            <div className="flex items-center space-x-1 text-sm">
              <div className="w-3 h-3 bg-purple-500 rounded"></div>
              <span className="text-gray-600">Analysis</span>
            </div>
            <div className="flex items-center space-x-1 text-sm">
              <div className="w-3 h-3 bg-green-500 rounded"></div>
              <span className="text-gray-600">Task</span>
            </div>
            <div className="flex items-center space-x-1 text-sm">
              <div className="w-3 h-3 bg-orange-500 rounded"></div>
              <span className="text-gray-600">Response</span>
            </div>
          </div>
        </div>
      </div>
      
      <div style={{ height: '700px' }}>
        <ReactFlow
          nodes={nodes}
          edges={edges}
          onNodesChange={onNodesChange}
          onEdgesChange={onEdgesChange}
          onNodeClick={onNodeClick}
          nodeTypes={nodeTypes}
          fitView
          attributionPosition="bottom-left"
        >
          <Background variant={BackgroundVariant.Dots} gap={12} size={1} />
          <Controls />
          <MiniMap 
            nodeColor={(node) => {
              switch (node.type) {
                case 'memory': return '#3b82f6';
                case 'judge': return '#a855f7';
                case 'task': return '#10b981';
                case 'ego': return '#f97316';
                case 'conditional': return '#eab308';
                default: return '#6b7280';
              }
            }}
            pannable
            zoomable
          />
          
          {selectedNode && (
            <Panel position="top-right" className="bg-white p-4 rounded-lg shadow-lg max-w-sm">
              <h3 className="font-semibold text-gray-900 mb-2">Node Details</h3>
              <div className="space-y-2 text-sm">
                <div>
                  <span className="font-medium text-gray-700">ID:</span>{' '}
                  <span className="font-mono text-gray-600">{selectedNode.id}</span>
                </div>
                <div>
                  <span className="font-medium text-gray-700">Type:</span>{' '}
                  <span className="text-gray-600">{selectedNode.type}</span>
                </div>
                <div>
                  <span className="font-medium text-gray-700">Position:</span>{' '}
                  <span className="text-gray-600">
                    ({Math.round(selectedNode.position.x)}, {Math.round(selectedNode.position.y)})
                  </span>
                </div>
              </div>
            </Panel>
          )}
        </ReactFlow>
      </div>
      
      <div className="border-t border-gray-200 p-4">
        <div className="grid grid-cols-2 gap-4 text-sm">
          <div>
            <h3 className="font-semibold text-gray-900 mb-2">Graph Execution Flow</h3>
            <ol className="space-y-1 text-gray-600">
              <li>1. Memory Retrieval - Get conversation context</li>
              <li>2. Judge Node - Analyze intent (5 types)</li>
              <li>3. Conditional Routing based on intent</li>
              <li>4. Task Subgraph (if task) or direct to Ego</li>
              <li>5. Ego Node - Parallel processing + response</li>
              <li>6. END - Complete execution</li>
            </ol>
          </div>
          <div>
            <h3 className="font-semibold text-gray-900 mb-2">Key Features</h3>
            <ul className="space-y-1 text-gray-600">
              <li>• Click nodes to see details</li>
              <li>• Expand subgraphs for internal flow</li>
              <li>• Color-coded by function type</li>
              <li>• Animated edges show data flow</li>
              <li>• Mini-map for navigation</li>
              <li>• Zoom and pan controls</li>
            </ul>
          </div>
        </div>
      </div>
    </div>
  );
};
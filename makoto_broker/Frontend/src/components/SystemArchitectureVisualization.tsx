import React, { useState, useEffect, useCallback, useMemo, useRef } from 'react';
import {
  Network,
  Server,
  Monitor,
  Brain,
  RefreshCw,
  Filter,
  Maximize2,
  X,
  Loader,
  Database,
  Cloud,
  ChevronDown,
  Eye,
  EyeOff,
  Info,
  HardDrive,
  Users,
  ZoomIn
} from 'lucide-react';
import {
  ReactFlow,
  Controls,
  MiniMap,
  Background,
  useNodesState,
  useEdgesState,
  ReactFlowProvider,
  BackgroundVariant,
  Panel,
  type Node,
  type Edge,
  type NodeTypes,
  Handle,
  Position,
  MarkerType,
  ConnectionMode,
  useReactFlow
} from '@xyflow/react';
import '@xyflow/react/dist/style.css';
import { cn } from '../utils/helpers';
import { brokerApi, redisMonitorApi } from '../services/api';
import { endpointsData, generateEdgesFromEndpoints } from '../data/endpointsData';

// Types for component data
interface ComponentInstance {
  id: string;
  name: string;
  type: string;
  port?: number;
  status?: string;
  internal_ip?: string;
  last_seen?: string;
}

// Custom node component for system components
const SystemComponentNode = ({ data }: { data: any }) => {
  const getNodeIcon = () => {
    switch (data.componentType) {
      case 'broker':
        return <Server className="w-5 h-5" />;
      case 'container':
        return <Database className="w-5 h-5" />;
      case 'client':
        return <Monitor className="w-5 h-5" />;
      case 'agent':
        return <Brain className="w-5 h-5" />;
      case 'object_service':
        return <HardDrive className="w-5 h-5" />;
      default:
        return <Cloud className="w-5 h-5" />;
    }
  };

  const getNodeColor = () => {
    const colors: Record<string, string> = {
      broker: '#ef4444', // red
      container: '#22c55e', // green  
      client: '#3b82f6', // blue
      agent: '#a855f7', // purple
      object_service: '#f59e0b' // amber
    };
    return colors[data.componentType] || '#94a3b8';
  };

  const formatPort = (port?: number) => {
    if (!port) return null;
    return `:${port}`;
  };

  // Special rendering for client node (shows count)
  if (data.componentType === 'client') {
    return (
      <div
        className="px-6 py-4 shadow-xl rounded-xl border-2 bg-white min-w-[220px] transition-all duration-200 hover:shadow-2xl"
        style={{ borderColor: getNodeColor() }}
      >
        <Handle type="target" position={Position.Top} className="w-3 h-3 opacity-0" />
        
        <div className="flex items-center gap-4">
          <div 
            className="p-3 rounded-lg"
            style={{ backgroundColor: `${getNodeColor()}20` }}
          >
            <div style={{ color: getNodeColor() }}>
              <Users className="w-6 h-6" />
            </div>
          </div>
          
          <div className="flex-1">
            <div className="font-bold text-gray-900 text-base">Active Clients</div>
            <div className="text-3xl font-bold mt-1" style={{ color: getNodeColor() }}>
              {data.count || 0}
            </div>
            <div className="text-sm text-gray-500 mt-1">WebSocket connections</div>
          </div>
        </div>
        
        <Handle type="source" position={Position.Bottom} className="w-3 h-3 opacity-0" />
      </div>
    );
  }

  // Regular component rendering
  return (
    <div
      className="px-4 py-3 shadow-xl rounded-xl border-2 bg-white min-w-[200px] transition-all duration-200 hover:shadow-2xl"
      style={{ borderColor: getNodeColor() }}
    >
      <Handle type="target" position={Position.Top} className="w-3 h-3 opacity-0" />
      
      <div className="flex items-start gap-3">
        <div 
          className="p-2 rounded-lg"
          style={{ backgroundColor: `${getNodeColor()}20` }}
        >
          <div style={{ color: getNodeColor() }}>
            {getNodeIcon()}
          </div>
        </div>
        
        <div className="flex-1 min-w-0">
          <div className="font-bold text-gray-900 text-base">{data.label}</div>
          <div className="text-sm text-gray-600 mt-0.5">{data.type}</div>
          {data.id && (
            <div className="text-xs text-gray-500 truncate mt-1" title={data.id}>
              ID: {data.id}
            </div>
          )}
          {data.port && (
            <div className="text-sm text-gray-700 font-mono mt-1 font-semibold">
              Port{formatPort(data.port)}
            </div>
          )}
          {data.status && (
            <div className={cn(
              "text-xs mt-2 px-2 py-1 rounded-full inline-block font-semibold",
              data.status === 'active' ? 'bg-green-100 text-green-700' : 'bg-gray-100 text-gray-600'
            )}>
              {data.status.toUpperCase()}
            </div>
          )}
        </div>
      </div>
      
      <Handle type="source" position={Position.Bottom} className="w-3 h-3 opacity-0" />
    </div>
  );
};

const nodeTypes: NodeTypes = {
  systemComponent: SystemComponentNode,
};

export function SystemArchitectureVisualization() {
  const initialNodes: Node[] = [];
  const initialEdges: Edge[] = [];
  const [nodes, setNodes, onNodesChange] = useNodesState(initialNodes);
  const [edges, setEdges, onEdgesChange] = useEdgesState(initialEdges);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [refreshing, setRefreshing] = useState(false);
  const { fitView } = useReactFlow();
  
  // Selected node state
  const [selectedNode, setSelectedNode] = useState<string | null>(null);
  const [showDetails, setShowDetails] = useState(false);
  
  // Filter state
  const [filters, setFilters] = useState({
    showHTTP: true,
    showWebSocket: true,
    showHMAC: true,
    showInternal: true
  });
  
  const [showFiltersDropdown, setShowFiltersDropdown] = useState(false);
  const [fullscreen, setFullscreen] = useState(false);

  // Fetch real component data
  const fetchComponentData = useCallback(async () => {
    try {
      setRefreshing(true);
      
      // Fetch all component data in parallel
      const [containers, objectServices, agents, wsStats] = await Promise.all([
        brokerApi.getContainers().catch(() => []),
        brokerApi.getObjectServices().catch(() => []),
        redisMonitorApi.getAgents().catch(() => ({ agents: [] })),
        brokerApi.getWebSocketStats().catch(() => ({ 
          local_client_connections: 0,
          clients: []
        }))
      ]);

      const componentNodes: Node[] = [];
      
      // Improved spacing constants
      const xSpacing = 350; // Increased horizontal spacing
      const ySpacing = 200; // Increased vertical spacing
      const centerX = 600; // Center position for alignment
      
      // Layer 1: Client Applications (centered)
      componentNodes.push({
        id: 'clients',
        type: 'systemComponent',
        position: { x: centerX, y: 0 },
        data: {
          label: 'Client Applications',
          componentType: 'client',
          type: 'frontend',
          count: wsStats.local_client_connections || wsStats.clients?.length || 0
        }
      });

      // Layer 2: Broker Gateway (centered)
      componentNodes.push({
        id: 'broker',
        type: 'systemComponent',
        position: { x: centerX, y: ySpacing },
        data: {
          label: 'Broker FastAPI',
          componentType: 'broker',
          type: 'gateway',
          id: 'broker-main',
          port: 8080,
          status: 'active'
        }
      });

      // Layer 3: Processing Layer (Containers + Agents)
      const processingY = ySpacing * 2;
      const totalProcessingComponents = containers.length + (agents.agents?.length || 0);
      const processingStartX = centerX - ((totalProcessingComponents - 1) * xSpacing) / 2;
      
      // Add containers
      containers.forEach((container: any, index: number) => {
        componentNodes.push({
          id: `container-${container.container_id}`,
          type: 'systemComponent',
          position: { 
            x: processingStartX + (index * xSpacing), 
            y: processingY 
          },
          data: {
            label: container.container_name || 'Container',
            componentType: 'container',
            type: 'processor',
            id: container.container_id,
            port: container.port,
            status: container.status
          }
        });
      });

      // Add agents after containers
      const agentStartIndex = containers.length;
      agents.agents?.forEach((agent: any, index: number) => {
        componentNodes.push({
          id: `agent-${agent.agent_id}`,
          type: 'systemComponent',
          position: { 
            x: processingStartX + ((agentStartIndex + index) * xSpacing), 
            y: processingY 
          },
          data: {
            label: agent.agent_name || 'Agent',
            componentType: 'agent',
            type: agent.agent_type || 'ai-persona',
            id: agent.agent_id,
            port: agent.port || 8000,
            status: agent.status
          }
        });
      });

      // Layer 4: Storage Layer (Object Services)
      const storageY = ySpacing * 3;
      const storageStartX = centerX - ((objectServices.length - 1) * xSpacing) / 2;
      
      objectServices.forEach((service: any, index: number) => {
        componentNodes.push({
          id: `object-service-${service.object_service_id}`,
          type: 'systemComponent',
          position: { 
            x: storageStartX + (index * xSpacing), 
            y: storageY 
          },
          data: {
            label: service.service_name || 'Object Service',
            componentType: 'object_service',
            type: service.storage_type || 'storage',
            id: service.object_service_id,
            port: service.port,
            status: service.status
          }
        });
      });

      // Generate edges from endpoints data
      const edgeData = generateEdgesFromEndpoints();
      const flowEdges: Edge[] = [];
      const edgeSet = new Set<string>();

      // Map component IDs for edge creation
      const componentMap: Record<string, string[]> = {
        client: ['clients'],
        broker: ['broker'],
        container: containers.map((c: any) => `container-${c.container_id}`),
        agent: agents.agents?.map((a: any) => `agent-${a.agent_id}`) || [],
        object_service: objectServices.map((s: any) => `object-service-${s.object_service_id}`)
      };

      // Aggregate edges by type to reduce clutter
      const edgeAggregation = new Map<string, { count: number; endpoints: any[] }>();
      
      edgeData.forEach(edge => {
        const sourceNodes = componentMap[edge.source] || [];
        const targetNodes = componentMap[edge.target] || [];

        // Create edges between all source and target combinations
        sourceNodes.forEach(sourceId => {
          targetNodes.forEach(targetId => {
            const edgeKey = `${sourceId}-${targetId}`;
            const edgeId = `${edgeKey}-${edge.protocol}`;
            
            if (!edgeSet.has(edgeId)) {
              edgeSet.add(edgeId);
              
              // Aggregate edges with same source and target
              if (!edgeAggregation.has(edgeKey)) {
                edgeAggregation.set(edgeKey, { count: 0, endpoints: [] });
              }
              const agg = edgeAggregation.get(edgeKey)!;
              agg.count += edge.endpoints.length;
              agg.endpoints.push(...edge.endpoints);
              
              flowEdges.push({
                id: edgeId,
                source: sourceId,
                target: targetId,
                type: 'smoothstep',
                animated: edge.protocol === 'WebSocket',
                label: edge.endpoints.length > 5 ? `${edge.protocol}` : '', // Only show label for many endpoints
                labelStyle: { fontSize: 11, fontWeight: 600 },
                labelBgStyle: { fill: 'white', fillOpacity: 0.95 },
                style: {
                  ...getEdgeStyle(edge.protocol),
                  strokeWidth: Math.min(4, 2 + edge.endpoints.length / 10) // Thicker lines for more endpoints
                },
                markerEnd: {
                  type: MarkerType.ArrowClosed,
                  width: 20,
                  height: 20,
                  color: getEdgeStyle(edge.protocol).stroke
                },
                data: {
                  protocol: edge.protocol,
                  endpointCount: edge.endpoints.length,
                  endpoints: edge.endpoints
                }
              });
            }
          });
        });
      });

      setNodes(componentNodes);
      setEdges(flowEdges);
      setLoading(false);
      setRefreshing(false);
    } catch (err) {
      console.error('Failed to fetch component data:', err);
      setError('Failed to load system architecture data');
      setLoading(false);
      setRefreshing(false);
    }
  }, [setNodes, setEdges]);

  // Get edge style based on protocol
  const getEdgeStyle = (protocol: string) => {
    const baseStyle = {
      strokeWidth: 2,
      stroke: '#94a3b8'
    };

    switch (protocol?.toLowerCase()) {
      case 'websocket':
        return { ...baseStyle, stroke: '#3b82f6', strokeDasharray: '5 5' };
      case 'http':
        return { ...baseStyle, stroke: '#10b981' };
      case 'hmac':
        return { ...baseStyle, stroke: '#f59e0b' };
      default:
        return baseStyle;
    }
  };

  // Filter edges based on current filter state
  const filteredEdges = useMemo(() => {
    return edges.filter(edge => {
      const protocol = edge.data?.protocol?.toLowerCase() || '';
      
      if (!filters.showHTTP && protocol === 'http') return false;
      if (!filters.showWebSocket && protocol === 'websocket') return false;
      if (!filters.showHMAC && edge.data?.endpoints?.some((e: any) => e.endpoint_protection === 'HMAC')) return false;
      
      return true;
    });
  }, [edges, filters]);

  // Initial load
  useEffect(() => {
    fetchComponentData();
  }, [fetchComponentData]);

  // Auto refresh every 30 seconds
  useEffect(() => {
    const interval = setInterval(fetchComponentData, 30000);
    return () => clearInterval(interval);
  }, [fetchComponentData]);

  // Handle node click
  const onNodeClick = useCallback((event: React.MouseEvent, node: Node) => {
    setSelectedNode(node.id);
    setShowDetails(true);
  }, []);

  // Get endpoints for selected node
  const getNodeEndpoints = useMemo(() => {
    if (!selectedNode) return [];
    
    // Get the component type from node ID
    let componentType = '';
    if (selectedNode === 'clients') {
      componentType = 'client';
    } else if (selectedNode === 'broker') {
      componentType = 'broker';
    } else if (selectedNode.startsWith('container-')) {
      componentType = 'container';
    } else if (selectedNode.startsWith('agent-')) {
      componentType = 'agent';
    } else if (selectedNode.startsWith('object-service-')) {
      componentType = 'object_service';
    }
    
    // Filter endpoints where this component is a caller
    return endpointsData.filter(endpoint => 
      endpoint.endpoint_caller.includes(componentType) ||
      (componentType === 'broker' && !endpoint.is_routing) // Broker receives calls
    );
  }, [selectedNode]);

  if (loading) {
    return (
      <div className="flex items-center justify-center h-[600px]">
        <Loader className="w-8 h-8 animate-spin text-blue-500" />
      </div>
    );
  }

  if (error) {
    return (
      <div className="flex items-center justify-center h-[600px]">
        <div className="text-red-500">{error}</div>
      </div>
    );
  }

  return (
    <div className={cn(
      "bg-gray-50 rounded-lg border border-gray-200 transition-all duration-300 relative",
      fullscreen ? "fixed inset-0 z-50" : "h-full"
    )}>
      <ReactFlow
        nodes={nodes.map(node => ({
          ...node,
          style: {
            ...node.style,
            opacity: selectedNode && selectedNode !== node.id ? 0.5 : 1,
            transition: 'opacity 0.3s'
          }
        }))}
        edges={filteredEdges.map(edge => ({
          ...edge,
          style: {
            ...edge.style,
            opacity: selectedNode && selectedNode !== edge.source && selectedNode !== edge.target ? 0.2 : 1,
            transition: 'opacity 0.3s'
          }
        }))}
        onNodesChange={onNodesChange}
        onEdgesChange={onEdgesChange}
        onNodeClick={onNodeClick}
        nodeTypes={nodeTypes}
        connectionMode={ConnectionMode.Loose}
        fitView
        fitViewOptions={{
          padding: 0.2,
          includeHiddenNodes: false,
          minZoom: 0.3,
          maxZoom: 1.5
        }}
        defaultViewport={{ x: 0, y: 0, zoom: 0.8 }}
        minZoom={0.2}
        maxZoom={2}
        attributionPosition="bottom-left"
        proOptions={{ hideAttribution: true }}
      >
        <Background variant={BackgroundVariant.Dots} gap={30} size={1} color="#e5e7eb" />
        <Controls showInteractive={false} />
        <MiniMap 
          nodeColor={(node) => {
            const colors: Record<string, string> = {
              broker: '#ef4444',
              container: '#22c55e',
              client: '#3b82f6',
              agent: '#a855f7',
              object_service: '#f59e0b'
            };
            return colors[node.data?.componentType as string] || '#94a3b8';
          }}
          maskColor="rgb(50, 50, 50, 0.8)"
          pannable
          zoomable
        />

        <Panel position="top-left" className="flex items-center gap-2">
          <div className="bg-white px-3 py-2 rounded-lg shadow-md border border-gray-200">
            <h3 className="text-sm font-semibold text-gray-700">System Architecture</h3>
            <p className="text-xs text-gray-500 mt-0.5">Real-time component visualization</p>
          </div>
        </Panel>

        <Panel position="top-right" className="flex items-center gap-2">
          {/* Fit view button */}
          <button
            onClick={() => fitView({ padding: 0.2, duration: 800 })}
            className="p-2 bg-white rounded-lg shadow-md border border-gray-200 hover:bg-gray-50 transition-colors"
            title="Fit to view"
          >
            <ZoomIn className="w-4 h-4" />
          </button>

          {/* Refresh button */}
          <button
            onClick={fetchComponentData}
            disabled={refreshing}
            className={cn(
              "p-2 bg-white rounded-lg shadow-md border border-gray-200 hover:bg-gray-50 transition-colors",
              refreshing && "opacity-50 cursor-not-allowed"
            )}
            title="Refresh data"
          >
            <RefreshCw className={cn("w-4 h-4", refreshing && "animate-spin")} />
          </button>

          {/* Filter dropdown */}
          <div className="relative">
            <button
              onClick={() => setShowFiltersDropdown(!showFiltersDropdown)}
              className="p-2 bg-white rounded-lg shadow-md border border-gray-200 hover:bg-gray-50 transition-colors flex items-center gap-1"
            >
              <Filter className="w-4 h-4" />
              <ChevronDown className="w-3 h-3" />
            </button>
            
            {showFiltersDropdown && (
              <div className="absolute top-full right-0 mt-2 w-48 bg-white rounded-lg shadow-lg border border-gray-200 p-2 z-10">
                <div className="text-xs font-semibold text-gray-600 mb-2">Show Protocols:</div>
                
                <label className="flex items-center gap-2 p-1 hover:bg-gray-50 rounded cursor-pointer">
                  <input
                    type="checkbox"
                    checked={filters.showHTTP}
                    onChange={(e) => setFilters(prev => ({ ...prev, showHTTP: e.target.checked }))}
                    className="rounded border-gray-300"
                  />
                  <span className="text-sm">HTTP</span>
                </label>
                
                <label className="flex items-center gap-2 p-1 hover:bg-gray-50 rounded cursor-pointer">
                  <input
                    type="checkbox"
                    checked={filters.showWebSocket}
                    onChange={(e) => setFilters(prev => ({ ...prev, showWebSocket: e.target.checked }))}
                    className="rounded border-gray-300"
                  />
                  <span className="text-sm">WebSocket</span>
                </label>
                
                <label className="flex items-center gap-2 p-1 hover:bg-gray-50 rounded cursor-pointer">
                  <input
                    type="checkbox"
                    checked={filters.showHMAC}
                    onChange={(e) => setFilters(prev => ({ ...prev, showHMAC: e.target.checked }))}
                    className="rounded border-gray-300"
                  />
                  <span className="text-sm">HMAC Protected</span>
                </label>
              </div>
            )}
          </div>

          {/* Fullscreen toggle */}
          <button
            onClick={() => setFullscreen(!fullscreen)}
            className="p-2 bg-white rounded-lg shadow-md border border-gray-200 hover:bg-gray-50 transition-colors"
            title={fullscreen ? "Exit fullscreen" : "Enter fullscreen"}
          >
            {fullscreen ? <X className="w-4 h-4" /> : <Maximize2 className="w-4 h-4" />}
          </button>
        </Panel>

        <Panel position="bottom-right" className="bg-white px-3 py-2 rounded-lg shadow-md border border-gray-200">
          <div className="flex items-center gap-4 text-xs">
            <div className="flex items-center gap-1">
              <div className="w-3 h-3 rounded-full bg-blue-500"></div>
              <span>Client</span>
            </div>
            <div className="flex items-center gap-1">
              <div className="w-3 h-3 rounded-full bg-red-500"></div>
              <span>Broker</span>
            </div>
            <div className="flex items-center gap-1">
              <div className="w-3 h-3 rounded-full bg-green-500"></div>
              <span>Container</span>
            </div>
            <div className="flex items-center gap-1">
              <div className="w-3 h-3 rounded-full bg-purple-500"></div>
              <span>Agent</span>
            </div>
            <div className="flex items-center gap-1">
              <div className="w-3 h-3 rounded-full bg-amber-500"></div>
              <span>Object Service</span>
            </div>
          </div>
        </Panel>
      </ReactFlow>

      {/* Details Panel */}
      {showDetails && selectedNode && (
        <div className="absolute right-0 top-0 bottom-0 w-96 bg-white shadow-2xl border-l border-gray-200 overflow-hidden flex flex-col z-20">
          <div className="px-4 py-3 bg-gray-50 border-b border-gray-200 flex items-center justify-between">
            <h3 className="font-semibold text-gray-900">Endpoint Details</h3>
            <button
              onClick={() => {
                setShowDetails(false);
                setSelectedNode(null);
              }}
              className="p-1 hover:bg-gray-200 rounded transition-colors"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
          
          <div className="flex-1 overflow-y-auto p-4">
            <div className="mb-4">
              <h4 className="text-sm font-semibold text-gray-700 mb-1">
                Selected Component
              </h4>
              <div className="flex items-center gap-2 mb-2">
                <div className={cn(
                  "w-3 h-3 rounded-full",
                  selectedNode === 'clients' ? 'bg-blue-500' :
                  selectedNode === 'broker' ? 'bg-red-500' :
                  selectedNode.startsWith('container-') ? 'bg-green-500' :
                  selectedNode.startsWith('agent-') ? 'bg-purple-500' :
                  selectedNode.startsWith('object-service-') ? 'bg-amber-500' :
                  'bg-gray-500'
                )} />
                <span className="font-mono text-sm text-gray-800">
                  {selectedNode}
                </span>
              </div>
              <p className="text-xs text-gray-500">
                {getNodeEndpoints.length} endpoints found
              </p>
            </div>
            
            <div className="space-y-3">
              {getNodeEndpoints.map((endpoint, index) => (
                <div
                  key={index}
                  className="p-3 bg-gray-50 rounded-lg border border-gray-200 hover:bg-gray-100 transition-colors"
                >
                  <div className="flex items-start justify-between mb-2">
                    <div className="flex items-center gap-2">
                      <span className={cn(
                        "px-2 py-0.5 text-xs font-semibold rounded",
                        endpoint.endpoint_type === 'GET' ? 'bg-blue-100 text-blue-700' :
                        endpoint.endpoint_type === 'POST' ? 'bg-green-100 text-green-700' :
                        endpoint.endpoint_type === 'DELETE' ? 'bg-red-100 text-red-700' :
                        endpoint.endpoint_type === 'WEBSOCKET' ? 'bg-purple-100 text-purple-700' :
                        'bg-gray-100 text-gray-700'
                      )}>
                        {endpoint.endpoint_type}
                      </span>
                      {endpoint.endpoint_protection !== 'None' && (
                        <span className="px-2 py-0.5 text-xs bg-yellow-100 text-yellow-700 rounded">
                          {endpoint.endpoint_protection}
                        </span>
                      )}
                    </div>
                  </div>
                  
                  <div className="font-mono text-xs text-gray-700 mb-2 break-all">
                    {endpoint.endpoint_path}
                  </div>
                  
                  <div className="text-xs text-gray-600 mb-2">
                    {endpoint.description}
                  </div>
                  
                  {endpoint.is_routing && (
                    <div className="flex items-center gap-2 text-xs">
                      <span className="text-gray-500">Routes to:</span>
                      <span className="font-semibold text-gray-700">
                        {endpoint.routing_target}
                      </span>
                    </div>
                  )}
                  
                  <div className="mt-2 flex flex-wrap gap-1">
                    {endpoint.endpoint_caller.map((caller, i) => (
                      <span
                        key={i}
                        className="px-1.5 py-0.5 text-xs bg-blue-50 text-blue-600 rounded"
                      >
                        {caller}
                      </span>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

// Wrap the component with ReactFlowProvider
export default function SystemArchitectureVisualizationWrapper() {
  return (
    <ReactFlowProvider>
      <SystemArchitectureVisualization />
    </ReactFlowProvider>
  );
}
import React, { useState, useEffect, useCallback } from 'react';
import {
  Network,
  Users,
  Database,
  RefreshCw,
  Search,
  Filter,
  ZoomIn,
  ZoomOut,
  Maximize2,
  User,
  ChevronDown,
  Loader,
  X,
  Server,
  AlertTriangle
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
} from '@xyflow/react';
import '@xyflow/react/dist/style.css';
import { cn } from '../utils/helpers';
import { containerApi } from '../services/api';
import { transformMemoryDataToGraph, createMockMemoryGraph, transformRealApiDataToGraph } from './MemoryGraph/utils/dataTransform';
import { useContainerStore } from '../stores/containerStore';
import { SchemaNode } from './MemoryGraph/nodes/SchemaNode';
import { TopicNode } from './MemoryGraph/nodes/TopicNode';
import { SituationNode } from './MemoryGraph/nodes/SituationNode';
import { EventNode } from './MemoryGraph/nodes/EventNode';
import { PersonNode, EmotionNode, ConceptNode, ToolNode } from './MemoryGraph/nodes/EntityNode';
import {
  EvidenceNode,
  ThoughtsNode,
  IntentionsNode,
  PreferencesNode,
  HabitsNode,
  CapabilitiesNode,
  DesiresNode
} from './MemoryGraph/nodes/MemoryNodeTypes';
import { PageLayout, PageHeader, PageSection, Card, StatCard, StatusBadge, InfoItem } from './common';
import type {
  MemoryNode,
  MemoryEdge,
  UserInfo,
  GraphFilters,
  MemoryGraphResponse
} from '../types/memoryGraph';

interface MemoryGraphState {
  users: UserInfo[];
  selectedUserId: string | null;
  loading: boolean;
  error: string | null;
  graphData: MemoryGraphResponse | null;
}

// Define custom node types for React Flow
const nodeTypes: NodeTypes = {
  schema: SchemaNode,
  topic: TopicNode,
  situation: SituationNode,
  event: EventNode,
  evidence: EvidenceNode,
  thoughts: ThoughtsNode,
  intentions: IntentionsNode,
  preferences: PreferencesNode,
  habits: HabitsNode,
  capabilities: CapabilitiesNode,
  desires: DesiresNode,
  person: PersonNode,
  emotion: EmotionNode,
  concept: ConceptNode,
  tool: ToolNode,
};

export const MemoryGraphDashboard: React.FC = () => {
  const [state, setState] = useState<MemoryGraphState>({
    users: [],
    selectedUserId: null,
    loading: true,
    error: null,
    graphData: null,
  });

  const [showUserDropdown, setShowUserDropdown] = useState(false);
  const [showFilters, setShowFilters] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedNodeInfo, setSelectedNodeInfo] = useState<MemoryNode | null>(null);
  const [highlightedNodeId, setHighlightedNodeId] = useState<string | null>(null);
  const [searchMatchedNodeIds, setSearchMatchedNodeIds] = useState<string[]>([]);
  const [isFullscreen, setIsFullscreen] = useState(false);

  // Container store for API access
  const { activeContainerId, selectedUserId, getFilteredUsers, setSelectedUser, users, loadContainerUsers } = useContainerStore();

  // React Flow state
  const [nodes, setNodes, onNodesChange] = useNodesState<MemoryNode>([]);
  const [edges, setEdges, onEdgesChange] = useEdgesState<MemoryEdge>([]);

  // Calculate connected nodes for highlighting
  const getConnectedElements = useCallback((targetNodeId: string) => {
    const connectedNodeIds = new Set<string>([targetNodeId]);
    const connectedEdgeIds = new Set<string>();

    edges.forEach(edge => {
      if (edge.source === targetNodeId || edge.target === targetNodeId) {
        connectedEdgeIds.add(edge.id);
        connectedNodeIds.add(edge.source);
        connectedNodeIds.add(edge.target);
      }
    });

    return { connectedNodeIds, connectedEdgeIds };
  }, [edges]);

  // Search for nodes matching the query
  const searchNodes = useCallback((query: string) => {
    if (!query.trim()) {
      return [];
    }

    const searchTerm = query.toLowerCase();
    const matchedIds: string[] = [];

    nodes.forEach(node => {
      const label = node.data.label?.toLowerCase() || '';
      const content = node.data.content?.toLowerCase() || '';
      const entityValue = node.data.entityValue?.toLowerCase() || '';
      
      // Search in entities for schema/topic/memory nodes
      let entitiesMatch = false;
      if (node.data.entities) {
        const allEntities = [
          ...node.data.entities.Person,
          ...node.data.entities.Emotion,
          ...node.data.entities.Concept,
          ...node.data.entities.Tool
        ].join(' ').toLowerCase();
        entitiesMatch = allEntities.includes(searchTerm);
      }

      if (label.includes(searchTerm) || 
          content.includes(searchTerm) || 
          entityValue.includes(searchTerm) ||
          entitiesMatch) {
        matchedIds.push(node.id);
      }
    });

    return matchedIds;
  }, [nodes]);

  // Fullscreen functionality
  const toggleFullscreen = useCallback(() => {
    const graphContainer = document.querySelector('.memory-graph-container');
    if (!graphContainer) return;

    if (!document.fullscreenElement) {
      graphContainer.requestFullscreen().then(() => {
        setIsFullscreen(true);
      }).catch(err => {
        console.error('Error attempting to enable fullscreen:', err);
      });
    } else {
      document.exitFullscreen().then(() => {
        setIsFullscreen(false);
      }).catch(err => {
        console.error('Error attempting to exit fullscreen:', err);
      });
    }
  }, []);

  // Listen for fullscreen changes
  useEffect(() => {
    const handleFullscreenChange = () => {
      setIsFullscreen(!!document.fullscreenElement);
    };

    document.addEventListener('fullscreenchange', handleFullscreenChange);
    return () => document.removeEventListener('fullscreenchange', handleFullscreenChange);
  }, []);

  // Update highlighted nodes for search or selection
  const updateHighlightedNodes = useCallback((nodeIds: string[]) => {
    if (nodeIds.length === 0) {
      // Clear all highlights
      setNodes(nodes => nodes.map(node => ({
        ...node,
        style: { ...node.style, opacity: 1 }
      })));
      setEdges(edges => edges.map(edge => ({
        ...edge,
        style: { ...edge.style, opacity: 1 },
        className: ''
      })));
      return;
    }

    // Apply search highlighting
    setNodes(nodes => nodes.map(node => ({
      ...node,
      style: {
        ...node.style,
        opacity: nodeIds.includes(node.id) ? 1 : 0.3
      }
    })));

    // Keep all edges visible but dimmed
    setEdges(edges => edges.map(edge => ({
      ...edge,
      style: { ...edge.style, opacity: 0.3 },
      className: ''
    })));
  }, [setNodes, setEdges]);

  // Handle search functionality
  const handleSearch = useCallback((query: string) => {
    setSearchQuery(query);
    
    if (!query.trim()) {
      // Clear search results
      setSearchMatchedNodeIds([]);
      setHighlightedNodeId(null);
      setSelectedNodeInfo(null);
      updateHighlightedNodes([]);
      return;
    }

    const matchedIds = searchNodes(query);
    setSearchMatchedNodeIds(matchedIds);
    
    if (matchedIds.length > 0) {
      // Highlight all matched nodes
      updateHighlightedNodes(matchedIds);
    } else {
      // No matches found
      updateHighlightedNodes([]);
    }
  }, [searchNodes, updateHighlightedNodes]);

  // Apply highlighting styles to nodes and edges for connected elements
  const applyHighlighting = useCallback((targetNodeId: string | null) => {
    if (!targetNodeId) {
      // If we have search results, keep the search highlighting instead of fully resetting
      if (searchMatchedNodeIds.length > 0) {
        updateHighlightedNodes(searchMatchedNodeIds);
        return;
      }
      
      // Reset all nodes and edges to normal style by removing highlight properties
      setNodes(currentNodes => 
        currentNodes.map(node => {
          const { opacity, filter, boxShadow, transform, zIndex, transition, ...restStyle } = node.style || {};
          return {
            ...node,
            style: {
              ...restStyle,
              // Only add transition for smooth reset
              transition: 'all 0.2s ease-in-out'
            }
          };
        })
      );
      
      setEdges(currentEdges => 
        currentEdges.map(edge => {
          // Reset edge to original style
          const isHierarchy = edge.data?.relationshipType === 'hierarchy';
          
          const originalStyle = {
            strokeWidth: isHierarchy ? 2 : 1,
            stroke: isHierarchy ? '#0ea5e9' : '#94a3b8'
          };
          
          return {
            ...edge,
            className: '', // 移除高亮类名
            style: originalStyle,
            animated: false
          };
        })
      );
      return;
    }

    const { connectedNodeIds, connectedEdgeIds } = getConnectedElements(targetNodeId);

    // Update nodes with highlight/dim styling
    setNodes(currentNodes => 
      currentNodes.map(node => {
        const isConnected = connectedNodeIds.has(node.id);
        const isTarget = node.id === targetNodeId;
        const isSearchMatched = searchMatchedNodeIds.includes(node.id);
        
        // Node should be visible if it's connected OR if it matches search
        const shouldBeVisible = isConnected || isSearchMatched;
        
        return {
          ...node,
          style: {
            ...node.style,
            opacity: shouldBeVisible ? 1 : 0.3,
            filter: shouldBeVisible ? 'none' : 'grayscale(70%)',
            transition: 'all 0.2s ease-in-out',
            ...(isTarget && {
              boxShadow: '0 0 25px rgba(59, 130, 246, 0.8), 0 0 40px rgba(59, 130, 246, 0.4)',
              border: '3px solid rgba(59, 130, 246, 0.8)',
              zIndex: 1000
            }),
            ...(isConnected && !isTarget && {
              boxShadow: '0 0 15px rgba(34, 197, 94, 0.5)',
              border: '2px solid rgba(34, 197, 94, 0.6)'
            }),
            ...(isSearchMatched && !isConnected && !isTarget && {
              boxShadow: '0 0 10px rgba(255, 193, 7, 0.5)',
              border: '2px solid rgba(255, 193, 7, 0.6)'
            })
          }
        };
      })
    );

    // Update edges with highlight/dim styling
    setEdges(currentEdges => 
      currentEdges.map(edge => {
        const isConnected = connectedEdgeIds.has(edge.id);
        const isHierarchy = edge.data?.relationshipType === 'hierarchy';
        
        return {
          ...edge,
          className: isConnected ? 'react-flow__edge-highlighted' : '',
          style: {
            ...edge.style,
            opacity: isConnected ? 1 : 0.2,
            filter: isConnected ? 
              (isHierarchy ? 'drop-shadow(0 0 8px #3b82f6)' : 'drop-shadow(0 0 8px #10b981)') : 
              'grayscale(70%)',
            strokeWidth: isConnected ? 4 : (edge.style?.strokeWidth || (isHierarchy ? 2 : 1)),
            stroke: isConnected ? 
              (isHierarchy ? '#3b82f6' : '#10b981') : 
              (edge.style?.stroke || (isHierarchy ? '#0ea5e9' : '#94a3b8'))
          },
          animated: false
        };
      })
    );
  }, [getConnectedElements, setNodes, setEdges, searchMatchedNodeIds, updateHighlightedNodes]);

  // Load users on component mount and when activeContainerId changes
  useEffect(() => {
    if (activeContainerId) {
      loadUsers();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeContainerId]); // loadUsers is not in deps to avoid infinite loop

  // Apply highlighting when highlighted node changes
  useEffect(() => {
    // Only apply highlighting if nodes exist and we actually need to highlight/reset
    if (nodes.length > 0) {
      applyHighlighting(highlightedNodeId);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [highlightedNodeId]); // Only depend on highlightedNodeId to avoid infinite loop

  // Handle keyboard shortcuts
  useEffect(() => {
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        setHighlightedNodeId(null);
        setSelectedNodeInfo(null);
      }
    };

    document.addEventListener('keydown', handleKeyDown);
    return () => document.removeEventListener('keydown', handleKeyDown);
  }, []);

  const loadUsers = async () => {
    try {
      setState(prev => ({ ...prev, loading: true, error: null }));
      
      if (!activeContainerId) {
        setState(prev => ({ 
          ...prev, 
          loading: false, 
          error: 'No active container connected. Please connect to a container first.'
        }));
        return;
      }

      // Load container users first
      await loadContainerUsers(activeContainerId);
      
      // Get filtered users (excluding _agent users)
      const filteredUserIds = getFilteredUsers('non-agent');
      console.log('Filtered users (non-agent):', filteredUserIds);

      // Use filtered user IDs
      let userIds = filteredUserIds;
      if (userIds.length === 0) {
        console.log('No non-agent users found');
        setState(prev => ({ 
          ...prev, 
          loading: false,
          users: [],
          error: 'No non-agent users available' 
        }));
        return;
      }

      // Create user list without fetching counts (for performance)
      const users: UserInfo[] = userIds.map(userId => ({
        id: userId,
        name: `User ${userId}`,
        email: `${userId}@memory.local`,
        memoryCount: 0, // Will be updated when user selects
        lastActivity: new Date().toISOString()
      }));
      
      setState(prev => ({ 
        ...prev, 
        users: users, 
        loading: false,
        selectedUserId: users.length > 0 ? users[0].id : null
      }));
      
      // Automatically select and load the first user's graph
      if (users.length > 0) {
        const firstUserId = users[0].id;
        setState(prev => ({ ...prev, selectedUserId: firstUserId }));
        setSelectedUser(firstUserId); // Update global store
        loadMemoryGraph(firstUserId);
      }
    } catch (error) {
      console.error('Failed to load users:', error);
      setState(prev => ({ 
        ...prev, 
        loading: false, 
        error: error instanceof Error ? error.message : 'Failed to load users'
      }));
    }
  };

  const loadMemoryGraph = async (userId: string) => {
    try {
      setState(prev => ({ ...prev, loading: true, error: null }));
      
      if (!userId) {
        setState(prev => ({ 
          ...prev, 
          loading: false, 
          error: 'No user ID provided'
        }));
        return;
      }
      
      // Use admin endpoint to get Qdrant data
      const qdrantResponse = await containerApi.getMemoryGraphQdrantByUser(userId, 5000);
      
      console.log('Qdrant response structure:', qdrantResponse);
      
      // The response structure from broker is: { data: { data: { [userId]: { points: [...] } } } }
      // Transform it to expected format for dataTransform: { data: { [userId]: { points: [...] } } }
      let qdrantData = { data: {} };
      
      // Extract from nested data.data structure
      if (qdrantResponse?.data?.data) {
        qdrantData.data = qdrantResponse.data.data;
      }
      // Fallback to data if not double nested
      else if (qdrantResponse?.data) {
        qdrantData.data = qdrantResponse.data;
      }
      // Fallback to response itself if not nested at all
      else if (qdrantResponse && qdrantResponse[userId]) {
        qdrantData.data = qdrantResponse;
      }
      
      console.log('Formatted Qdrant data for transformation:', qdrantData);
      
      // For backward compatibility, set conversationData to empty
      const conversationData = { data: {} };
      
      const graphData = await transformRealApiDataToGraph(
        userId,
        conversationData,
        null,  // No longer using vector data
        qdrantData
      );
      
      setState(prev => ({ 
        ...prev, 
        graphData: graphData, 
        loading: false 
      }));
      
      // Update React Flow nodes and edges
      setNodes(graphData.nodes || []);
      setEdges(graphData.edges || []);
      
    } catch (error) {
      console.error('Failed to load memory graph:', error);
      setState(prev => ({ 
        ...prev, 
        loading: false, 
        error: error instanceof Error ? error.message : 'Failed to load memory graph'
      }));
    }
  };

  const handleUserSelect = (userId: string) => {
    setState(prev => ({ ...prev, selectedUserId: userId }));
    setShowUserDropdown(false);
    loadMemoryGraph(userId);
  };

  const handleRefresh = () => {
    if (state.selectedUserId) {
      loadMemoryGraph(state.selectedUserId);
    } else {
      loadUsers();
    }
  };

  const handleNodeClick = useCallback((event: React.MouseEvent, node: MemoryNode) => {
    setSelectedNodeInfo(node);
    setHighlightedNodeId(node.id);
    console.log('Node clicked:', node);
  }, []);

  const handleNodeDoubleClick = useCallback((event: React.MouseEvent, node: MemoryNode) => {
    // Fit view to the node
    console.log('Node double-clicked:', node);
  }, []);

  const handlePaneClick = useCallback(() => {
    setSelectedNodeInfo(null);
    setHighlightedNodeId(null);
  }, []);

  const selectedUser = state.users.find(u => u.id === state.selectedUserId);

  return (
    <>
      {/* CSS for edge flow animation */}
      <style>{`
        @keyframes flowingDash {
          0% {
            stroke-dashoffset: 0;
          }
          100% {
            stroke-dashoffset: -24;
          }
        }
        
        /* Apply flowing animation to highlighted edges */
        .react-flow__edge.react-flow__edge-highlighted {
          stroke-dasharray: 12 6 !important;
          animation: flowingDash 1.5s linear infinite !important;
        }
        
        /* Disable transitions for smooth animation */
        .react-flow__edge-path {
          transition: none !important;
        }
      `}</style>
      
      <PageLayout>
        <PageHeader
          title="Memory Graph Dashboard"
          subtitle="Visualize and explore the structure of user memories"
          icon={Network}
          iconGradient="from-green-500 to-blue-600"
          containerId={activeContainerId}
          actions={
            <div className="flex items-center gap-4">
              {/* User Selection */}
              <div className="relative">
                <button
                  onClick={() => setShowUserDropdown(!showUserDropdown)}
                  disabled={state.loading || state.users.length === 0}
                  className="flex items-center space-x-2 px-3 py-2 border border-gray-300 rounded-lg bg-white hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-primary-500 focus:border-primary-500 disabled:opacity-50 min-w-48"
                >
                  <User className="w-4 h-4 text-gray-400" />
                  <span className="text-sm">
                    {selectedUser ? `${selectedUser.id} (${selectedUser.memoryCount} memories)` : 'Select a user...'}
                  </span>
                  <ChevronDown className="w-4 h-4 text-gray-400" />
                </button>

                {showUserDropdown && (
                  <div className="absolute top-full left-0 mt-1 w-full bg-white border border-gray-200 rounded-lg shadow-lg z-10 max-h-60 overflow-y-auto">
                    {state.users.map(user => (
                      <button
                        key={user.id}
                        onClick={() => handleUserSelect(user.id)}
                        className={cn(
                          "w-full px-3 py-2 text-left hover:bg-gray-50 flex items-center justify-between",
                          user.id === state.selectedUserId ? "bg-primary-50 text-primary-700" : "text-gray-900"
                        )}
                      >
                        <span className="text-sm">{user.id}</span>
                        <span className="text-xs text-gray-500">{user.memoryCount} memories</span>
                      </button>
                    ))}
                  </div>
                )}
              </div>

              {/* Search Bar - Only show when not in fullscreen */}
              {!isFullscreen && (
                <div className="flex items-center gap-2">
                  <input
                    type="text"
                    placeholder="Search nodes..."
                    value={searchQuery}
                    onChange={(e) => handleSearch(e.target.value)}
                    className="px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
                  />
                  {searchMatchedNodeIds.length > 0 && (
                    <span className="text-sm text-blue-600 bg-blue-50 px-2 py-1 rounded">
                      {searchMatchedNodeIds.length} matches
                    </span>
                  )}
                </div>
              )}

              {/* Fullscreen Button */}
              <button
                onClick={toggleFullscreen}
                className="px-4 py-2 bg-purple-600 text-white rounded-lg hover:bg-purple-700 transition-colors flex items-center gap-2"
                title={isFullscreen ? "Exit Fullscreen" : "Enter Fullscreen"}
              >
                {isFullscreen ? (
                  <>
                    <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 9V6a3 3 0 00-3-3H3v3a3 3 0 003 3h3zm0 0h3m-3 0v3m0-3h3m0 0v3m0-3V6a3 3 0 013-3h3v3a3 3 0 01-3 3m0 0v3" />
                    </svg>
                    Exit Fullscreen
                  </>
                ) : (
                  <>
                    <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 8V4m0 0h4m-4 0l5 5m11-1V4m0 0h-4m4 0l-5 5M4 16v4m0 0h4m-4 0l5-5m11 5l-5-5m5 5v-4m0 4h-4" />
                    </svg>
                    Fullscreen
                  </>
                )}
              </button>

              {/* Clear Button */}
              <button
                onClick={() => {
                  setHighlightedNodeId(null);
                  setSelectedNodeInfo(null);
                  setSearchQuery('');
                  setSearchMatchedNodeIds([]);
                  updateHighlightedNodes([]);
                }}
                className="px-4 py-2 bg-gray-600 text-white rounded-lg hover:bg-gray-700 transition-colors"
              >
                Clear
              </button>
            </div>
          }
        />

        <PageSection>
          <div
            className={cn(
              "bg-white rounded-xl shadow-sm border border-gray-200 overflow-hidden memory-graph-container",
              isFullscreen ? "h-screen w-screen fixed inset-0 z-50 rounded-none border-none" : ""
            )}
            style={isFullscreen ? { height: '100vh', width: '100vw' } : { height: 'calc(100vh - 280px)', width: '100%' }}
          >
          {state.error ? (
            <div className="flex items-center justify-center h-full">
              <div className="text-center">
                <div className="w-12 h-12 bg-red-100 rounded-full flex items-center justify-center mx-auto mb-4">
                  <Network className="w-6 h-6 text-red-600" />
                </div>
                <h3 className="text-lg font-medium text-gray-900 mb-2">Error Loading Graph</h3>
                <p className="text-gray-500 mb-4">{state.error}</p>
                <button
                  onClick={handleRefresh}
                  className="px-4 py-2 bg-primary-600 text-white rounded-lg hover:bg-primary-700 transition-colors"
                >
                  Try Again
                </button>
              </div>
            </div>
          ) : state.loading ? (
            <div className="flex items-center justify-center h-full">
              <div className="text-center">
                <Loader className="w-8 h-8 text-primary-600 animate-spin mx-auto mb-4" />
                <h3 className="text-lg font-medium text-gray-900 mb-2">Loading Memory Graph</h3>
                <p className="text-gray-500">Fetching memory data and building visualization...</p>
              </div>
            </div>
          ) : !activeContainerId || activeContainerId === 'none' ? (
            <div className="flex items-center justify-center h-full">
              <div className="text-center">
                <div className="w-16 h-16 bg-orange-100 rounded-full flex items-center justify-center mx-auto mb-4">
                  <Server className="w-8 h-8 text-orange-600" />
                </div>
                <h3 className="text-lg font-semibold text-gray-900 mb-2">No Container Connected</h3>
                <p className="text-gray-500 mb-4">
                  Please connect to a container in the Containers tab to access memory data
                </p>
                <div className="flex items-center space-x-4 text-sm text-gray-400">
                  <div className="flex items-center space-x-2">
                    <Database className="w-4 h-4" />
                    <span>PostgreSQL + Qdrant</span>
                  </div>
                  <div className="flex items-center space-x-2">
                    <Network className="w-4 h-4" />
                    <span>React Flow</span>
                  </div>
                </div>
              </div>
            </div>
          ) : !state.selectedUserId ? (
            <div className="flex items-center justify-center h-full">
              <div className="text-center">
                <div className="w-16 h-16 bg-primary-100 rounded-full flex items-center justify-center mx-auto mb-4">
                  <Users className="w-8 h-8 text-primary-600" />
                </div>
                <h3 className="text-lg font-semibold text-gray-900 mb-2">Select a User</h3>
                <p className="text-gray-500 mb-4">
                  Choose a user from the dropdown to visualize their memory graph
                </p>
                <div className="flex items-center space-x-4 text-sm text-gray-400">
                  <div className="flex items-center space-x-2">
                    <Database className="w-4 h-4" />
                    <span>PostgreSQL + Qdrant</span>
                  </div>
                  <div className="flex items-center space-x-2">
                    <Network className="w-4 h-4" />
                    <span>React Flow</span>
                  </div>
                </div>
              </div>
            </div>
          ) : nodes.length === 0 ? (
            <div className="flex items-center justify-center h-full">
              <div className="text-center">
                <div className="w-16 h-16 bg-gray-100 rounded-full flex items-center justify-center mx-auto mb-4">
                  <Network className="w-8 h-8 text-gray-400" />
                </div>
                <h3 className="text-lg font-semibold text-gray-900 mb-2">No Memory Data</h3>
                <p className="text-gray-500">
                  No memory graph data available for this user
                </p>
              </div>
            </div>
          ) : (
            <div className="w-full h-full">
              <ReactFlowProvider>
                <ReactFlow
                  nodes={nodes}
                  edges={edges}
                  onNodesChange={onNodesChange}
                  onEdgesChange={onEdgesChange}
                  nodeTypes={nodeTypes}
                  onNodeClick={handleNodeClick}
                  onNodeDoubleClick={handleNodeDoubleClick}
                  onPaneClick={handlePaneClick}
                  fitView
                  fitViewOptions={{
                    padding: 0.1,
                    duration: 800
                  }}
                  minZoom={0.02}
                  maxZoom={3}
                  attributionPosition="bottom-left"
                >
                  <Background variant={BackgroundVariant.Dots} />
                  <Controls />
                  <MiniMap />
                  
                  {/* 全屏时显示退出按钮 */}
                  {isFullscreen && (
                    <Panel position="top-left">
                      <button
                        onClick={toggleFullscreen}
                        className="px-4 py-2 bg-red-600 text-white rounded-lg hover:bg-red-700 transition-colors flex items-center gap-2 shadow-lg"
                        title="Exit Fullscreen"
                      >
                        <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                        </svg>
                        Exit Fullscreen
                      </button>
                    </Panel>
                  )}
                  
                  {/* 全屏时显示搜索框 */}
                  {isFullscreen && (
                    <Panel position="top-center">
                      <div className="bg-white p-3 rounded-lg shadow-lg border border-gray-200">
                        <div className="flex items-center gap-2">
                          <Search className="w-4 h-4 text-gray-400" />
                          <input
                            type="text"
                            placeholder="Search nodes..."
                            value={searchQuery}
                            onChange={(e) => handleSearch(e.target.value)}
                            className="px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500 w-64"
                          />
                          {searchMatchedNodeIds.length > 0 && (
                            <span className="text-sm text-blue-600 bg-blue-50 px-2 py-1 rounded">
                              {searchMatchedNodeIds.length} matches
                            </span>
                          )}
                          <button
                            onClick={() => {
                              setHighlightedNodeId(null);
                              setSelectedNodeInfo(null);
                              setSearchQuery('');
                              setSearchMatchedNodeIds([]);
                              updateHighlightedNodes([]);
                            }}
                            className="px-3 py-2 bg-gray-600 text-white rounded-lg hover:bg-gray-700 transition-colors"
                          >
                            Clear
                          </button>
                        </div>
                      </div>
                    </Panel>
                  )}
                  
                  <Panel position="top-right">
                    <div className="bg-white p-3 rounded-lg shadow-sm border border-gray-200 text-sm">
                      <div className="font-medium text-gray-900 mb-1">Graph Statistics</div>
                      <div className="text-gray-600">
                        Nodes: {nodes.length} | Edges: {edges.length}
                      </div>
                      <div className="text-xs text-gray-500 mt-1">
                        Schemas: {nodes.filter(n => n.type === 'schema').length} | 
                        Topics: {nodes.filter(n => n.type === 'topic').length} | 
                        Memories: {nodes.filter(n => ['situation', 'event', 'evidence', 'thoughts', 'intentions', 'preferences', 'habits', 'capabilities', 'desires'].includes(n.type)).length} | 
                        Entities: {nodes.filter(n => ['person', 'emotion', 'concept', 'tool'].includes(n.type)).length}
                      </div>
                      
                      {highlightedNodeId && (
                        <div className="mt-3 pt-2 border-t border-gray-200">
                          <div className="flex items-center justify-between">
                            <div className="text-xs text-blue-600 font-medium">
                              🔍 Highlighting Active
                            </div>
                            <button
                              onClick={() => {
                                setHighlightedNodeId(null);
                                setSelectedNodeInfo(null);
                              }}
                              className="text-xs text-gray-400 hover:text-gray-600 px-2 py-1 rounded hover:bg-gray-100 transition-colors"
                              title="Clear highlighting (Esc)"
                            >
                              Clear
                            </button>
                          </div>
                          <div className="text-xs text-gray-500 mt-1">
                            Connected: {highlightedNodeId ? getConnectedElements(highlightedNodeId).connectedNodeIds.size - 1 : 0} nodes
                          </div>
                        </div>
                      )}
                    </div>
                  </Panel>

                  {selectedNodeInfo && (
                    <Panel position="bottom-right">
                      <div className="bg-white p-4 rounded-lg shadow-lg border border-gray-200 max-w-sm">
                        <div className="flex items-center justify-between mb-3">
                          <h3 className="font-semibold text-gray-900 capitalize">
                            {selectedNodeInfo.data.type} Details
                          </h3>
                          <button
                            onClick={() => setSelectedNodeInfo(null)}
                            className="text-gray-400 hover:text-gray-600 transition-colors"
                          >
                            <X className="w-4 h-4" />
                          </button>
                        </div>
                        
                        <div className="space-y-3">
                          <div>
                            <div className="text-sm font-medium text-gray-700 mb-1">Label</div>
                            <div className="text-sm text-gray-900">{selectedNodeInfo.data.label}</div>
                          </div>
                          
                          <div>
                            <div className="text-sm font-medium text-gray-700 mb-1">Content</div>
                            <div className="text-sm text-gray-900">{selectedNodeInfo.data.content}</div>
                          </div>
                          
                          {/* Entity-specific information */}
                          {selectedNodeInfo.data.entityType && (
                            <div>
                              <div className="text-sm font-medium text-gray-700 mb-1">Entity Type</div>
                              <div className="text-sm text-gray-900">{selectedNodeInfo.data.entityType}</div>
                            </div>
                          )}
                          
                          {selectedNodeInfo.data.entityValue && (
                            <div>
                              <div className="text-sm font-medium text-gray-700 mb-1">Entity Value</div>
                              <div className="text-sm text-gray-900">{selectedNodeInfo.data.entityValue}</div>
                            </div>
                          )}

                          {/* Perception for entity nodes */}
                          {selectedNodeInfo.data.perception && selectedNodeInfo.data.perception.length > 0 && (
                            <div>
                              <div className="text-sm font-medium text-gray-700 mb-2">Perception</div>
                              <div className="space-y-2">
                                {selectedNodeInfo.data.perception.map((perception, index) => (
                                  <div key={index} className="p-2 bg-purple-50 border border-purple-200 rounded">
                                    <div className="text-xs text-gray-800 leading-relaxed">
                                      {perception.content}
                                    </div>
                                    <div className="text-[10px] text-gray-500 mt-1">
                                      {new Date(perception.generated_at).toLocaleString('zh-CN', {
                                        year: 'numeric',
                                        month: '2-digit',
                                        day: '2-digit',
                                        hour: '2-digit',
                                        minute: '2-digit'
                                      })}
                                    </div>
                                  </div>
                                ))}
                              </div>
                            </div>
                          )}

                          {selectedNodeInfo.data.entities && (
                            <div>
                              <div className="text-sm font-medium text-gray-700 mb-2">Entities</div>
                              <div className="space-y-2">
                                {selectedNodeInfo.data.entities.Person.length > 0 && (
                                  <div>
                                    <span className="text-xs font-medium text-blue-600">People:</span>
                                    <div className="flex flex-wrap gap-1 mt-1">
                                      {selectedNodeInfo.data.entities.Person.map((person, index) => (
                                        <span key={index} className="px-2 py-1 text-xs bg-blue-100 text-blue-700 rounded">
                                          {person}
                                        </span>
                                      ))}
                                    </div>
                                  </div>
                                )}
                                {selectedNodeInfo.data.entities.Emotion.length > 0 && (
                                  <div>
                                    <span className="text-xs font-medium text-red-600">Emotions:</span>
                                    <div className="flex flex-wrap gap-1 mt-1">
                                      {selectedNodeInfo.data.entities.Emotion.map((emotion, index) => (
                                        <span key={index} className="px-2 py-1 text-xs bg-red-100 text-red-700 rounded">
                                          {emotion}
                                        </span>
                                      ))}
                                    </div>
                                  </div>
                                )}
                                {selectedNodeInfo.data.entities.Concept.length > 0 && (
                                  <div>
                                    <span className="text-xs font-medium text-green-600">Concepts:</span>
                                    <div className="flex flex-wrap gap-1 mt-1">
                                      {selectedNodeInfo.data.entities.Concept.map((concept, index) => (
                                        <span key={index} className="px-2 py-1 text-xs bg-green-100 text-green-700 rounded">
                                          {concept}
                                        </span>
                                      ))}
                                    </div>
                                  </div>
                                )}
                                {selectedNodeInfo.data.entities.Tool.length > 0 && (
                                  <div>
                                    <span className="text-xs font-medium text-orange-600">Tools:</span>
                                    <div className="flex flex-wrap gap-1 mt-1">
                                      {selectedNodeInfo.data.entities.Tool.map((tool, index) => (
                                        <span key={index} className="px-2 py-1 text-xs bg-orange-100 text-orange-700 rounded">
                                          {tool}
                                        </span>
                                      ))}
                                    </div>
                                  </div>
                                )}
                              </div>
                            </div>
                          )}

                          {/* Time Information Section */}
                          {(selectedNodeInfo.data.logTimestamp || selectedNodeInfo.data.actualTimestamp || 
                            selectedNodeInfo.data['start-time-stamp'] || selectedNodeInfo.data['end-time-stamp'] ||
                            selectedNodeInfo.data['time-series-note']) && (
                            <div>
                              <div className="text-sm font-medium text-gray-700 mb-1">Time Information</div>
                              <div className="text-xs text-gray-600 space-y-1">
                                {selectedNodeInfo.data.logTimestamp && (
                                  <div>Log: {new Date(selectedNodeInfo.data.logTimestamp).toLocaleString()}</div>
                                )}
                                {selectedNodeInfo.data.actualTimestamp && (
                                  <div>Actual: {new Date(selectedNodeInfo.data.actualTimestamp).toLocaleString()}</div>
                                )}
                                {selectedNodeInfo.data['start-time-stamp'] && (
                                  <div>Start: {
                                    isNaN(new Date(selectedNodeInfo.data['start-time-stamp']).getTime()) 
                                      ? selectedNodeInfo.data['start-time-stamp']
                                      : new Date(selectedNodeInfo.data['start-time-stamp']).toLocaleString()
                                  }</div>
                                )}
                                {selectedNodeInfo.data['end-time-stamp'] && (
                                  <div>End: {
                                    isNaN(new Date(selectedNodeInfo.data['end-time-stamp']).getTime()) 
                                      ? selectedNodeInfo.data['end-time-stamp']
                                      : new Date(selectedNodeInfo.data['end-time-stamp']).toLocaleString()
                                  }</div>
                                )}
                              </div>
                              
                              {/* Time Series Note */}
                              {selectedNodeInfo.data['time-series-note'] && (
                                <div className="mt-2 p-2 bg-blue-50 border border-blue-200 rounded">
                                  <div className="text-xs font-medium text-blue-800 mb-1">Time Series Note:</div>
                                  <div className="text-xs text-blue-900">{selectedNodeInfo.data['time-series-note']}</div>
                                </div>
                              )}
                            </div>
                          )}

                          <div>
                            <div className="text-sm font-medium text-gray-700 mb-1">Hierarchy</div>
                            <div className="text-xs text-gray-600">
                              Level: {selectedNodeInfo.data.level} | Children: {selectedNodeInfo.data.childrenIds.length}
                            </div>
                          </div>

                          {highlightedNodeId === selectedNodeInfo.id && (
                            <div>
                              <div className="text-sm font-medium text-gray-700 mb-1">Network</div>
                              <div className="text-xs text-gray-600">
                                Connected to: {getConnectedElements(selectedNodeInfo.id).connectedNodeIds.size - 1} nodes
                              </div>
                              <div className="text-xs text-blue-600 mt-1">
                                💡 Click elsewhere or press Esc to clear highlighting
                              </div>
                            </div>
                          )}
                        </div>
                      </div>
                    </Panel>
                  )}
                </ReactFlow>
              </ReactFlowProvider>
            </div>
          )}
          </div>
        </PageSection>
      </PageLayout>
    </>
  );
}; 
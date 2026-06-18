import React, { useState, useEffect, useMemo } from 'react';
import {
  Search,
  Filter,
  Shield,
  Globe,
  Lock,
  Unlock,
  Users,
  Server,
  Activity,
  ChevronRight,
  ChevronDown,
  ChevronUp,
  ExternalLink,
  Copy,
  Download,
  Hash,
  Zap,
  Radio,
  Code,
  FileJson,
  AlertCircle,
  CheckCircle,
  XCircle,
  Wifi,
  ArrowUpRight,
  TrendingUp,
  RefreshCw,
} from 'lucide-react';
import { cn } from '../utils/helpers';
import { endpointsApi } from '../services/api';
import { PageLayout, PageHeader, PageSection, Card } from './common';

interface Endpoint {
  endpoint_path: string;
  endpoint_type: string;
  endpoint_stack: string;
  endpoint_caller: string[];
  endpoint_requirement: string;
  endpoint_payload: string;
  endpoint_protection: string;
  is_routing: boolean;
  routing_target: string | null;
  description: string;
}

interface FilterState {
  type: string[];
  protection: string[];
  caller: string[];
  stack: string[];
  routing: 'all' | 'routing' | 'non-routing';
}

const METHOD_COLORS: Record<string, string> = {
  GET: 'bg-blue-100 text-blue-800 border-blue-200',
  POST: 'bg-green-100 text-green-800 border-green-200',
  PUT: 'bg-yellow-100 text-yellow-800 border-yellow-200',
  DELETE: 'bg-red-100 text-red-800 border-red-200',
  PATCH: 'bg-purple-100 text-purple-800 border-purple-200',
  WEBSOCKET: 'bg-indigo-100 text-indigo-800 border-indigo-200',
  ALL: 'bg-gray-100 text-gray-800 border-gray-200',
};

const PROTECTION_ICONS: Record<string, React.ReactNode> = {
  HMAC: <Shield className="w-4 h-4 text-orange-500" />,
  JWT: <Lock className="w-4 h-4 text-green-500" />,
  None: <Unlock className="w-4 h-4 text-gray-400" />,
};

const CALLER_COLORS: Record<string, string> = {
  client: 'bg-blue-50 text-blue-700 border-blue-200',
  admin: 'bg-purple-50 text-purple-700 border-purple-200',
  monitor: 'bg-yellow-50 text-yellow-700 border-yellow-200',
  agent: 'bg-green-50 text-green-700 border-green-200',
  container: 'bg-orange-50 text-orange-700 border-orange-200',
  object_service: 'bg-pink-50 text-pink-700 border-pink-200',
};

export const EndpointsExplorer: React.FC = () => {
  const [endpoints, setEndpoints] = useState<Endpoint[]>([]);
  const [loading, setLoading] = useState(true);
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedEndpoint, setSelectedEndpoint] = useState<Endpoint | null>(null);
  const [viewMode, setViewMode] = useState<'cards' | 'table'>('cards');
  const [expandedGroups, setExpandedGroups] = useState<Set<string>>(new Set());
  const [showFilters, setShowFilters] = useState(false);
  const [filters, setFilters] = useState<FilterState>({
    type: [],
    protection: [],
    caller: [],
    stack: [],
    routing: 'all',
  });

  // Load endpoints data
  useEffect(() => {
    loadEndpoints();
  }, []);

  const loadEndpoints = async () => {
    setLoading(true);
    try {
      // Use the API endpoint to fetch endpoints data
      const data = await endpointsApi.getAllEndpoints();

      setEndpoints(data);

      // Auto-expand some groups
      const initialExpanded = new Set<string>();
      const groups = groupEndpointsByPath(data);
      Object.keys(groups).slice(0, 3).forEach(group => {
        initialExpanded.add(group);
      });
      setExpandedGroups(initialExpanded);
    } catch (error) {
      console.error('Failed to load endpoints:', error);
      // Use sample data as fallback
      setEndpoints([]);
    } finally {
      setLoading(false);
    }
  };

  // Group endpoints by path prefix
  const groupEndpointsByPath = (endpoints: Endpoint[]) => {
    const groups: Record<string, Endpoint[]> = {};
    endpoints.forEach(endpoint => {
      const parts = endpoint.endpoint_path.split('/').filter(Boolean);
      const group = parts[0] || 'root';
      if (!groups[group]) groups[group] = [];
      groups[group].push(endpoint);
    });
    return groups;
  };

  // Filter endpoints
  const filteredEndpoints = useMemo(() => {
    return endpoints.filter(endpoint => {
      // Search filter
      if (searchQuery) {
        const query = searchQuery.toLowerCase();
        if (
          !endpoint.endpoint_path.toLowerCase().includes(query) &&
          !endpoint.description.toLowerCase().includes(query) &&
          !endpoint.endpoint_type.toLowerCase().includes(query)
        ) {
          return false;
        }
      }

      // Type filter
      if (filters.type.length > 0 && !filters.type.includes(endpoint.endpoint_type)) {
        return false;
      }

      // Protection filter
      if (filters.protection.length > 0 && !filters.protection.includes(endpoint.endpoint_protection)) {
        return false;
      }

      // Caller filter
      if (filters.caller.length > 0) {
        const hasMatchingCaller = endpoint.endpoint_caller.some(caller =>
          filters.caller.includes(caller)
        );
        if (!hasMatchingCaller) return false;
      }

      // Stack filter
      if (filters.stack.length > 0 && !filters.stack.includes(endpoint.endpoint_stack)) {
        return false;
      }

      // Routing filter
      if (filters.routing === 'routing' && !endpoint.is_routing) return false;
      if (filters.routing === 'non-routing' && endpoint.is_routing) return false;

      return true;
    });
  }, [endpoints, searchQuery, filters]);

  // Get unique values for filters
  const uniqueTypes = [...new Set(endpoints.map(e => e.endpoint_type))];
  const uniqueProtections = [...new Set(endpoints.map(e => e.endpoint_protection))];
  const uniqueCallers = [...new Set(endpoints.flatMap(e => e.endpoint_caller))];
  const uniqueStacks = [...new Set(endpoints.map(e => e.endpoint_stack))];

  // Calculate statistics
  const stats = useMemo(() => {
    const total = filteredEndpoints.length;
    const byType = filteredEndpoints.reduce((acc, e) => {
      acc[e.endpoint_type] = (acc[e.endpoint_type] || 0) + 1;
      return acc;
    }, {} as Record<string, number>);

    const protected_ = filteredEndpoints.filter(e => e.endpoint_protection !== 'None').length;
    const routing = filteredEndpoints.filter(e => e.is_routing).length;
    const websocket = filteredEndpoints.filter(e => e.endpoint_type === 'WEBSOCKET').length;

    return { total, byType, protected: protected_, routing, websocket };
  }, [filteredEndpoints]);

  // Toggle filter
  const toggleFilter = (category: keyof FilterState, value: string) => {
    if (category === 'routing') return;

    setFilters(prev => ({
      ...prev,
      [category]: prev[category].includes(value)
        ? prev[category].filter(v => v !== value)
        : [...prev[category], value]
    }));
  };

  // Copy endpoint path
  const copyPath = (path: string) => {
    navigator.clipboard.writeText(path);
  };

  // Export endpoints
  const exportEndpoints = () => {
    const data = JSON.stringify(filteredEndpoints, null, 2);
    const blob = new Blob([data], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'endpoints.json';
    a.click();
  };

  // Render endpoint card
  const renderEndpointCard = (endpoint: Endpoint) => (
    <div
      key={`${endpoint.endpoint_path}-${endpoint.endpoint_type}`}
      className="bg-white rounded-lg border border-gray-200 p-4 hover:shadow-md transition-shadow cursor-pointer"
      onClick={() => setSelectedEndpoint(endpoint)}
    >
      <div className="flex items-start justify-between mb-2">
        <div className="flex items-center space-x-2">
          <span className={cn(
            "px-2 py-1 text-xs font-medium rounded border",
            METHOD_COLORS[endpoint.endpoint_type] || METHOD_COLORS.ALL
          )}>
            {endpoint.endpoint_type}
          </span>
          {PROTECTION_ICONS[endpoint.endpoint_protection]}
          {endpoint.is_routing && (
            <ArrowUpRight className="w-4 h-4 text-blue-500" />
          )}
        </div>
        <button
          onClick={(e) => {
            e.stopPropagation();
            copyPath(endpoint.endpoint_path);
          }}
          className="text-gray-400 hover:text-gray-600"
        >
          <Copy className="w-4 h-4" />
        </button>
      </div>

      <div className="font-mono text-sm text-gray-800 mb-2 break-all">
        {endpoint.endpoint_path}
      </div>

      <p className="text-sm text-gray-600 mb-3 line-clamp-2">
        {endpoint.description}
      </p>

      <div className="flex flex-wrap gap-1">
        {endpoint.endpoint_caller.map(caller => (
          <span
            key={caller}
            className={cn(
              "px-2 py-0.5 text-xs rounded-full border",
              CALLER_COLORS[caller] || 'bg-gray-50 text-gray-700 border-gray-200'
            )}
          >
            {caller}
          </span>
        ))}
      </div>
    </div>
  );

  // Render endpoint detail modal
  const renderDetailModal = () => {
    if (!selectedEndpoint) return null;

    return (
      <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50 p-4">
        <div className="bg-white rounded-lg max-w-3xl w-full max-h-[90vh] overflow-auto">
          <div className="p-6 border-b border-gray-200">
            <div className="flex items-start justify-between">
              <div>
                <div className="flex items-center space-x-3 mb-2">
                  <span className={cn(
                    "px-3 py-1 text-sm font-medium rounded-lg border",
                    METHOD_COLORS[selectedEndpoint.endpoint_type] || METHOD_COLORS.ALL
                  )}>
                    {selectedEndpoint.endpoint_type}
                  </span>
                  <span className="flex items-center space-x-1">
                    {PROTECTION_ICONS[selectedEndpoint.endpoint_protection]}
                    <span className="text-sm text-gray-600">{selectedEndpoint.endpoint_protection}</span>
                  </span>
                </div>
                <h2 className="text-xl font-mono font-semibold text-gray-900">
                  {selectedEndpoint.endpoint_path}
                </h2>
              </div>
              <button
                onClick={() => setSelectedEndpoint(null)}
                className="text-gray-400 hover:text-gray-600"
              >
                <XCircle className="w-6 h-6" />
              </button>
            </div>
          </div>

          <div className="p-6 space-y-4">
            <div>
              <h3 className="text-sm font-medium text-gray-500 mb-1">Description</h3>
              <p className="text-gray-900">{selectedEndpoint.description}</p>
            </div>

            <div className="grid grid-cols-2 gap-4">
              <div>
                <h3 className="text-sm font-medium text-gray-500 mb-1">Stack</h3>
                <span className="inline-flex items-center space-x-1">
                  {selectedEndpoint.endpoint_stack === 'ws' ? (
                    <Wifi className="w-4 h-4 text-indigo-500" />
                  ) : (
                    <Globe className="w-4 h-4 text-blue-500" />
                  )}
                  <span className="text-gray-900">{selectedEndpoint.endpoint_stack}</span>
                </span>
              </div>

              <div>
                <h3 className="text-sm font-medium text-gray-500 mb-1">Routing</h3>
                <span className="flex items-center space-x-2">
                  {selectedEndpoint.is_routing ? (
                    <>
                      <CheckCircle className="w-4 h-4 text-green-500" />
                      <span className="text-gray-900">Yes → {selectedEndpoint.routing_target}</span>
                    </>
                  ) : (
                    <>
                      <XCircle className="w-4 h-4 text-gray-400" />
                      <span className="text-gray-900">No</span>
                    </>
                  )}
                </span>
              </div>
            </div>

            <div>
              <h3 className="text-sm font-medium text-gray-500 mb-2">Allowed Callers</h3>
              <div className="flex flex-wrap gap-2">
                {selectedEndpoint.endpoint_caller.map(caller => (
                  <span
                    key={caller}
                    className={cn(
                      "px-3 py-1 text-sm rounded-full border",
                      CALLER_COLORS[caller] || 'bg-gray-50 text-gray-700 border-gray-200'
                    )}
                  >
                    {caller}
                  </span>
                ))}
              </div>
            </div>

            {selectedEndpoint.endpoint_requirement !== 'None' && (
              <div>
                <h3 className="text-sm font-medium text-gray-500 mb-1">Requirements</h3>
                <div className="bg-gray-50 rounded-lg p-3">
                  <code className="text-sm text-gray-800">
                    {selectedEndpoint.endpoint_requirement}
                  </code>
                </div>
              </div>
            )}

            {selectedEndpoint.endpoint_payload !== 'None' && (
              <div>
                <h3 className="text-sm font-medium text-gray-500 mb-1">Payload</h3>
                <div className="bg-gray-900 text-gray-100 rounded-lg p-3 overflow-x-auto">
                  <pre className="text-sm">
                    {selectedEndpoint.endpoint_payload.startsWith('{')
                      ? JSON.stringify(JSON.parse(selectedEndpoint.endpoint_payload), null, 2)
                      : selectedEndpoint.endpoint_payload}
                  </pre>
                </div>
              </div>
            )}
          </div>
        </div>
      </div>
    );
  };

  const groupedEndpoints = useMemo(() => groupEndpointsByPath(filteredEndpoints), [filteredEndpoints]);

  const formatLastUpdate = () => {
    return new Date().toLocaleTimeString();
  };

  const headerActions = (
    <>
      <button
        onClick={exportEndpoints}
        className="px-4 py-2 bg-gray-100 text-gray-700 rounded-lg flex items-center space-x-2 hover:bg-gray-200 transition-colors"
      >
        <Download className="w-4 h-4" />
        <span>Export</span>
      </button>
      <button
        onClick={loadEndpoints}
        disabled={loading}
        className={cn(
          "px-4 py-2 bg-primary-600 text-white rounded-lg flex items-center space-x-2",
          "hover:bg-primary-700 transition-colors",
          "disabled:opacity-50 disabled:cursor-not-allowed"
        )}
      >
        <RefreshCw className={cn("w-4 h-4", loading && "animate-spin")} />
        <span>Refresh</span>
      </button>
      <div className="flex bg-white border border-gray-300 rounded-lg">
        <button
          onClick={() => setViewMode('cards')}
          className={cn(
            "px-3 py-2 rounded-l-lg transition-colors",
            viewMode === 'cards' ? 'bg-primary-600 text-white' : 'text-gray-600 hover:bg-gray-50'
          )}
        >
          Cards
        </button>
        <button
          onClick={() => setViewMode('table')}
          className={cn(
            "px-3 py-2 rounded-r-lg transition-colors",
            viewMode === 'table' ? 'bg-primary-600 text-white' : 'text-gray-600 hover:bg-gray-50'
          )}
        >
          Table
        </button>
      </div>
    </>
  );

  return (
    <PageLayout>
      {/* Header */}
      <PageHeader
        title="API Endpoints Explorer"
        subtitle="Browse and search all available API endpoints"
        icon={Code}
        iconGradient="from-indigo-500 to-purple-600"
        lastUpdate={formatLastUpdate()}
        dataCount={`${stats.total} endpoints`}
        actions={headerActions}
      />

      {/* Statistics */}
      <PageSection>
        <div className="grid grid-cols-1 md:grid-cols-3 lg:grid-cols-5 gap-4">
          {[
            {
              title: 'Total Endpoints',
              value: stats.total,
              icon: Hash,
              color: 'from-blue-500 to-blue-600'
            },
            {
              title: 'Protected',
              value: stats.protected,
              icon: Shield,
              color: 'from-orange-500 to-orange-600'
            },
            {
              title: 'Routing',
              value: stats.routing,
              icon: ArrowUpRight,
              color: 'from-green-500 to-green-600'
            },
            {
              title: 'WebSocket',
              value: stats.websocket,
              icon: Wifi,
              color: 'from-indigo-500 to-indigo-600'
            },
            {
              title: 'REST APIs',
              value: stats.total - stats.websocket,
              icon: Globe,
              color: 'from-purple-500 to-purple-600'
            },
          ].map((stat, index) => {
            const Icon = stat.icon;
            return (
              <Card key={index} padding="sm">
                <div className="flex items-center justify-between mb-3">
                  <div className={cn(
                    "w-10 h-10 rounded-lg flex items-center justify-center",
                    "bg-gradient-to-br text-white",
                    stat.color
                  )}>
                    <Icon className="w-5 h-5" />
                  </div>
                </div>
                <div>
                  <p className="text-2xl font-bold text-gray-900">{stat.value}</p>
                  <p className="text-sm text-gray-500 mt-1">{stat.title}</p>
                </div>
              </Card>
            );
          })}
        </div>
      </PageSection>

      {/* Search and Filters */}
      <Card>
        <div
          className="flex items-center justify-between cursor-pointer hover:bg-gray-50 -m-6 p-4 mb-0"
          onClick={() => setShowFilters(!showFilters)}
        >
          <div className="flex items-center space-x-2">
            <Filter className="w-5 h-5 text-gray-500" />
            <span className="font-medium text-gray-700">Search & Filters</span>
          </div>
          {showFilters ? <ChevronUp className="w-5 h-5 text-gray-500" /> : <ChevronDown className="w-5 h-5 text-gray-500" />}
        </div>

        {showFilters && (
          <div className="space-y-4 mt-4">
            {/* Search */}
            <div className="relative">
              <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 w-5 h-5 text-gray-400" />
              <input
                type="text"
                placeholder="Search by path, description, or method..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                className="w-full pl-10 pr-4 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary-500"
              />
            </div>

            {/* Filters */}
            <div className="space-y-3">
              {/* Method Type Filter */}
              <div>
                <label className="text-sm font-medium text-gray-700 mb-2 block">Method Type</label>
                <div className="flex flex-wrap gap-2">
                  {uniqueTypes.map(type => (
                    <button
                      key={type}
                      onClick={() => toggleFilter('type', type)}
                      className={cn(
                        "px-3 py-1 rounded-lg border transition-colors",
                        filters.type.includes(type)
                          ? METHOD_COLORS[type] || METHOD_COLORS.ALL
                          : 'bg-white border-gray-300 text-gray-600 hover:bg-gray-50'
                      )}
                    >
                      {type}
                    </button>
                  ))}
                </div>
              </div>

              {/* Protection Filter */}
              <div>
                <label className="text-sm font-medium text-gray-700 mb-2 block">Protection</label>
                <div className="flex flex-wrap gap-2">
                  {uniqueProtections.map(protection => (
                    <button
                      key={protection}
                      onClick={() => toggleFilter('protection', protection)}
                      className={cn(
                        "px-3 py-1 rounded-lg border flex items-center space-x-1 transition-colors",
                        filters.protection.includes(protection)
                          ? 'bg-primary-100 border-primary-300 text-primary-700'
                          : 'bg-white border-gray-300 text-gray-600 hover:bg-gray-50'
                      )}
                    >
                      {PROTECTION_ICONS[protection]}
                      <span>{protection}</span>
                    </button>
                  ))}
                </div>
              </div>

              {/* Caller Filter */}
              <div>
                <label className="text-sm font-medium text-gray-700 mb-2 block">Caller Type</label>
                <div className="flex flex-wrap gap-2">
                  {uniqueCallers.map(caller => (
                    <button
                      key={caller}
                      onClick={() => toggleFilter('caller', caller)}
                      className={cn(
                        "px-3 py-1 rounded-lg border transition-colors",
                        filters.caller.includes(caller)
                          ? CALLER_COLORS[caller]
                          : 'bg-white border-gray-300 text-gray-600 hover:bg-gray-50'
                      )}
                    >
                      {caller}
                    </button>
                  ))}
                </div>
              </div>

              {/* Routing Filter */}
              <div>
                <label className="text-sm font-medium text-gray-700 mb-2 block">Routing</label>
                <div className="flex gap-2">
                  {(['all', 'routing', 'non-routing'] as const).map(option => (
                    <button
                      key={option}
                      onClick={() => setFilters(prev => ({ ...prev, routing: option }))}
                      className={cn(
                        "px-3 py-1 rounded-lg border transition-colors",
                        filters.routing === option
                          ? 'bg-primary-100 border-primary-300 text-primary-700'
                          : 'bg-white border-gray-300 text-gray-600 hover:bg-gray-50'
                      )}
                    >
                      {option === 'all' ? 'All' : option === 'routing' ? 'Routing Only' : 'Non-Routing'}
                    </button>
                  ))}
                </div>
              </div>
            </div>
          </div>
        )}
      </Card>

      {/* Endpoints List */}
      {loading ? (
        <Card>
          <div className="flex items-center justify-center py-12">
            <Activity className="w-8 h-8 animate-spin text-primary-500" />
          </div>
        </Card>
      ) : viewMode === 'cards' ? (
        <PageSection>
          {Object.entries(groupedEndpoints).map(([group, endpoints]) => (
            <Card key={group} padding="none">
              <button
                onClick={() => setExpandedGroups(prev => {
                  const next = new Set(prev);
                  if (next.has(group)) {
                    next.delete(group);
                  } else {
                    next.add(group);
                  }
                  return next;
                })}
                className="w-full px-4 py-3 flex items-center justify-between hover:bg-gray-50 transition-colors"
              >
                <div className="flex items-center space-x-3">
                  {expandedGroups.has(group) ? (
                    <ChevronDown className="w-5 h-5 text-gray-500" />
                  ) : (
                    <ChevronRight className="w-5 h-5 text-gray-500" />
                  )}
                  <span className="font-medium text-gray-900">/{group}</span>
                  <span className="px-2 py-0.5 bg-gray-100 text-gray-600 text-xs rounded-full">
                    {endpoints.length}
                  </span>
                </div>
              </button>

              {expandedGroups.has(group) && (
                <div className="px-4 pb-4 grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                  {endpoints.map(renderEndpointCard)}
                </div>
              )}
            </Card>
          ))}
        </PageSection>
      ) : (
        <Card>
          <div className="overflow-x-auto">
            <table className="min-w-full">
              <thead>
                <tr className="border-b border-gray-200">
                  <th className="text-left py-3 px-4 text-sm font-medium text-gray-700">Method</th>
                  <th className="text-left py-3 px-4 text-sm font-medium text-gray-700">Path</th>
                  <th className="text-left py-3 px-4 text-sm font-medium text-gray-700">Description</th>
                  <th className="text-left py-3 px-4 text-sm font-medium text-gray-700">Protection</th>
                  <th className="text-left py-3 px-4 text-sm font-medium text-gray-700">Callers</th>
                  <th className="text-left py-3 px-4 text-sm font-medium text-gray-700">Routing</th>
                </tr>
              </thead>
              <tbody>
                {filteredEndpoints.map((endpoint, index) => (
                  <tr
                    key={`${endpoint.endpoint_path}-${endpoint.endpoint_type}`}
                    className={cn(
                      "cursor-pointer hover:bg-gray-100",
                      index % 2 === 0 ? 'bg-white' : 'bg-gray-50'
                    )}
                    onClick={() => setSelectedEndpoint(endpoint)}
                  >
                    <td className="py-3 px-4">
                      <span className={cn(
                        "px-2 py-1 text-xs font-medium rounded border",
                        METHOD_COLORS[endpoint.endpoint_type] || METHOD_COLORS.ALL
                      )}>
                        {endpoint.endpoint_type}
                      </span>
                    </td>
                    <td className="py-3 px-4">
                      <code className="text-sm text-gray-900">{endpoint.endpoint_path}</code>
                    </td>
                    <td className="py-3 px-4 text-sm text-gray-600 max-w-md truncate">
                      {endpoint.description}
                    </td>
                    <td className="py-3 px-4">
                      <span className="flex items-center space-x-1">
                        {PROTECTION_ICONS[endpoint.endpoint_protection]}
                        <span className="text-sm text-gray-600">{endpoint.endpoint_protection}</span>
                      </span>
                    </td>
                    <td className="py-3 px-4">
                      <div className="flex flex-wrap gap-1">
                        {endpoint.endpoint_caller.map(caller => (
                          <span
                            key={caller}
                            className="px-2 py-0.5 text-xs rounded-full border bg-gray-50 text-gray-700 border-gray-200"
                          >
                            {caller}
                          </span>
                        ))}
                      </div>
                    </td>
                    <td className="py-3 px-4">
                      {endpoint.is_routing ? (
                        <span className="flex items-center space-x-1 text-sm">
                          <ArrowUpRight className="w-4 h-4 text-blue-500" />
                          <span className="text-gray-600">{endpoint.routing_target}</span>
                        </span>
                      ) : (
                        <span className="text-gray-400 text-sm">-</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      {/* Detail Modal */}
      {renderDetailModal()}
    </PageLayout>
  );
};
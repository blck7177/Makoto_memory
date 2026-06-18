import React, { useState, useEffect } from 'react';
import {
  Server,
  Users,
  User,
  Clock,
  ChevronDown,
  ChevronRight,
  RefreshCw,
  Trash2,
  Database,
  Activity,
  MapPin,
  Search
} from 'lucide-react';
import { brokerApi } from '../services/api';
import type { DatabaseUsersResponse, DatabaseWithUsers } from '../services/api';
import { formatTimeAgoLocal } from '../utils/helpers';
import { cn } from '../utils/helpers';
import {
  PageLayout,
  PageHeader,
  Card,
  PageSection,
  StatusBadge,
  StatCard,
  InfoItem
} from './common';

export const ContainerUserMappings: React.FC = () => {
  const [data, setData] = useState<DatabaseUsersResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [expandedContainers, setExpandedContainers] = useState<Set<string>>(new Set());
  const [lastRefresh, setLastRefresh] = useState<Date>(new Date());
  const [resetting, setResetting] = useState(false);
  const [searchTerm, setSearchTerm] = useState('');

  const fetchData = async () => {
    try {
      setLoading(true);
      setError(null);
      const response = await brokerApi.getDatabaseUsers();
      setData(response);
      setLastRefresh(new Date());
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to fetch data');
      console.error('Failed to fetch data:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData();

    // Auto-refresh every 30 seconds
    const interval = setInterval(fetchData, 30000);

    return () => clearInterval(interval);
  }, []);

  const toggleContainer = (containerId: string) => {
    const newExpanded = new Set(expandedContainers);
    if (newExpanded.has(containerId)) {
      newExpanded.delete(containerId);
    } else {
      newExpanded.add(containerId);
    }
    setExpandedContainers(newExpanded);
  };

  const handleResetContainers = async () => {
    if (!confirm('Are you sure you want to reset all container mappings? This will delete all containers and their user mappings. This action cannot be undone!')) {
      return;
    }

    try {
      setResetting(true);
      await brokerApi.resetContainerMappings();
      await fetchData();
    } catch (err) {
      console.error('Failed to reset container mappings:', err);
      alert(`Failed to reset container mappings: ${err instanceof Error ? err.message : 'Unknown error'}`);
    } finally {
      setResetting(false);
    }
  };

  const formatDate = (dateStr: string | null) => {
    if (!dateStr) return 'N/A';
    return new Date(dateStr).toLocaleString();
  };

  const getFilteredContainers = () => {
    if (!data) return [];
    if (!searchTerm) return data.databases;

    return data.databases.filter(container =>
      container.container_name.toLowerCase().includes(searchTerm.toLowerCase()) ||
      container.internal_ip.includes(searchTerm) ||
      container.container_id.toLowerCase().includes(searchTerm.toLowerCase()) ||
      container.users.some(user =>
        user.username.toLowerCase().includes(searchTerm.toLowerCase()) ||
        user.user_id.toLowerCase().includes(searchTerm.toLowerCase())
      )
    );
  };

  if (loading && !data) {
    return (
      <PageLayout>
        <div className="animate-pulse">
          <div className="h-32 bg-gray-200 rounded-xl mb-6"></div>
          <div className="space-y-4">
            <div className="h-24 bg-gray-200 rounded-xl"></div>
            <div className="h-24 bg-gray-200 rounded-xl"></div>
          </div>
        </div>
      </PageLayout>
    );
  }

  if (error) {
    return (
      <PageLayout>
        <Card>
          <div className="text-center py-8">
            <div className="text-red-600 mb-4">
              <Activity className="w-12 h-12 mx-auto" />
            </div>
            <h3 className="text-lg font-semibold text-gray-900 mb-2">Error Loading Data</h3>
            <p className="text-gray-600 mb-4">{error}</p>
            <button
              onClick={fetchData}
              className="px-4 py-2 bg-primary-600 text-white rounded-lg hover:bg-primary-700 transition-colors"
            >
              Retry
            </button>
          </div>
        </Card>
      </PageLayout>
    );
  }

  const filteredContainers = getFilteredContainers();
  const totalUsers = data?.total_users || 0;
  const activeContainers = data?.databases.filter(d => d.status === 'active').length || 0;

  return (
    <PageLayout>
      <PageHeader
        title="Container User Mappings"
        subtitle="Manage user assignments to memory container instances"
        icon={MapPin}
        iconGradient="from-purple-500 to-pink-600"
        lastUpdate={lastRefresh.toLocaleTimeString()}
        dataCount={`${data?.total_containers || 0} containers`}
        actions={
          <div className="flex items-center space-x-3">
            <button
              onClick={handleResetContainers}
              disabled={resetting}
              className="flex items-center space-x-2 px-4 py-2 bg-red-500 text-white rounded-lg hover:bg-red-600 disabled:opacity-50 transition-colors"
            >
              <Trash2 className="w-4 h-4" />
              <span>{resetting ? 'Resetting...' : 'Reset All'}</span>
            </button>
            <button
              onClick={fetchData}
              disabled={loading}
              className="flex items-center space-x-2 px-4 py-2 bg-white border border-gray-300 text-gray-700 rounded-lg hover:bg-gray-50 disabled:opacity-50 transition-colors"
            >
              <RefreshCw className={cn("w-4 h-4", loading && "animate-spin")} />
              <span>Refresh</span>
            </button>
          </div>
        }
      />

      {/* Statistics */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
        <StatCard
          title="Total Containers"
          value={data?.total_containers || 0}
          icon={Server}
          iconColor="text-blue-600"
          iconBgColor="bg-blue-50"
        />
        <StatCard
          title="Active Containers"
          value={activeContainers}
          icon={Activity}
          iconColor="text-green-600"
          iconBgColor="bg-green-50"
        />
        <StatCard
          title="Total Users"
          value={totalUsers}
          icon={Users}
          iconColor="text-purple-600"
          iconBgColor="bg-purple-50"
        />
        <StatCard
          title="Registered Users"
          value={data?.total_registered_users || 0}
          icon={User}
          iconColor="text-orange-600"
          iconBgColor="bg-orange-50"
        />
      </div>

      {/* Search Bar */}
      <Card>
        <div className="relative">
          <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 h-5 w-5 text-gray-400" />
          <input
            type="text"
            placeholder="Search by container name, IP, user, or ID..."
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            className="w-full pl-10 pr-4 py-3 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary-500"
          />
        </div>
      </Card>

      {/* Container Mappings */}
      <PageSection
        title="Memory Containers"
        icon={Database}
      >
        <div className="space-y-4">
          {filteredContainers.map((container) => (
            <Card key={container.container_id} className="overflow-hidden">
              <div
                className={cn(
                  "p-4 cursor-pointer transition-colors",
                  expandedContainers.has(container.container_id) ? "bg-gray-50" : "hover:bg-gray-50"
                )}
                onClick={() => toggleContainer(container.container_id)}
              >
                <div className="flex items-center justify-between">
                  <div className="flex items-center space-x-3">
                    <div className="text-gray-400">
                      {expandedContainers.has(container.container_id) ?
                        <ChevronDown className="h-5 w-5" /> :
                        <ChevronRight className="h-5 w-5" />
                      }
                    </div>
                    <div className={cn(
                      "w-10 h-10 rounded-lg flex items-center justify-center",
                      container.status === 'active' ? "bg-green-50" :
                      container.status === 'inactive' ? "bg-red-50" :
                      container.status === 'confirmed' ? "bg-blue-50" :
                      "bg-yellow-50"
                    )}>
                      <Server className={cn(
                        "w-5 h-5",
                        container.status === 'active' ? "text-green-600" :
                        container.status === 'inactive' ? "text-red-600" :
                        container.status === 'confirmed' ? "text-blue-600" :
                        "text-yellow-600"
                      )} />
                    </div>
                    <div>
                      <div className="font-semibold text-gray-900">{container.container_name}</div>
                      <div className="text-sm text-gray-600">
                        {container.internal_ip}:{container.port}
                      </div>
                    </div>
                    <StatusBadge status={container.status as any} size="sm" />
                  </div>

                  <div className="flex items-center space-x-4">
                    <div className="text-right">
                      <div className="text-2xl font-semibold text-gray-900">{container.user_count}</div>
                      <div className="text-sm text-gray-600">users</div>
                    </div>
                    <Activity className={cn(
                      "h-5 w-5",
                      container.user_count > 0 ? 'text-green-500' : 'text-gray-400'
                    )} />
                  </div>
                </div>
              </div>

              {expandedContainers.has(container.container_id) && (
                <div className="border-t border-gray-200">
                  <div className="p-4 bg-gray-50 space-y-2">
                    <InfoItem
                      label="Container ID"
                      value={<span className="font-mono text-xs">{container.container_id}</span>}
                    />
                    <InfoItem
                      label="Registered"
                      value={formatDate(container.registered_at)}
                      icon={Clock}
                    />
                  </div>

                  {container.users.length > 0 ? (
                    <div className="max-h-96 overflow-y-auto">
                      <table className="w-full">
                        <thead className="bg-gray-100 sticky top-0">
                          <tr>
                            <th className="px-4 py-3 text-left text-sm font-medium text-gray-700">User</th>
                            <th className="px-4 py-3 text-left text-sm font-medium text-gray-700">User ID</th>
                            <th className="px-4 py-3 text-left text-sm font-medium text-gray-700">Assigned</th>
                          </tr>
                        </thead>
                        <tbody>
                          {container.users.map((user, index) => (
                            <tr
                              key={user.user_id}
                              className={index % 2 === 0 ? 'bg-white' : 'bg-gray-50'}
                            >
                              <td className="px-4 py-3">
                                <div className="flex items-center space-x-2">
                                  <User className="h-4 w-4 text-gray-400" />
                                  <span className="font-medium text-gray-900">{user.username}</span>
                                </div>
                              </td>
                              <td className="px-4 py-3">
                                <span className="font-mono text-xs text-gray-600">{user.user_id}</span>
                              </td>
                              <td className="px-4 py-3 text-sm text-gray-600">
                                {formatTimeAgoLocal(user.assigned_at)}
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  ) : (
                    <div className="p-8 text-center text-gray-500">
                      No users assigned to this container
                    </div>
                  )}
                </div>
              )}
            </Card>
          ))}

          {filteredContainers.length === 0 && (
            <Card>
              <div className="text-center py-8 text-gray-500">
                {searchTerm ? `No containers found matching "${searchTerm}"` : 'No registered containers found'}
              </div>
            </Card>
          )}
        </div>
      </PageSection>
    </PageLayout>
  );
};
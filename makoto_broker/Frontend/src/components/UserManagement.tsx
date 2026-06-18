import React, { useState, useEffect } from 'react';
import { brokerApi } from '../services/api';
import type { DatabaseUsersResponse, RegisteredUser } from '../services/api';
import {
  AlertCircle,
  Users,
  User,
  Clock,
  Trash2,
  UserCheck,
  RefreshCw,
  Search,
  UserCog,
  Calendar,
  Filter,
  Download,
  Hash
} from 'lucide-react';
import { formatTimeAgoLocal } from '../utils/helpers';
import { cn } from '../utils/helpers';
import {
  PageLayout,
  PageHeader,
  Card,
  PageSection,
  StatCard
} from './common';

export const UserManagement: React.FC = () => {
  const [data, setData] = useState<DatabaseUsersResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [lastRefresh, setLastRefresh] = useState<Date>(new Date());
  const [searchTerm, setSearchTerm] = useState<string>('');
  const [resetting, setResetting] = useState(false);
  const [sortField, setSortField] = useState<'username' | 'created_at' | 'last_seen'>('created_at');
  const [sortDirection, setSortDirection] = useState<'asc' | 'desc'>('desc');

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

  const handleResetUsers = async () => {
    if (!confirm('Are you sure you want to delete all registered users? This action cannot be undone!')) {
      return;
    }

    try {
      setResetting(true);
      await brokerApi.resetUsers();
      await fetchData();
    } catch (err) {
      console.error('Failed to reset users:', err);
      alert(`Failed to reset users: ${err instanceof Error ? err.message : 'Unknown error'}`);
    } finally {
      setResetting(false);
    }
  };

  const formatDate = (dateStr: string | null) => {
    if (!dateStr) return 'N/A';
    const date = new Date(dateStr);
    return date.toLocaleString();
  };

  const handleSort = (field: 'username' | 'created_at' | 'last_seen') => {
    if (sortField === field) {
      setSortDirection(sortDirection === 'asc' ? 'desc' : 'asc');
    } else {
      setSortField(field);
      setSortDirection('asc');
    }
  };

  const getSortedUsers = () => {
    if (!data?.users) return [];

    const filtered = data.users.filter(user =>
      searchTerm === '' ||
      user.username.toLowerCase().includes(searchTerm.toLowerCase()) ||
      user.id.toLowerCase().includes(searchTerm.toLowerCase())
    );

    return [...filtered].sort((a, b) => {
      let aVal, bVal;

      switch (sortField) {
        case 'username':
          aVal = a.username.toLowerCase();
          bVal = b.username.toLowerCase();
          break;
        case 'created_at':
          aVal = new Date(a.created_at || 0).getTime();
          bVal = new Date(b.created_at || 0).getTime();
          break;
        case 'last_seen':
          aVal = new Date(a.last_seen || 0).getTime();
          bVal = new Date(b.last_seen || 0).getTime();
          break;
        default:
          return 0;
      }

      if (sortDirection === 'asc') {
        return aVal > bVal ? 1 : -1;
      } else {
        return aVal < bVal ? 1 : -1;
      }
    });
  };

  const exportToCSV = () => {
    if (!data?.users) return;

    const headers = ['Username', 'User ID', 'Created At', 'Last Seen'];
    const rows = data.users.map(user => [
      user.username,
      user.id,
      formatDate(user.created_at),
      formatDate(user.last_seen)
    ]);

    const csvContent = [
      headers.join(','),
      ...rows.map(row => row.map(cell => `"${cell}"`).join(','))
    ].join('\n');

    const blob = new Blob([csvContent], { type: 'text/csv' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `users_${new Date().toISOString().split('T')[0]}.csv`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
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
              <AlertCircle className="w-12 h-12 mx-auto" />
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

  if (!data) {
    return null;
  }

  const sortedUsers = getSortedUsers();
  const activeUsers = data.users.filter(u => {
    const lastSeen = new Date(u.last_seen || 0);
    const dayAgo = new Date(Date.now() - 24 * 60 * 60 * 1000);
    return lastSeen > dayAgo;
  }).length;

  const newUsers = data.users.filter(u => {
    const created = new Date(u.created_at || 0);
    const weekAgo = new Date(Date.now() - 7 * 24 * 60 * 60 * 1000);
    return created > weekAgo;
  }).length;

  return (
    <PageLayout>
      <PageHeader
        title="User Management"
        subtitle="Manage registered users and monitor user activity"
        icon={UserCog}
        iconGradient="from-indigo-500 to-purple-600"
        lastUpdate={lastRefresh.toLocaleTimeString()}
        dataCount={`${data.total_registered_users} users`}
        actions={
          <div className="flex items-center space-x-3">
            <button
              onClick={exportToCSV}
              className="flex items-center space-x-2 px-4 py-2 bg-white border border-gray-300 text-gray-700 rounded-lg hover:bg-gray-50 transition-colors"
            >
              <Download className="w-4 h-4" />
              <span>Export</span>
            </button>
            <button
              onClick={handleResetUsers}
              disabled={resetting}
              className="flex items-center space-x-2 px-4 py-2 bg-red-500 text-white rounded-lg hover:bg-red-600 disabled:opacity-50 transition-colors"
            >
              <Trash2 className="w-4 h-4" />
              <span>{resetting ? 'Resetting...' : 'Delete All'}</span>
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
          title="Total Users"
          value={data.total_registered_users}
          icon={UserCheck}
          iconColor="text-blue-600"
          iconBgColor="bg-blue-50"
        />
        <StatCard
          title="Container Users"
          value={data.total_users}
          icon={Users}
          iconColor="text-purple-600"
          iconBgColor="bg-purple-50"
        />
        <StatCard
          title="Active (24h)"
          value={activeUsers}
          icon={Clock}
          iconColor="text-green-600"
          iconBgColor="bg-green-50"
          subtitle="Last 24 hours"
        />
        <StatCard
          title="New Users"
          value={newUsers}
          icon={Calendar}
          iconColor="text-orange-600"
          iconBgColor="bg-orange-50"
          subtitle="Last 7 days"
        />
      </div>

      {/* Search and Filter Bar */}
      <Card>
        <div className="flex items-center space-x-4">
          <div className="flex-1 relative">
            <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 h-5 w-5 text-gray-400" />
            <input
              type="text"
              placeholder="Search by username or user ID..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              className="w-full pl-10 pr-4 py-3 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary-500"
            />
          </div>
          <div className="flex items-center space-x-2 text-sm text-gray-600">
            <Filter className="w-4 h-4" />
            <span>{sortedUsers.length} of {data.users.length} users</span>
          </div>
        </div>
      </Card>

      {/* User Registry Table */}
      <PageSection>
        <Card className="overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead className="bg-gray-50">
                <tr>
                  <th className="px-6 py-4 text-left">
                    <button
                      onClick={() => handleSort('username')}
                      className="flex items-center space-x-1 text-sm font-medium text-gray-700 hover:text-gray-900"
                    >
                      <span>Username</span>
                      {sortField === 'username' && (
                        <span className="text-xs">{sortDirection === 'asc' ? '↑' : '↓'}</span>
                      )}
                    </button>
                  </th>
                  <th className="px-6 py-4 text-left text-sm font-medium text-gray-700">User ID</th>
                  <th className="px-6 py-4 text-left">
                    <button
                      onClick={() => handleSort('created_at')}
                      className="flex items-center space-x-1 text-sm font-medium text-gray-700 hover:text-gray-900"
                    >
                      <span>Created At</span>
                      {sortField === 'created_at' && (
                        <span className="text-xs">{sortDirection === 'asc' ? '↑' : '↓'}</span>
                      )}
                    </button>
                  </th>
                  <th className="px-6 py-4 text-left">
                    <button
                      onClick={() => handleSort('last_seen')}
                      className="flex items-center space-x-1 text-sm font-medium text-gray-700 hover:text-gray-900"
                    >
                      <span>Last Seen</span>
                      {sortField === 'last_seen' && (
                        <span className="text-xs">{sortDirection === 'asc' ? '↑' : '↓'}</span>
                      )}
                    </button>
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-200">
                {sortedUsers.map((user) => {
                  const isRecent = new Date(user.last_seen || 0) > new Date(Date.now() - 24 * 60 * 60 * 1000);
                  return (
                    <tr key={user.id} className="hover:bg-gray-50 transition-colors">
                      <td className="px-6 py-4">
                        <div className="flex items-center space-x-3">
                          <div className={cn(
                            "w-8 h-8 rounded-full flex items-center justify-center text-white font-medium text-sm",
                            isRecent ? "bg-gradient-to-r from-green-500 to-emerald-600" : "bg-gradient-to-r from-gray-400 to-gray-500"
                          )}>
                            {user.username.charAt(0).toUpperCase()}
                          </div>
                          <span className="font-medium text-gray-900">{user.username}</span>
                        </div>
                      </td>
                      <td className="px-6 py-4">
                        <span className="font-mono text-sm text-gray-600 bg-gray-100 px-2 py-1 rounded">
                          {user.id}
                        </span>
                      </td>
                      <td className="px-6 py-4 text-sm text-gray-600">
                        {formatTimeAgoLocal(user.created_at)}
                      </td>
                      <td className="px-6 py-4">
                        <div className="flex items-center space-x-2">
                          {isRecent && (
                            <span className="w-2 h-2 bg-green-500 rounded-full animate-pulse"></span>
                          )}
                          <span className="text-sm text-gray-600">
                            {formatTimeAgoLocal(user.last_seen)}
                          </span>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>

            {sortedUsers.length === 0 && (
              <div className="p-8 text-center text-gray-500">
                {searchTerm ? `No users found matching "${searchTerm}"` : 'No registered users'}
              </div>
            )}
          </div>
        </Card>
      </PageSection>
    </PageLayout>
  );
};
import React, { useState, useEffect } from 'react';
import {
  Plus,
  Send,
  Edit2,
  Trash2,
  AlertCircle,
  Info,
  AlertTriangle,
  Bell,
  Filter,
  Search,
  ChevronDown,
  ChevronUp,
  MessageSquare,
  Users,
  Radio,
  Activity,
  Clock,
  Target,
  RefreshCw,
  BarChart
} from 'lucide-react';
import { useAdminAuthStore } from '../stores/adminAuthStore';
import { broadcastAdminAPI } from '../services/broadcastService';
import BroadcastEditor from './BroadcastEditor';
import BroadcastStats from './BroadcastStats';
import { formatTimeAgoLocal } from '../utils/helpers';
import { cn } from '../utils/helpers';
import {
  PageLayout,
  PageHeader,
  Card,
  PageSection,
  StatCard,
  StatusBadge
} from './common';

interface Broadcast {
  broadcast_id: string;
  title: string;
  content: string;
  priority: 'low' | 'normal' | 'high' | 'urgent';
  status: 'draft' | 'active' | 'expired' | 'cancelled';
  target_audience: 'all' | 'agents' | 'users' | 'containers';
  target_ids: string[];
  created_by: string;
  created_at: string;
  scheduled_at?: string;
  expires_at?: string;
  delivered_count: number;
  read_count: number;
  metadata: Record<string, any>;
}

const BroadcastDashboard: React.FC = () => {
  const [broadcasts, setBroadcasts] = useState<Broadcast[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [selectedBroadcast, setSelectedBroadcast] = useState<Broadcast | null>(null);
  const [showEditor, setShowEditor] = useState(false);
  const [showStats, setShowStats] = useState(false);
  const [filterStatus, setFilterStatus] = useState<string>('');
  const [filterAudience, setFilterAudience] = useState<string>('');
  const [searchTerm, setSearchTerm] = useState('');
  const [expandedIds, setExpandedIds] = useState<Set<string>>(new Set());

  const adminAuthStore = useAdminAuthStore();

  useEffect(() => {
    fetchBroadcasts();
  }, [filterStatus, filterAudience]);

  const fetchBroadcasts = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await broadcastAdminAPI.getList(filterStatus, filterAudience);
      setBroadcasts(data);
    } catch (err: any) {
      setError(err.message || 'Failed to fetch broadcasts');
    } finally {
      setLoading(false);
    }
  };

  const handleCreateBroadcast = () => {
    setSelectedBroadcast(null);
    setShowEditor(true);
  };

  const handleEditBroadcast = (broadcast: Broadcast) => {
    setSelectedBroadcast(broadcast);
    setShowEditor(true);
  };

  const handleDeleteBroadcast = async (broadcastId: string) => {
    if (!confirm('Are you sure you want to delete this broadcast?')) return;

    try {
      await broadcastAdminAPI.delete(broadcastId);
      await fetchBroadcasts();
    } catch (err: any) {
      alert(err.message || 'Failed to delete broadcast');
    }
  };

  const handleSendBroadcast = async (broadcastId: string, testMode: boolean = false) => {
    const confirmMsg = testMode
      ? 'Send this broadcast in TEST MODE (first 10 recipients only)?'
      : 'Send this broadcast to ALL recipients?';

    if (!confirm(confirmMsg)) return;

    try {
      const result = await broadcastAdminAPI.send(broadcastId, { immediate: true, test_mode: testMode });
      alert(`Broadcast sent! Delivered: ${result.delivered_count}, Failed: ${result.failed_count}`);
      await fetchBroadcasts();
    } catch (err: any) {
      alert(err.message || 'Failed to send broadcast');
    }
  };

  const handleShowStats = (broadcast: Broadcast) => {
    setSelectedBroadcast(broadcast);
    setShowStats(true);
  };

  const toggleExpanded = (broadcastId: string) => {
    const newExpanded = new Set(expandedIds);
    if (newExpanded.has(broadcastId)) {
      newExpanded.delete(broadcastId);
    } else {
      newExpanded.add(broadcastId);
    }
    setExpandedIds(newExpanded);
  };

  const filteredBroadcasts = broadcasts.filter(broadcast =>
    searchTerm === '' ||
    broadcast.title.toLowerCase().includes(searchTerm.toLowerCase()) ||
    broadcast.content.toLowerCase().includes(searchTerm.toLowerCase())
  );

  const getPriorityColor = (priority: string) => {
    switch (priority) {
      case 'urgent': return 'text-red-600 bg-red-50';
      case 'high': return 'text-orange-600 bg-orange-50';
      case 'normal': return 'text-blue-600 bg-blue-50';
      case 'low': return 'text-gray-600 bg-gray-50';
      default: return 'text-gray-600 bg-gray-50';
    }
  };

  const getAudienceIcon = (audience: string) => {
    switch (audience) {
      case 'all': return Users;
      case 'agents': return Activity;
      case 'users': return Users;
      case 'containers': return Target;
      default: return Users;
    }
  };

  // Calculate statistics
  const stats = {
    total: broadcasts.length,
    active: broadcasts.filter(b => b.status === 'active').length,
    delivered: broadcasts.reduce((sum, b) => sum + b.delivered_count, 0),
    read: broadcasts.reduce((sum, b) => sum + b.read_count, 0),
  };

  return (
    <PageLayout>
      <PageHeader
        title="Broadcast Management"
        subtitle="Send system-wide announcements and notifications"
        icon={Radio}
        iconGradient="from-purple-500 to-pink-600"
        dataCount={`${stats.total} broadcasts`}
        actions={
          <div className="flex items-center space-x-3">
            <button
              onClick={handleCreateBroadcast}
              className="flex items-center space-x-2 px-4 py-2 bg-primary-600 text-white rounded-lg hover:bg-primary-700 transition-colors"
            >
              <Plus className="w-4 h-4" />
              <span>New Broadcast</span>
            </button>
            <button
              onClick={fetchBroadcasts}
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
          title="Total Broadcasts"
          value={stats.total}
          icon={MessageSquare}
          iconColor="text-blue-600"
          iconBgColor="bg-blue-50"
        />
        <StatCard
          title="Active"
          value={stats.active}
          icon={Radio}
          iconColor="text-green-600"
          iconBgColor="bg-green-50"
        />
        <StatCard
          title="Delivered"
          value={stats.delivered}
          icon={Send}
          iconColor="text-purple-600"
          iconBgColor="bg-purple-50"
        />
        <StatCard
          title="Read"
          value={stats.read}
          icon={Activity}
          iconColor="text-orange-600"
          iconBgColor="bg-orange-50"
        />
      </div>

      {/* Filters */}
      <Card>
        <div className="flex flex-wrap items-center gap-4">
          <div className="flex-1 relative">
            <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 h-5 w-5 text-gray-400" />
            <input
              type="text"
              placeholder="Search broadcasts..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              className="w-full pl-10 pr-4 py-3 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary-500"
            />
          </div>
          <div className="flex items-center gap-3">
            <select
              value={filterStatus}
              onChange={(e) => setFilterStatus(e.target.value)}
              className="px-4 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary-500"
            >
              <option value="">All Statuses</option>
              <option value="draft">Draft</option>
              <option value="active">Active</option>
              <option value="expired">Expired</option>
              <option value="cancelled">Cancelled</option>
            </select>
            <select
              value={filterAudience}
              onChange={(e) => setFilterAudience(e.target.value)}
              className="px-4 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary-500"
            >
              <option value="">All Audiences</option>
              <option value="all">All</option>
              <option value="agents">Agents</option>
              <option value="users">Users</option>
              <option value="containers">Containers</option>
            </select>
            <div className="flex items-center space-x-2 text-sm text-gray-600">
              <Filter className="w-4 h-4" />
              <span>{filteredBroadcasts.length} broadcasts</span>
            </div>
          </div>
        </div>
      </Card>

      {/* Broadcasts List */}
      <PageSection>
        <div className="space-y-4">
          {loading && !broadcasts.length ? (
            <Card>
              <div className="text-center py-8">
                <RefreshCw className="w-8 h-8 animate-spin mx-auto mb-2 text-gray-400" />
                <p className="text-gray-500">Loading broadcasts...</p>
              </div>
            </Card>
          ) : filteredBroadcasts.length === 0 ? (
            <Card>
              <div className="text-center py-8 text-gray-500">
                {searchTerm ? `No broadcasts found matching "${searchTerm}"` : 'No broadcasts found'}
              </div>
            </Card>
          ) : (
            filteredBroadcasts.map((broadcast) => {
              const isExpanded = expandedIds.has(broadcast.broadcast_id);
              const AudienceIcon = getAudienceIcon(broadcast.target_audience);

              return (
                <Card key={broadcast.broadcast_id} className="overflow-hidden">
                  <div className="p-6">
                    <div className="flex items-start justify-between">
                      <div className="flex items-start space-x-4 flex-1">
                        <div className={cn(
                          "w-10 h-10 rounded-lg flex items-center justify-center",
                          getPriorityColor(broadcast.priority)
                        )}>
                          <Bell className="w-5 h-5" />
                        </div>
                        <div className="flex-1">
                          <div className="flex items-center space-x-3 mb-2">
                            <h3 className="font-semibold text-gray-900">{broadcast.title}</h3>
                            <StatusBadge status={broadcast.status as any} size="xs" />
                            <span className={cn(
                              "px-2 py-0.5 text-xs font-medium rounded-full",
                              getPriorityColor(broadcast.priority)
                            )}>
                              {broadcast.priority}
                            </span>
                          </div>
                          <p className="text-sm text-gray-600 line-clamp-2 mb-3">
                            {broadcast.content}
                          </p>
                          <div className="flex items-center space-x-4 text-sm text-gray-500">
                            <div className="flex items-center space-x-1">
                              <AudienceIcon className="w-4 h-4" />
                              <span>{broadcast.target_audience}</span>
                            </div>
                            <div className="flex items-center space-x-1">
                              <Clock className="w-4 h-4" />
                              <span>{formatTimeAgoLocal(broadcast.created_at)}</span>
                            </div>
                            <div className="flex items-center space-x-1">
                              <Send className="w-4 h-4" />
                              <span>{broadcast.delivered_count} delivered</span>
                            </div>
                            <div className="flex items-center space-x-1">
                              <Activity className="w-4 h-4" />
                              <span>{broadcast.read_count} read</span>
                            </div>
                          </div>
                        </div>
                      </div>

                      <div className="flex items-center space-x-2">
                        {broadcast.status === 'draft' && (
                          <>
                            <button
                              onClick={() => handleSendBroadcast(broadcast.broadcast_id, true)}
                              className="p-2 text-blue-600 hover:bg-blue-50 rounded-lg transition-colors"
                              title="Test Send"
                            >
                              <Send className="w-4 h-4" />
                            </button>
                            <button
                              onClick={() => handleSendBroadcast(broadcast.broadcast_id, false)}
                              className="p-2 text-green-600 hover:bg-green-50 rounded-lg transition-colors"
                              title="Send"
                            >
                              <Radio className="w-4 h-4" />
                            </button>
                          </>
                        )}
                        <button
                          onClick={() => handleShowStats(broadcast)}
                          className="p-2 text-purple-600 hover:bg-purple-50 rounded-lg transition-colors"
                          title="View Stats"
                        >
                          <BarChart className="w-4 h-4" />
                        </button>
                        <button
                          onClick={() => handleEditBroadcast(broadcast)}
                          className="p-2 text-gray-600 hover:bg-gray-50 rounded-lg transition-colors"
                          title="Edit"
                        >
                          <Edit2 className="w-4 h-4" />
                        </button>
                        <button
                          onClick={() => handleDeleteBroadcast(broadcast.broadcast_id)}
                          className="p-2 text-red-600 hover:bg-red-50 rounded-lg transition-colors"
                          title="Delete"
                        >
                          <Trash2 className="w-4 h-4" />
                        </button>
                        <button
                          onClick={() => toggleExpanded(broadcast.broadcast_id)}
                          className="p-2 text-gray-600 hover:bg-gray-50 rounded-lg transition-colors"
                        >
                          {isExpanded ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
                        </button>
                      </div>
                    </div>

                    {isExpanded && (
                      <div className="mt-4 pt-4 border-t border-gray-200">
                        <div className="bg-gray-50 rounded-lg p-4">
                          <p className="text-sm text-gray-700 whitespace-pre-wrap">{broadcast.content}</p>
                          {broadcast.target_ids && broadcast.target_ids.length > 0 && (
                            <div className="mt-3">
                              <span className="text-sm font-medium text-gray-600">Target IDs: </span>
                              <span className="text-sm text-gray-500">{broadcast.target_ids.join(', ')}</span>
                            </div>
                          )}
                        </div>
                      </div>
                    )}
                  </div>
                </Card>
              );
            })
          )}
        </div>
      </PageSection>

      {/* Modals */}
      {showEditor && (
        <BroadcastEditor
          broadcast={selectedBroadcast}
          onClose={() => setShowEditor(false)}
          onSave={() => {
            setShowEditor(false);
            fetchBroadcasts();
          }}
        />
      )}

      {showStats && selectedBroadcast && (
        <BroadcastStats
          broadcast={selectedBroadcast}
          onClose={() => setShowStats(false)}
        />
      )}
    </PageLayout>
  );
};

export default BroadcastDashboard;
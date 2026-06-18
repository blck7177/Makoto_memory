import React, { useState, useEffect } from 'react';
import { X, Users, Eye, CheckCircle, XCircle, BarChart3 } from 'lucide-react';
import { PieChart, Pie, Cell, BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer } from 'recharts';
import { broadcastAdminAPI } from '../services/broadcastService';

interface BroadcastStatsProps {
  broadcastId: string;
  onClose: () => void;
}

const BroadcastStats: React.FC<BroadcastStatsProps> = ({ broadcastId, onClose }) => {
  const [stats, setStats] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchStats();
  }, [broadcastId]);

  const fetchStats = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await broadcastAdminAPI.getStats(broadcastId);
      setStats(data);
    } catch (err: any) {
      setError(err.message || 'Failed to fetch statistics');
    } finally {
      setLoading(false);
    }
  };

  if (loading) {
    return (
      <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center p-4 z-50">
        <div className="bg-white rounded-lg shadow-xl p-8">
          <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-600 mx-auto"></div>
          <p className="mt-2 text-gray-500">Loading statistics...</p>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center p-4 z-50">
        <div className="bg-white rounded-lg shadow-xl p-8">
          <p className="text-red-600">{error}</p>
          <button
            onClick={onClose}
            className="mt-4 px-4 py-2 bg-gray-200 rounded hover:bg-gray-300"
          >
            Close
          </button>
        </div>
      </div>
    );
  }

  if (!stats) return null;

  const { broadcast, statistics } = stats;

  const pieData = [
    { name: 'Read', value: statistics.read, color: '#10b981' },
    { name: 'Delivered', value: statistics.delivered, color: '#3b82f6' },
    { name: 'Failed', value: statistics.failed, color: '#ef4444' }
  ];

  const barData = [
    { name: 'Total', count: statistics.total_deliveries },
    { name: 'Delivered', count: statistics.delivered },
    { name: 'Read', count: statistics.read },
    { name: 'Failed', count: statistics.failed }
  ];

  return (
    <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center p-4 z-50">
      <div className="bg-white rounded-lg shadow-xl max-w-4xl w-full max-h-[90vh] overflow-auto">
        <div className="sticky top-0 bg-white border-b px-6 py-4 flex justify-between items-center">
          <h2 className="text-xl font-semibold flex items-center gap-2">
            <BarChart3 className="w-5 h-5" />
            Broadcast Statistics
          </h2>
          <button
            onClick={onClose}
            className="p-1 hover:bg-gray-100 rounded"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <div className="p-6 space-y-6">
          {/* Broadcast Info */}
          <div className="bg-gray-50 rounded-lg p-4">
            <h3 className="font-semibold text-lg mb-2">{broadcast.title}</h3>
            <p className="text-gray-600 text-sm mb-3">{broadcast.content}</p>
            <div className="grid grid-cols-2 gap-2 text-sm">
              <div>
                <span className="text-gray-500">Priority:</span>{' '}
                <span className="font-medium">{broadcast.priority}</span>
              </div>
              <div>
                <span className="text-gray-500">Status:</span>{' '}
                <span className="font-medium">{broadcast.status}</span>
              </div>
              <div>
                <span className="text-gray-500">Target Audience:</span>{' '}
                <span className="font-medium">{broadcast.target_audience}</span>
              </div>
              <div>
                <span className="text-gray-500">Created:</span>{' '}
                <span className="font-medium">{new Date(broadcast.created_at).toLocaleString()}</span>
              </div>
            </div>
          </div>

          {/* Key Metrics */}
          <div className="grid grid-cols-4 gap-4">
            <div className="bg-blue-50 rounded-lg p-4">
              <div className="flex items-center justify-between">
                <Users className="w-8 h-8 text-blue-600" />
                <span className="text-2xl font-bold text-blue-900">
                  {statistics.total_deliveries}
                </span>
              </div>
              <p className="text-sm text-blue-700 mt-2">Total Recipients</p>
            </div>

            <div className="bg-green-50 rounded-lg p-4">
              <div className="flex items-center justify-between">
                <CheckCircle className="w-8 h-8 text-green-600" />
                <span className="text-2xl font-bold text-green-900">
                  {statistics.delivered}
                </span>
              </div>
              <p className="text-sm text-green-700 mt-2">Delivered</p>
            </div>

            <div className="bg-purple-50 rounded-lg p-4">
              <div className="flex items-center justify-between">
                <Eye className="w-8 h-8 text-purple-600" />
                <span className="text-2xl font-bold text-purple-900">
                  {statistics.read}
                </span>
              </div>
              <p className="text-sm text-purple-700 mt-2">Read</p>
            </div>

            <div className="bg-red-50 rounded-lg p-4">
              <div className="flex items-center justify-between">
                <XCircle className="w-8 h-8 text-red-600" />
                <span className="text-2xl font-bold text-red-900">
                  {statistics.failed}
                </span>
              </div>
              <p className="text-sm text-red-700 mt-2">Failed</p>
            </div>
          </div>

          {/* Read Rate */}
          <div className="bg-gradient-to-r from-blue-500 to-purple-600 rounded-lg p-6 text-white">
            <h4 className="text-lg font-semibold mb-2">Read Rate</h4>
            <div className="flex items-end gap-4">
              <span className="text-4xl font-bold">
                {statistics.read_rate.toFixed(1)}%
              </span>
              <span className="text-sm opacity-75 pb-1">
                ({statistics.read} out of {statistics.total_deliveries})
              </span>
            </div>
            <div className="mt-3 bg-white bg-opacity-20 rounded-full h-2">
              <div
                className="bg-white rounded-full h-2 transition-all duration-500"
                style={{ width: `${statistics.read_rate}%` }}
              />
            </div>
          </div>

          {/* Charts */}
          <div className="grid grid-cols-2 gap-6">
            {/* Pie Chart */}
            <div className="bg-white border rounded-lg p-4">
              <h4 className="font-semibold mb-4">Delivery Distribution</h4>
              <ResponsiveContainer width="100%" height={250}>
                <PieChart>
                  <Pie
                    data={pieData}
                    cx="50%"
                    cy="50%"
                    labelLine={false}
                    label={({ name, value }) => `${name}: ${value}`}
                    outerRadius={80}
                    fill="#8884d8"
                    dataKey="value"
                  >
                    {pieData.map((entry, index) => (
                      <Cell key={`cell-${index}`} fill={entry.color} />
                    ))}
                  </Pie>
                  <Tooltip />
                </PieChart>
              </ResponsiveContainer>
            </div>

            {/* Bar Chart */}
            <div className="bg-white border rounded-lg p-4">
              <h4 className="font-semibold mb-4">Delivery Metrics</h4>
              <ResponsiveContainer width="100%" height={250}>
                <BarChart data={barData}>
                  <CartesianGrid strokeDasharray="3 3" />
                  <XAxis dataKey="name" />
                  <YAxis />
                  <Tooltip />
                  <Bar dataKey="count" fill="#3b82f6" />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>

        <div className="sticky bottom-0 bg-white border-t px-6 py-4">
          <button
            onClick={onClose}
            className="px-4 py-2 bg-gray-200 rounded-lg hover:bg-gray-300"
          >
            Close
          </button>
        </div>
      </div>
    </div>
  );
};

export default BroadcastStats;
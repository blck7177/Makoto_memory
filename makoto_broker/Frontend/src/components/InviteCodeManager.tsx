import React, { useState, useEffect } from 'react';
import {
  Copy,
  Trash2,
  Plus,
  RefreshCw,
  Check,
  X,
  Key,
  TrendingUp,
  Users,
  Activity,
  Shield,
  Download,
  Filter,
  Calendar
} from 'lucide-react';
import { message } from 'antd';
import { inviteApi, type InviteCode, type InviteStats } from '../services/api';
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

export const InviteCodeManager: React.FC = () => {
  const [codes, setCodes] = useState<InviteCode[]>([]);
  const [stats, setStats] = useState<InviteStats | null>(null);
  const [generateCount, setGenerateCount] = useState(5);
  const [isLoading, setIsLoading] = useState(false);
  const [isGenerating, setIsGenerating] = useState(false);
  const [onlyActive, setOnlyActive] = useState(false);
  const [onlyUnused, setOnlyUnused] = useState(false);
  const [copiedCode, setCopiedCode] = useState<string | null>(null);
  const [searchTerm, setSearchTerm] = useState('');

  // Fetch invite codes
  const fetchCodes = async () => {
    setIsLoading(true);
    try {
      const data = await inviteApi.getCodes(onlyActive, onlyUnused);
      setCodes(data);
    } catch (error) {
      console.error('Error fetching codes:', error);
      message.error('Failed to fetch invite codes');
    } finally {
      setIsLoading(false);
    }
  };

  // Fetch stats
  const fetchStats = async () => {
    try {
      const data = await inviteApi.getStats();
      setStats(data);
    } catch (error) {
      console.error('Error fetching stats:', error);
    }
  };

  // Generate new codes
  const generateCodes = async () => {
    if (generateCount < 1 || generateCount > 100) {
      message.error('Number of codes must be between 1 and 100');
      return;
    }

    setIsGenerating(true);
    try {
      const codes = await inviteApi.generateCodes({
        num_codes: generateCount,
        metadata: {
          generated_by: 'admin_frontend',
          timestamp: new Date().toISOString()
        }
      });

      message.success(`Generated ${codes.length} new invite codes`);

      // Refresh the list
      await fetchCodes();
      await fetchStats();
    } catch (error) {
      console.error('Error generating codes:', error);
      message.error('Failed to generate invite codes');
    } finally {
      setIsGenerating(false);
    }
  };

  // Deactivate a code
  const deactivateCode = async (code: string) => {
    try {
      await inviteApi.deactivateCode(code);
      message.success(`Code ${code} deactivated`);
      await fetchCodes();
      await fetchStats();
    } catch (error) {
      console.error('Error deactivating code:', error);
      message.error('Failed to deactivate code');
    }
  };

  // Activate a code
  const activateCode = async (code: string) => {
    try {
      await inviteApi.activateCode(code);
      message.success(`Code ${code} activated`);
      await fetchCodes();
      await fetchStats();
    } catch (error) {
      console.error('Error activating code:', error);
      message.error('Failed to activate code');
    }
  };

  // Copy code to clipboard
  const copyCode = async (code: string) => {
    try {
      await navigator.clipboard.writeText(code);
      setCopiedCode(code);
      message.success('Code copied to clipboard');
      setTimeout(() => setCopiedCode(null), 2000);
    } catch (error) {
      message.error('Failed to copy code');
    }
  };

  // Export codes to CSV
  const exportToCSV = () => {
    const headers = ['Code', 'Status', 'Created', 'Used By', 'Used At'];
    const rows = codes.map(code => [
      code.code,
      code.is_active ? (code.used_at ? 'Used' : 'Active') : 'Deactivated',
      new Date(code.created_at).toLocaleString(),
      code.used_by_username || '',
      code.used_at ? new Date(code.used_at).toLocaleString() : ''
    ]);

    const csvContent = [
      headers.join(','),
      ...rows.map(row => row.map(cell => `"${cell}"`).join(','))
    ].join('\n');

    const blob = new Blob([csvContent], { type: 'text/csv' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `invite_codes_${new Date().toISOString().split('T')[0]}.csv`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  };

  // Filter codes based on search term
  const getFilteredCodes = () => {
    if (!searchTerm) return codes;

    return codes.filter(code =>
      code.code.toLowerCase().includes(searchTerm.toLowerCase()) ||
      (code.used_by_username && code.used_by_username.toLowerCase().includes(searchTerm.toLowerCase()))
    );
  };

  // Load data on mount and when filters change
  useEffect(() => {
    fetchCodes();
    fetchStats();
  }, [onlyActive, onlyUnused]);

  const filteredCodes = getFilteredCodes();

  return (
    <PageLayout>
      <PageHeader
        title="Invite Code Management"
        subtitle="Generate and manage user invitation codes"
        icon={Key}
        iconGradient="from-amber-500 to-orange-600"
        lastUpdate={new Date().toLocaleTimeString()}
        dataCount={`${stats?.total_codes || 0} codes`}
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
              onClick={() => {
                fetchCodes();
                fetchStats();
              }}
              disabled={isLoading}
              className="flex items-center space-x-2 px-4 py-2 bg-white border border-gray-300 text-gray-700 rounded-lg hover:bg-gray-50 disabled:opacity-50 transition-colors"
            >
              <RefreshCw className={cn("w-4 h-4", isLoading && "animate-spin")} />
              <span>Refresh</span>
            </button>
          </div>
        }
      />

      {/* Statistics */}
      {stats && (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-5 gap-6">
          <StatCard
            title="Total Codes"
            value={stats.total_codes}
            icon={Key}
            iconColor="text-blue-600"
            iconBgColor="bg-blue-50"
          />
          <StatCard
            title="Active"
            value={stats.active_codes}
            icon={Shield}
            iconColor="text-green-600"
            iconBgColor="bg-green-50"
          />
          <StatCard
            title="Used"
            value={stats.used_codes}
            icon={Users}
            iconColor="text-purple-600"
            iconBgColor="bg-purple-50"
          />
          <StatCard
            title="Deactivated"
            value={stats.deactivated_codes}
            icon={X}
            iconColor="text-gray-600"
            iconBgColor="bg-gray-50"
          />
          <StatCard
            title="Usage Rate"
            value={stats.usage_rate}
            icon={TrendingUp}
            iconColor="text-orange-600"
            iconBgColor="bg-orange-50"
          />
        </div>
      )}

      {/* Controls Section */}
      <Card>
        <div className="flex flex-wrap items-center justify-between gap-4">
          {/* Generate Section */}
          <div className="flex items-center space-x-3">
            <div className="flex items-center space-x-2">
              <label className="text-sm font-medium text-gray-700">Generate:</label>
              <input
                type="number"
                min="1"
                max="100"
                value={generateCount}
                onChange={(e) => setGenerateCount(parseInt(e.target.value) || 1)}
                className="w-20 px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary-500"
                placeholder="Count"
              />
            </div>
            <button
              onClick={generateCodes}
              disabled={isGenerating}
              className="flex items-center space-x-2 px-4 py-2 bg-primary-600 text-white rounded-lg hover:bg-primary-700 disabled:opacity-50 transition-colors"
            >
              <Plus className="w-4 h-4" />
              <span>{isGenerating ? 'Generating...' : 'Generate Codes'}</span>
            </button>
          </div>

          {/* Filters Section */}
          <div className="flex items-center space-x-4">
            <label className="flex items-center space-x-2 cursor-pointer">
              <input
                type="checkbox"
                checked={onlyActive}
                onChange={(e) => setOnlyActive(e.target.checked)}
                className="w-4 h-4 text-primary-600 border-gray-300 rounded focus:ring-primary-500"
              />
              <span className="text-sm text-gray-700">Only Active</span>
            </label>
            <label className="flex items-center space-x-2 cursor-pointer">
              <input
                type="checkbox"
                checked={onlyUnused}
                onChange={(e) => setOnlyUnused(e.target.checked)}
                className="w-4 h-4 text-primary-600 border-gray-300 rounded focus:ring-primary-500"
              />
              <span className="text-sm text-gray-700">Only Unused</span>
            </label>
            <div className="flex items-center space-x-2 text-sm text-gray-600">
              <Filter className="w-4 h-4" />
              <span>{filteredCodes.length} codes</span>
            </div>
          </div>
        </div>
      </Card>

      {/* Search Bar */}
      <Card>
        <div className="relative">
          <Key className="absolute left-3 top-1/2 transform -translate-y-1/2 h-5 w-5 text-gray-400" />
          <input
            type="text"
            placeholder="Search by code or username..."
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            className="w-full pl-10 pr-4 py-3 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary-500"
          />
        </div>
      </Card>

      {/* Codes Table */}
      <PageSection>
        <Card className="overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead className="bg-gray-50">
                <tr>
                  <th className="px-6 py-4 text-left text-sm font-medium text-gray-700">Code</th>
                  <th className="px-6 py-4 text-left text-sm font-medium text-gray-700">Status</th>
                  <th className="px-6 py-4 text-left text-sm font-medium text-gray-700">Created</th>
                  <th className="px-6 py-4 text-left text-sm font-medium text-gray-700">Used By</th>
                  <th className="px-6 py-4 text-left text-sm font-medium text-gray-700">Used At</th>
                  <th className="px-6 py-4 text-left text-sm font-medium text-gray-700">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-200">
                {isLoading ? (
                  <tr>
                    <td colSpan={6} className="text-center py-8 text-gray-500">
                      <RefreshCw className="w-8 h-8 animate-spin mx-auto mb-2" />
                      Loading codes...
                    </td>
                  </tr>
                ) : filteredCodes.length === 0 ? (
                  <tr>
                    <td colSpan={6} className="text-center py-8 text-gray-500">
                      {searchTerm ? `No codes found matching "${searchTerm}"` : 'No invite codes found'}
                    </td>
                  </tr>
                ) : (
                  filteredCodes.map((code) => {
                    const status = code.is_active
                      ? (code.used_at ? 'success' : 'active')
                      : 'inactive';
                    const statusLabel = code.is_active
                      ? (code.used_at ? 'Used' : 'Active')
                      : 'Deactivated';

                    return (
                      <tr key={code.code} className="hover:bg-gray-50 transition-colors">
                        <td className="px-6 py-4">
                          <div className="flex items-center space-x-2">
                            <code className="text-sm font-mono bg-gray-100 px-3 py-1 rounded-lg">
                              {code.code}
                            </code>
                            <button
                              onClick={() => copyCode(code.code)}
                              className="text-gray-400 hover:text-gray-600 transition-colors"
                              title="Copy to clipboard"
                            >
                              {copiedCode === code.code ? (
                                <Check className="w-4 h-4 text-green-500" />
                              ) : (
                                <Copy className="w-4 h-4" />
                              )}
                            </button>
                          </div>
                        </td>
                        <td className="px-6 py-4">
                          <StatusBadge status={status as any} label={statusLabel} size="sm" />
                        </td>
                        <td className="px-6 py-4 text-sm text-gray-600">
                          {formatTimeAgoLocal(code.created_at)}
                        </td>
                        <td className="px-6 py-4">
                          {code.used_by_username ? (
                            <div className="flex items-center space-x-2">
                              <div className="w-6 h-6 rounded-full bg-gradient-to-r from-blue-500 to-purple-600 flex items-center justify-center text-white text-xs font-medium">
                                {code.used_by_username.charAt(0).toUpperCase()}
                              </div>
                              <span className="text-sm font-medium text-gray-900">
                                {code.used_by_username}
                              </span>
                            </div>
                          ) : (
                            <span className="text-sm text-gray-400">—</span>
                          )}
                        </td>
                        <td className="px-6 py-4 text-sm text-gray-600">
                          {code.used_at ? formatTimeAgoLocal(code.used_at) : '—'}
                        </td>
                        <td className="px-6 py-4">
                          <div className="flex items-center space-x-2">
                            {code.is_active && !code.used_at ? (
                              <button
                                onClick={() => deactivateCode(code.code)}
                                className="p-1.5 text-red-600 hover:bg-red-50 rounded-lg transition-colors"
                                title="Deactivate"
                              >
                                <X className="w-4 h-4" />
                              </button>
                            ) : !code.is_active ? (
                              <button
                                onClick={() => activateCode(code.code)}
                                className="p-1.5 text-green-600 hover:bg-green-50 rounded-lg transition-colors"
                                title="Activate"
                              >
                                <Check className="w-4 h-4" />
                              </button>
                            ) : (
                              <div className="w-8 h-8" /> // Placeholder for alignment
                            )}
                          </div>
                        </td>
                      </tr>
                    );
                  })
                )}
              </tbody>
            </table>
          </div>
        </Card>
      </PageSection>
    </PageLayout>
  );
};
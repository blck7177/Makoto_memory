import React, { useState, useEffect } from 'react';
import {
  Server,
  CheckCircle,
  XCircle,
  AlertCircle,
  RefreshCw,
  Trash2,
  Eye,
  Globe,
  Database,
  Users,
  MessageSquare,
  Cloud,
  Activity,
  Container,
  Zap
} from 'lucide-react';
import { cn, formatTimeAgoLocal, getTimezoneInfo } from '../utils/helpers';
import { useContainerStore } from '../stores/containerStore';
import type { ContainerInfo } from '../types';
import {
  PageLayout,
  PageHeader,
  Card,
  PageSection,
  StatusBadge,
  StatCard,
  InfoItem
} from './common';

interface ContainerCardProps {
  container: ContainerInfo;
  isActive: boolean;
  onSelect: (id: string) => void;
  onView: (id: string) => void;
  onDelete: (id: string) => void;
  onRefresh: (id: string) => void;
}

const ContainerCard: React.FC<ContainerCardProps> = ({
  container,
  isActive,
  onSelect,
  onView,
  onDelete,
  onRefresh
}) => {
  const statusIcons = {
    connected: CheckCircle,
    disconnected: XCircle,
    checking: AlertCircle,
  };

  // Get the actual database status from container
  const getDatabaseStatus = () => {
    if ('registered_at' in container) {
      return (container as any).status || 'unknown';
    }
    return 'unknown';
  };

  const StatusIcon = statusIcons[container.status];

  return (
    <Card className={cn(
      "transition-all duration-200",
      isActive && "ring-2 ring-primary-400 shadow-xl bg-gradient-to-br from-white to-primary-50"
    )}>
      <div className="flex items-start justify-between mb-4">
        <div className="flex items-center space-x-3">
          <div className={cn(
            "w-12 h-12 rounded-lg flex items-center justify-center",
            container.status === 'connected' ? "bg-green-50 text-green-600" :
            container.status === 'disconnected' ? "bg-red-50 text-red-600" :
            "bg-yellow-50 text-yellow-600"
          )}>
            <Server className="w-6 h-6" />
          </div>
          <div>
            <h3 className="font-bold text-gray-900">{container.name}</h3>
            <p className="text-sm text-gray-500">Port {container.port}</p>
            {container.description && (
              <p className="text-xs text-gray-400 mt-1">{container.description}</p>
            )}
          </div>
        </div>
        <div className="flex items-center space-x-2">
          <StatusIcon className={cn(
            "w-5 h-5",
            container.status === 'connected' ? "text-green-500" :
            container.status === 'disconnected' ? "text-red-500" : "text-yellow-500"
          )} />
          {isActive && (
            <span className="text-xs bg-primary-100 text-primary-700 px-2 py-1 rounded-full font-medium">
              Active
            </span>
          )}
        </div>
      </div>

      <div className="space-y-3">
        <InfoItem label="Connection" value={
          <StatusBadge status={container.status} size="xs" />
        } />

        <InfoItem label="DB Status" value={
          <StatusBadge status={getDatabaseStatus() as any} size="xs" />
        } />

        <InfoItem label="ECS ID" value={container.ecs_id} icon={Cloud} />

        <InfoItem label="URL" value={
          <span className="font-mono text-xs">{container.url}</span>
        } />

        <InfoItem label="Last Checked" value={formatTimeAgoLocal(container.lastChecked)} />

        {container.status === 'connected' && container.healthData && container.statsSummary && (
          <div className="pt-3 border-t border-gray-100 space-y-3">
            <InfoItem
              label="Services"
              value={
                <div className="flex items-center space-x-1" title="Qdrant, PG Vector, PG Convo, Redis">
                  {Object.values(container.healthData.services).map((service, index) => (
                    <Database
                      key={index}
                      className={cn(
                        "w-3 h-3",
                        service.healthy ? 'text-green-500' : 'text-red-500'
                      )}
                    />
                  ))}
                </div>
              }
            />
            <InfoItem label="Users" value={container.statsSummary.total_users} icon={Users} />
            <InfoItem label="Conversations" value={container.statsSummary.total_conversations} icon={MessageSquare} />
          </div>
        )}
      </div>

      <div className="flex items-center space-x-2 mt-6">
        <button
          onClick={() => onSelect(container.id)}
          disabled={isActive}
          className={cn(
            "flex-1 flex items-center justify-center space-x-2 px-4 py-2 rounded-lg font-medium transition-all",
            isActive
              ? "bg-gradient-to-r from-primary-100 to-primary-200 text-primary-800 cursor-not-allowed"
              : "bg-gradient-to-r from-primary-600 to-primary-700 text-white hover:from-primary-700 hover:to-primary-800 shadow-lg"
          )}
        >
          <Zap className="w-4 h-4" />
          <span>{isActive ? 'Active' : 'Select'}</span>
        </button>

        <button
          onClick={() => onView(container.id)}
          className="p-2 text-gray-500 hover:text-gray-700 hover:bg-gray-100 rounded-lg transition-colors"
          title="View Details"
        >
          <Eye className="w-4 h-4" />
        </button>

        <button
          onClick={() => onRefresh(container.id)}
          className="p-2 text-gray-500 hover:text-gray-700 hover:bg-gray-100 rounded-lg transition-colors"
          title="Refresh Status"
        >
          <RefreshCw className="w-4 h-4" />
        </button>

        {!container.isDefault && (
          <button
            onClick={() => onDelete(container.id)}
            className="p-2 text-red-500 hover:text-red-700 hover:bg-red-50 rounded-lg transition-colors"
            title="Delete Container"
          >
            <Trash2 className="w-4 h-4" />
          </button>
        )}
      </div>
    </Card>
  );
};

export const MemoryContainerSelector: React.FC = () => {
  const {
    containers,
    activeContainerId,
    loading,
    loadInitialContainers,
    setActiveContainer,
    checkContainerStatus,
    checkAllContainers,
    loadContainerUsers,
  } = useContainerStore();

  useEffect(() => {
    // Load containers from the backend when the component mounts
    loadInitialContainers();
  }, [loadInitialContainers]);

  useEffect(() => {
    // Load users when activeContainerId changes
    if (activeContainerId) {
      loadContainerUsers(activeContainerId);
    }
  }, [activeContainerId, loadContainerUsers]);

  const handleViewContainer = (id: string) => {
    setActiveContainer(id);
    // Navigate to health dashboard or show details
  };

  const handleSelectContainer = async (id: string) => {
    setActiveContainer(id);
    // Load users for the newly selected container
    await loadContainerUsers(id);
  };

  const connectedContainers = containers.filter(c => c.status === 'connected');
  const disconnectedContainers = containers.filter(c => c.status === 'disconnected');
  const activeContainer = containers.find(c => c.id === activeContainerId);

  return (
    <PageLayout>
      <PageHeader
        title="Memory Container Selector"
        subtitle="Select and manage your active memory container for database operations"
        icon={Container}
        iconGradient="from-indigo-500 to-purple-600"
        lastUpdate={getTimezoneInfo().abbreviation}
        dataCount={`${containers.length} containers`}
        actions={
          <button
            onClick={() => checkAllContainers()}
            disabled={loading.isLoading}
            className="flex items-center space-x-2 px-4 py-2 bg-white border border-gray-300 text-gray-700 rounded-lg hover:bg-gray-50 disabled:opacity-50 transition-colors"
          >
            <RefreshCw className={cn("w-4 h-4", loading.isLoading && "animate-spin")} />
            <span>Refresh All</span>
          </button>
        }
      />

      {/* Active Container Highlight */}
      {activeContainer && (
        <Card className="bg-gradient-to-r from-primary-50 via-blue-50 to-purple-50 border-primary-200">
          <div className="flex items-center justify-between">
            <div className="flex items-center space-x-4">
              <div className="w-14 h-14 bg-white rounded-xl shadow-lg flex items-center justify-center">
                <Server className="w-8 h-8 text-primary-600" />
              </div>
              <div>
                <h3 className="text-lg font-semibold text-gray-900">Active Memory Container</h3>
                <p className="text-gray-700 mt-1">
                  Currently connected to <span className="font-bold text-primary-600">{activeContainer.name}</span>
                </p>
                <p className="text-sm text-gray-600 mt-1">
                  {activeContainer.url} • <StatusBadge status={activeContainer.status} size="xs" />
                </p>
              </div>
            </div>
            {activeContainer.statsSummary && (
              <div className="flex items-center space-x-6 text-sm">
                <div className="text-center">
                  <p className="text-2xl font-bold text-gray-900">{activeContainer.statsSummary.total_users}</p>
                  <p className="text-xs text-gray-600">Users</p>
                </div>
                <div className="text-center">
                  <p className="text-2xl font-bold text-gray-900">{activeContainer.statsSummary.total_conversations}</p>
                  <p className="text-xs text-gray-600">Conversations</p>
                </div>
              </div>
            )}
          </div>
        </Card>
      )}

      {/* Statistics */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        <StatCard
          title="Connected"
          value={connectedContainers.length}
          icon={CheckCircle}
          iconColor="text-green-600"
          iconBgColor="bg-green-50"
        />
        <StatCard
          title="Disconnected"
          value={disconnectedContainers.length}
          icon={XCircle}
          iconColor="text-red-600"
          iconBgColor="bg-red-50"
        />
        <StatCard
          title="Total Containers"
          value={containers.length}
          icon={Server}
          iconColor="text-primary-600"
          iconBgColor="bg-primary-50"
        />
      </div>

      {/* Status Legend */}
      <Card className="bg-gray-50">
        <p className="text-sm font-medium text-gray-700 mb-3">Status Guide:</p>
        <div className="flex flex-wrap gap-4 text-xs">
          <div className="flex items-center gap-2">
            <StatusBadge status="registered" size="xs" />
            <span className="text-gray-600">Newly registered, awaiting confirmation</span>
          </div>
          <div className="flex items-center gap-2">
            <StatusBadge status="confirmed" size="xs" />
            <span className="text-gray-600">Registration confirmed, ready to report</span>
          </div>
          <div className="flex items-center gap-2">
            <StatusBadge status="active" size="xs" />
            <span className="text-gray-600">Actively reporting and healthy</span>
          </div>
          <div className="flex items-center gap-2">
            <StatusBadge status="inactive" size="xs" />
            <span className="text-gray-600">No response to health checks</span>
          </div>
        </div>
      </Card>

      {/* Containers Grid */}
      <PageSection
        title="Available Memory Containers"
        icon={Database}
      >
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {containers.map((container) => (
            <ContainerCard
              key={container.id}
              container={container}
              isActive={container.id === activeContainerId}
              onSelect={handleSelectContainer}
              onView={handleViewContainer}
              onDelete={() => { /* Delete is disabled */ }}
              onRefresh={checkContainerStatus}
            />
          ))}
          {containers.length === 0 && (
            <div className="col-span-full text-center py-12 text-gray-500">
              <Server className="w-12 h-12 mx-auto mb-4 text-gray-300" />
              <p className="text-lg font-medium">No memory containers available</p>
              <p className="text-sm mt-2">Please configure containers in the Container Dashboard</p>
            </div>
          )}
        </div>
      </PageSection>
    </PageLayout>
  );
};
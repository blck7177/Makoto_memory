import React, { useState, useEffect } from 'react';
import {
  Server,
  Plus,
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
  Bot,
  Activity,
  Container,
  Cpu,
  HardDrive,
} from 'lucide-react';
import { cn, formatTimeAgoLocal, getTimezoneInfo } from '../utils/helpers';
import { useContainerStore } from '../stores/containerStore';
import type { ContainerInfo, AddContainerFormData } from '../types';
import type { ProviderInfo } from '../types/provider';
import { agentApi, brokerApi, type AgentsStatusResponse } from '../services/api';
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
}

const ContainerCard: React.FC<ContainerCardProps> = ({
  container,
  isActive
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
      isActive && "ring-2 ring-primary-300 shadow-lg"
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
            <span className="text-xs bg-primary-100 text-primary-700 px-2 py-1 rounded-full">
              Selected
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
    </Card>
  );
};

// Agent Card Component
interface AgentCardProps {
  agentId: string;
  agent: any;
}

const AgentCard: React.FC<AgentCardProps> = ({ agentId, agent }) => {
  return (
    <Card>
      <div className="flex items-start justify-between mb-4">
        <div className="flex items-center space-x-3">
          <div className={cn(
            "w-12 h-12 rounded-lg flex items-center justify-center",
            agent.registration.status === 'active' ? "bg-green-50 text-green-600" :
            agent.registration.status === 'inactive' ? "bg-red-50 text-red-600" :
            agent.registration.status === 'confirmed' ? "bg-blue-50 text-blue-600" :
            "bg-yellow-50 text-yellow-600"
          )}>
            <Bot className="w-6 h-6" />
          </div>
          <div>
            <h3 className="font-bold text-gray-900">{agent.registration.agent_name}</h3>
            <p className="text-sm text-gray-500">{agent.registration.agent_type}</p>
            {agent.registration.agent_description && (
              <p className="text-xs text-gray-400 mt-1">{agent.registration.agent_description}</p>
            )}
          </div>
        </div>
        <Activity className={cn(
          "w-5 h-5",
          agent.registration.status === 'active' ? "text-green-500" :
          agent.registration.status === 'inactive' ? "text-red-500" : "text-blue-500"
        )} />
      </div>

      <div className="space-y-3">
        <InfoItem label="Status" value={
          <StatusBadge status={agent.registration.status as any} size="xs" />
        } />

        <InfoItem label="Location" value={
          <span className="font-mono text-xs">
            {agent.registration.internal_ip}:{agent.registration.port}
          </span>
        } />

        <InfoItem label="Active Executions" value={agent.current_active_sessions || 0} icon={MessageSquare} />

        {agent.latest_report && (
          <InfoItem label="Uptime" value={
            `${Math.floor(agent.latest_report.uptime_seconds / 3600)}h ${Math.floor((agent.latest_report.uptime_seconds % 3600) / 60)}m`
          } />
        )}

        <InfoItem label="Last Seen" value={
          agent.registration.last_seen ? formatTimeAgoLocal(agent.registration.last_seen) : 'Never'
        } />
      </div>
    </Card>
  );
};

// Provider Service Card
interface ProviderCardProps {
  provider: ProviderInfo;
}

const ProviderCard: React.FC<ProviderCardProps> = ({ provider }) => {
  const getStatus = (): 'connected' | 'disconnected' | 'checking' => {
    if (provider.status === 'active') return 'connected';
    if (provider.status === 'inactive') return 'disconnected';
    if (provider.status === 'registered' || provider.status === 'confirmed') return 'checking';
    return 'disconnected';
  };

  const status = getStatus();
  const statusIcons = {
    connected: CheckCircle,
    disconnected: XCircle,
    checking: AlertCircle,
  };

  const StatusIcon = statusIcons[status];

  return (
    <Card>
      <div className="flex items-start justify-between mb-4">
        <div className="flex items-center space-x-3">
          <div className={cn(
            "w-12 h-12 rounded-lg flex items-center justify-center",
            status === 'connected' ? "bg-purple-50 text-purple-600" :
            status === 'disconnected' ? "bg-red-50 text-red-600" :
            "bg-yellow-50 text-yellow-600"
          )}>
            <Cpu className="w-6 h-6" />
          </div>
          <div>
            <h3 className="font-bold text-gray-900">{provider.provider_name || 'Provider Service'}</h3>
            <p className="text-sm text-gray-500">Port {provider.port}</p>
            <p className="text-xs text-gray-400 mt-1">
              {provider.provider_description || 'Model Provider Service'}
            </p>
          </div>
        </div>
        <StatusIcon className={cn(
          "w-5 h-5",
          status === 'connected' ? "text-green-500" :
          status === 'disconnected' ? "text-red-500" : "text-yellow-500"
        )} />
      </div>

      <div className="space-y-3">
        <InfoItem label="Status" value={
          <StatusBadge status={status} size="xs" />
        } />

        {provider.capabilities && (
          <InfoItem label="Capabilities" value={
            <div className="flex gap-1">
              {provider.capabilities.tts && (
                <span className="text-xs px-2 py-1 bg-blue-100 text-blue-700 rounded">TTS</span>
              )}
              {provider.capabilities.embedding && (
                <span className="text-xs px-2 py-1 bg-green-100 text-green-700 rounded">Embedding</span>
              )}
            </div>
          } />
        )}

        {provider.models && (
          <InfoItem label="Models" value={
            <div className="text-xs">
              {provider.models.tts && provider.models.tts.length > 0 && (
                <div>TTS: {provider.models.tts.join(', ')}</div>
              )}
              {provider.models.embedding && provider.models.embedding.length > 0 && (
                <div>Embed: {provider.models.embedding.join(', ')}</div>
              )}
            </div>
          } />
        )}

        <InfoItem label="Provider ID" value={provider.provider_id} />

        <InfoItem label="URL" value={
          <span className="font-mono text-xs">
            http://{provider.internal_ip}:{provider.port}
          </span>
        } />

        {provider.uptime_seconds !== undefined && (
          <InfoItem label="Uptime" value={
            `${Math.floor(provider.uptime_seconds / 3600)}h ${Math.floor((provider.uptime_seconds % 3600) / 60)}m`
          } />
        )}

        <InfoItem label="Last Seen" value={
          provider.last_seen ? formatTimeAgoLocal(provider.last_seen) : 'Never'
        } />
      </div>
    </Card>
  );
};

// Object Storage Card
interface ObjectStorageCardProps {
  service: any;
}

const ObjectStorageCard: React.FC<ObjectStorageCardProps> = ({ service }) => {
  const getStatus = (): 'connected' | 'disconnected' | 'checking' => {
    if (!service.confirmed) return 'disconnected';
    if (service.status === 'active') return 'connected';
    if (service.status === 'registered') return 'checking';
    return 'disconnected';
  };

  const status = getStatus();
  const statusIcons = {
    connected: CheckCircle,
    disconnected: XCircle,
    checking: AlertCircle,
  };

  const StatusIcon = statusIcons[status];

  return (
    <Card>
      <div className="flex items-start justify-between mb-4">
        <div className="flex items-center space-x-3">
          <div className={cn(
            "w-12 h-12 rounded-lg flex items-center justify-center",
            status === 'connected' ? "bg-green-50 text-green-600" :
            status === 'disconnected' ? "bg-red-50 text-red-600" :
            "bg-yellow-50 text-yellow-600"
          )}>
            <Cloud className="w-6 h-6" />
          </div>
          <div>
            <h3 className="font-bold text-gray-900">{service.service_name || 'Object Storage Service'}</h3>
            <p className="text-sm text-gray-500">Port {service.port}</p>
            <p className="text-xs text-gray-400 mt-1">
              {service.service_description || 'Handles audio and image storage with LLM description'}
            </p>
          </div>
        </div>
        <StatusIcon className={cn(
          "w-5 h-5",
          status === 'connected' ? "text-green-500" :
          status === 'disconnected' ? "text-red-500" : "text-yellow-500"
        )} />
      </div>

      <div className="space-y-3">
        <InfoItem label="Connection" value={
          <StatusBadge status={status} size="xs" />
        } />

        <InfoItem label="Storage Type" value={
          <StatusBadge status="unknown" size="xs" label={service.storage_type || 'minio'} />
        } />

        <InfoItem label="Service ID" value={service.object_service_id} />

        <InfoItem label="URL" value={
          <span className="font-mono text-xs">
            http://{service.internal_ip}:{service.port}
          </span>
        } />

        <InfoItem label="Last Seen" value={
          service.last_seen ? formatTimeAgoLocal(service.last_seen) : 'Never'
        } />
      </div>
    </Card>
  );
};

export const ContainerDashboard: React.FC = () => {
  const {
    containers,
    activeContainerId,
    loading,
    loadInitialContainers,
    setActiveContainer,
    checkContainerStatus,
    checkAllContainers,
  } = useContainerStore();

  const [agentsData, setAgentsData] = useState<AgentsStatusResponse | null>(null);
  const [agentsLoading, setAgentsLoading] = useState(false);
  const [objectServices, setObjectServices] = useState<any[]>([]);
  const [objectServicesLoading, setObjectServicesLoading] = useState(false);
  const [providers, setProviders] = useState<ProviderInfo[]>([]);
  const [providersLoading, setProvidersLoading] = useState(false);

  useEffect(() => {
    loadInitialContainers();
    fetchAgentsStatus();
    fetchObjectServices();
    fetchProviders();
  }, [loadInitialContainers]);

  const fetchAgentsStatus = async () => {
    try {
      setAgentsLoading(true);
      const data = await agentApi.getAgentsStatus();
      setAgentsData(data);
    } catch (error) {
      console.error('Failed to fetch agents status:', error);
    } finally {
      setAgentsLoading(false);
    }
  };

  const fetchObjectServices = async () => {
    try {
      setObjectServicesLoading(true);
      const data = await brokerApi.getObjectServices();
      setObjectServices(data);
    } catch (error) {
      console.error('Failed to fetch object services:', error);
    } finally {
      setObjectServicesLoading(false);
    }
  };

  const fetchProviders = async () => {
    try {
      setProvidersLoading(true);
      const data = await brokerApi.getProviders();
      setProviders(data);
    } catch (error) {
      console.error('Failed to fetch providers:', error);
    } finally {
      setProvidersLoading(false);
    }
  };

  const connectedContainers = containers.filter(c => c.status === 'connected');
  const disconnectedContainers = containers.filter(c => c.status === 'disconnected');

  return (
    <PageLayout>
      <PageHeader
        title="Container Dashboard"
        subtitle="Manage and monitor your Memory Management containers"
        icon={Container}
        iconGradient="from-blue-500 to-indigo-600"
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

      {/* Statistics */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-5 gap-6">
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
        <StatCard
          title="Registered Agents"
          value={agentsLoading ? '-' : agentsData?.summary?.total_agents || 0}
          icon={Bot}
          iconColor="text-purple-600"
          iconBgColor="bg-purple-50"
        />
        <StatCard
          title="Provider Services"
          value={providersLoading ? '-' : providers.length}
          icon={Cpu}
          iconColor="text-indigo-600"
          iconBgColor="bg-indigo-50"
        />
      </div>

      {/* Agents Section */}
      {agentsData && Object.keys(agentsData.agents).length > 0 && (
        <PageSection
          title="Agents"
          icon={Bot}
        >
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            {Object.entries(agentsData.agents).map(([agentId, agent]) => (
              <AgentCard
                key={agentId}
                agentId={agentId}
                agent={agent}
              />
            ))}
          </div>
        </PageSection>
      )}

      {/* Memory Containers Section */}
      <PageSection
        title="Memory Containers"
        icon={Server}
      >
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {containers.map((container) => (
            <ContainerCard
              key={container.id}
              container={container}
              isActive={container.id === activeContainerId}
            />
          ))}
          {containers.length === 0 && (
            <div className="col-span-full text-center py-8 text-gray-500">
              No containers configured
            </div>
          )}
        </div>
      </PageSection>

      {/* Provider Services Section */}
      <PageSection
        title="Provider Services"
        icon={Cpu}
      >
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {providersLoading ? (
            <div className="text-gray-500">Loading provider services...</div>
          ) : providers.length > 0 ? (
            providers.map((provider) => (
              <ProviderCard key={provider.provider_id} provider={provider} />
            ))
          ) : (
            <div className="col-span-full text-center py-8 text-gray-500">
              No provider services registered
            </div>
          )}
        </div>
      </PageSection>

      {/* Object Storage Section */}
      <PageSection
        title="Object Storage Services"
        icon={Cloud}
      >
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {objectServicesLoading ? (
            <div className="text-gray-500">Loading object services...</div>
          ) : objectServices.length > 0 ? (
            objectServices.map((service) => (
              <ObjectStorageCard key={service.object_service_id} service={service} />
            ))
          ) : (
            <div className="col-span-full text-center py-8 text-gray-500">
              No object services registered
            </div>
          )}
        </div>
      </PageSection>
    </PageLayout>
  );
};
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
  HardDrive,
  Activity,
  Package,
} from 'lucide-react';
import { cn, formatTimeAgoLocal, getTimezoneInfo } from '../utils/helpers';
import { useObjectServiceStore } from '../stores/objectServiceStore';
import type { ObjectServiceInfo } from '../types';

interface ServiceCardProps {
  service: ObjectServiceInfo;
  isActive: boolean;
  onSelect: (id: string) => void;
  onView: (id: string) => void;
  onDelete: (id: string) => void;
  onRefresh: (id: string) => void;
}

const ServiceCard: React.FC<ServiceCardProps> = ({
  service,
  isActive,
  onSelect,
  onView,
  onDelete,
  onRefresh
}) => {
  const statusColors = {
    connected: 'text-success-600 bg-success-50 border-success-200',
    disconnected: 'text-error-600 bg-error-50 border-error-200',
    checking: 'text-warning-600 bg-warning-50 border-warning-200',
  };

  const statusIcons = {
    connected: CheckCircle,
    disconnected: XCircle,
    checking: AlertCircle,
  };

  const StatusIcon = statusIcons[service.status];

  return (
    <div className={cn(
      "bg-white rounded-xl shadow-soft border-2 p-6 transition-all duration-200",
      isActive ? "border-primary-300 shadow-lg ring-2 ring-primary-200" : "border-gray-200 hover:border-gray-300"
    )}>
      <div className="flex items-start justify-between mb-4">
        <div className="flex items-center space-x-3">
          <div className={cn(
            "w-12 h-12 rounded-lg flex items-center justify-center",
            statusColors[service.status]
          )}>
            <Package className="w-6 h-6" />
          </div>
          <div>
            <h3 className="font-bold text-gray-900">{service.name}</h3>
            <p className="text-sm text-gray-500">Port {service.port}</p>
            {service.description && (
              <p className="text-xs text-gray-400 mt-1">{service.description}</p>
            )}
          </div>
        </div>
        <div className="flex items-center space-x-2">
          <StatusIcon className={cn(
            "w-5 h-5",
            service.status === 'connected' ? "text-success-500" : 
            service.status === 'disconnected' ? "text-error-500" : "text-warning-500"
          )} />
          {isActive && (
            <span className="text-xs bg-primary-100 text-primary-700 px-2 py-1 rounded-full font-medium">
              Active
            </span>
          )}
        </div>
      </div>

      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <span className="text-sm text-gray-500">Connection</span>
          <span className={cn(
            "text-sm font-medium capitalize",
            service.status === 'connected' ? "text-success-600" : 
            service.status === 'disconnected' ? "text-error-600" : "text-warning-600"
          )}>
            {service.status}
          </span>
        </div>

        <div className="flex items-center justify-between">
          <span className="text-sm text-gray-500">Storage Type</span>
          <div className="flex items-center space-x-1">
            <Database className="w-3 h-3 text-gray-400" />
            <span className="text-sm font-medium text-gray-700 uppercase">{service.storageType || 'MinIO'}</span>
          </div>
        </div>

        {service.minioEndpoint && (
          <div className="flex items-center justify-between">
            <span className="text-sm text-gray-500">MinIO Endpoint</span>
            <span className="text-sm text-gray-700 font-mono">{service.minioEndpoint}</span>
          </div>
        )}

        <div className="flex items-center justify-between">
          <span className="text-sm text-gray-500">URL</span>
          <span className="text-sm text-gray-700 font-mono">{service.url}</span>
        </div>

        <div className="flex items-center justify-between">
          <span className="text-sm text-gray-500">Last Checked</span>
          <span className="text-sm text-gray-700">
            {formatTimeAgoLocal(service.lastChecked)}
          </span>
        </div>

        {service.status === 'connected' && service.statsSummary && (
          <div className="pt-3 border-t border-gray-100 space-y-3">
            <div className="flex items-center justify-between">
              <span className="text-sm text-gray-500">Objects</span>
              <div className="flex items-center space-x-1">
                <HardDrive className="w-3 h-3 text-gray-400" />
                <span className="text-sm font-medium text-gray-700">{service.statsSummary.total_objects}</span>
              </div>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-sm text-gray-500">Users</span>
              <div className="flex items-center space-x-1">
                <Users className="w-3 h-3 text-gray-400" />
                <span className="text-sm font-medium text-gray-700">{service.statsSummary.total_users}</span>
              </div>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-sm text-gray-500">Storage</span>
              <div className="flex items-center space-x-1">
                <Database className="w-3 h-3 text-gray-400" />
                <span className="text-sm font-medium text-gray-700">
                  {service.statsSummary.storage_stats.total_size_gb.toFixed(2)} GB
                </span>
              </div>
            </div>
            {service.capabilities && (
              <div className="flex items-center justify-between">
                <span className="text-sm text-gray-500">Max File Size</span>
                <span className="text-sm font-medium text-gray-700">
                  {service.capabilities.max_file_size_mb} MB
                </span>
              </div>
            )}
          </div>
        )}
      </div>

      <div className="flex items-center space-x-2 mt-6">
        <button
          onClick={() => onSelect(service.id)}
          disabled={isActive}
          className={cn(
            "flex-1 flex items-center justify-center space-x-2 px-4 py-2 rounded-lg font-medium transition-colors",
            isActive
              ? "bg-primary-100 text-primary-700 cursor-not-allowed"
              : "bg-primary-600 text-white hover:bg-primary-700"
          )}
        >
          <Globe className="w-4 h-4" />
          <span>{isActive ? 'Active' : 'Select'}</span>
        </button>

        <button
          onClick={() => onView(service.id)}
          className="p-2 text-gray-500 hover:text-gray-700 hover:bg-gray-100 rounded-lg transition-colors"
          title="View Details"
        >
          <Eye className="w-4 h-4" />
        </button>

        <button
          onClick={() => onRefresh(service.id)}
          className="p-2 text-gray-500 hover:text-gray-700 hover:bg-gray-100 rounded-lg transition-colors"
          title="Refresh Status"
        >
          <RefreshCw className="w-4 h-4" />
        </button>
      </div>
    </div>
  );
};

export const ObjectServiceSelector: React.FC = () => {
  const {
    objectServices,
    activeObjectServiceId,
    loading,
    loadInitialObjectServices,
    setActiveObjectService,
    checkObjectServiceStatus,
    checkAllObjectServices,
  } = useObjectServiceStore();

  useEffect(() => {
    // Load services from the backend when the component mounts
    loadInitialObjectServices();
  }, [loadInitialObjectServices]);

  const handleViewService = (id: string) => {
    setActiveObjectService(id);
    // Navigate to storage dashboard or show details
  };

  const connectedServices = objectServices.filter(s => s.status === 'connected');
  const disconnectedServices = objectServices.filter(s => s.status === 'disconnected');
  const activeService = objectServices.find(s => s.id === activeObjectServiceId);

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold text-gray-900">Object Service Selector</h1>
          <p className="text-gray-600 mt-1">
            Select and manage your active object storage service for file operations
          </p>
          <div className="flex items-center space-x-4 mt-2">
            <span className="text-sm text-gray-500">
              {objectServices.length} object service{objectServices.length !== 1 ? 's' : ''} available
            </span>
            <span className="text-xs text-gray-400">
              Times in {getTimezoneInfo().abbreviation}
            </span>
          </div>
        </div>
        <div className="flex items-center space-x-3">
          <button
            onClick={() => checkAllObjectServices()}
            disabled={loading.isLoading}
            className="flex items-center space-x-2 px-4 py-2 border border-gray-300 text-gray-700 rounded-lg hover:bg-gray-50 disabled:opacity-50 transition-colors"
          >
            <RefreshCw className={cn("w-4 h-4", loading.isLoading && "animate-spin")} />
            <span>Refresh All</span>
          </button>
        </div>
      </div>

      {/* Active Service Summary */}
      {activeService && (
        <div className="bg-gradient-to-r from-primary-50 to-primary-100 rounded-xl p-6 border border-primary-200">
          <div className="flex items-center justify-between">
            <div>
              <h3 className="text-lg font-semibold text-primary-900">Active Object Service</h3>
              <p className="text-primary-700 mt-1">
                Currently connected to <span className="font-medium">{activeService.name}</span>
              </p>
              <p className="text-sm text-primary-600 mt-1">
                {activeService.url} • Status: {activeService.status}
              </p>
              {activeService.statsSummary && (
                <p className="text-sm text-primary-600 mt-1">
                  {activeService.statsSummary.total_objects} objects • {activeService.statsSummary.storage_stats.total_size_gb.toFixed(2)} GB storage
                </p>
              )}
            </div>
            <div className="text-right">
              <div className="flex items-center space-x-2">
                <div className={cn(
                  "w-3 h-3 rounded-full",
                  activeService.status === 'connected' ? "bg-success-500" : 
                  activeService.status === 'disconnected' ? "bg-error-500" : "bg-warning-500"
                )} />
                <span className="text-sm font-medium text-primary-800 capitalize">
                  {activeService.status}
                </span>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Statistics */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        <div className="bg-white rounded-xl shadow-soft border border-gray-200 p-6">
          <div className="flex items-center space-x-3">
            <div className="w-12 h-12 bg-success-50 rounded-lg flex items-center justify-center">
              <CheckCircle className="w-6 h-6 text-success-600" />
            </div>
            <div>
              <p className="text-2xl font-bold text-gray-900">{connectedServices.length}</p>
              <p className="text-sm text-gray-600">Connected</p>
            </div>
          </div>
        </div>

        <div className="bg-white rounded-xl shadow-soft border border-gray-200 p-6">
          <div className="flex items-center space-x-3">
            <div className="w-12 h-12 bg-error-50 rounded-lg flex items-center justify-center">
              <XCircle className="w-6 h-6 text-error-600" />
            </div>
            <div>
              <p className="text-2xl font-bold text-gray-900">{disconnectedServices.length}</p>
              <p className="text-sm text-gray-600">Disconnected</p>
            </div>
          </div>
        </div>

        <div className="bg-white rounded-xl shadow-soft border border-gray-200 p-6">
          <div className="flex items-center space-x-3">
            <div className="w-12 h-12 bg-primary-50 rounded-lg flex items-center justify-center">
              <Package className="w-6 h-6 text-primary-600" />
            </div>
            <div>
              <p className="text-2xl font-bold text-gray-900">{objectServices.length}</p>
              <p className="text-sm text-gray-600">Total Services</p>
            </div>
          </div>
        </div>
      </div>

      {/* Status Legend */}
      <div className="bg-gray-50 rounded-lg p-4 border border-gray-200">
        <p className="text-sm font-medium text-gray-700 mb-2">Status Guide:</p>
        <div className="flex flex-wrap gap-4 text-xs">
          <div className="flex items-center gap-1">
            <span className="w-2 h-2 bg-yellow-500 rounded-full"></span>
            <span className="text-gray-600">Registered - Newly registered, awaiting confirmation</span>
          </div>
          <div className="flex items-center gap-1">
            <span className="w-2 h-2 bg-blue-500 rounded-full"></span>
            <span className="text-gray-600">Confirmed - Registration confirmed, ready to serve</span>
          </div>
          <div className="flex items-center gap-1">
            <span className="w-2 h-2 bg-green-500 rounded-full"></span>
            <span className="text-gray-600">Active - Actively serving and healthy</span>
          </div>
          <div className="flex items-center gap-1">
            <span className="w-2 h-2 bg-red-500 rounded-full"></span>
            <span className="text-gray-600">Inactive - No recent reports received</span>
          </div>
        </div>
      </div>

      {/* Services Grid */}
      <div>
        <h3 className="text-lg font-semibold text-gray-900 mb-4">Available Object Services</h3>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {objectServices.map((service) => (
            <ServiceCard
              key={service.id}
              service={service}
              isActive={service.id === activeObjectServiceId}
              onSelect={setActiveObjectService}
              onView={handleViewService}
              onDelete={() => { /* Delete is disabled */ }}
              onRefresh={checkObjectServiceStatus}
            />
          ))}
        </div>
      </div>
    </div>
  );
};
/**
 * Provider Monitoring Store
 * Manages state for provider monitoring features
 */

import { create } from 'zustand';
import { providerMonitoringApi } from '../services/providerMonitoringApi';
import type {
  Provider,
  ProviderDashboardResponse,
  DashboardSummary,
  ProviderDetailedStatusResponse,
  HealthOverviewResponse,
  ContainerPerformance,
  TimeSeriesMetricsResponse,
  TimeSeriesMetricsParams,
  RealtimeStatsResponse,
  ResourceSummaryResponse,
  ProviderFilters,
  ContainerFilters,
} from '../types/providerMonitoring';

interface ProviderMonitoringState {
  // Dashboard data
  providers: Provider[];
  summary: DashboardSummary | null;
  dashboardGeneratedAt: string | null;

  // Selected provider details
  selectedProviderId: string | null;
  selectedProviderDetails: ProviderDetailedStatusResponse | null;

  // Health overview
  healthOverview: HealthOverviewResponse | null;

  // Container performance
  containerPerformance: ContainerPerformance[];

  // Time series data cache
  timeSeriesCache: Map<string, TimeSeriesMetricsResponse>;

  // Real-time stats
  realtimeStats: RealtimeStatsResponse | null;

  // Resource summary
  resourceSummary: ResourceSummaryResponse | null;

  // Filters
  providerFilters: ProviderFilters;
  containerFilters: ContainerFilters;

  // Loading states
  loading: {
    dashboard: boolean;
    providerDetails: boolean;
    healthOverview: boolean;
    containerPerformance: boolean;
    timeSeries: boolean;
    realtimeStats: boolean;
    resourceSummary: boolean;
  };

  // Error states
  errors: {
    dashboard: string | null;
    providerDetails: string | null;
    healthOverview: string | null;
    containerPerformance: string | null;
    timeSeries: string | null;
    realtimeStats: string | null;
    resourceSummary: string | null;
  };

  // Auto-refresh
  autoRefreshInterval: number | null;
  lastRefreshTime: Date | null;

  // Actions
  loadDashboard: () => Promise<void>;
  loadProviderDetails: (providerId: string) => Promise<void>;
  loadHealthOverview: () => Promise<void>;
  loadContainerPerformance: () => Promise<void>;
  loadTimeSeriesMetrics: (params: TimeSeriesMetricsParams) => Promise<void>;
  loadRealtimeStats: () => Promise<void>;
  loadResourceSummary: () => Promise<void>;

  selectProvider: (providerId: string | null) => void;
  setProviderFilters: (filters: ProviderFilters) => void;
  setContainerFilters: (filters: ContainerFilters) => void;

  startAutoRefresh: (intervalMs: number) => void;
  stopAutoRefresh: () => void;
  refreshAll: () => Promise<void>;

  clearErrors: () => void;
  clearCache: () => void;
}

export const useProviderMonitoringStore = create<ProviderMonitoringState>((set, get) => ({
  // Initial state
  providers: [],
  summary: null,
  dashboardGeneratedAt: null,

  selectedProviderId: null,
  selectedProviderDetails: null,

  healthOverview: null,
  containerPerformance: [],
  timeSeriesCache: new Map(),
  realtimeStats: null,
  resourceSummary: null,

  providerFilters: {},
  containerFilters: {},

  loading: {
    dashboard: false,
    providerDetails: false,
    healthOverview: false,
    containerPerformance: false,
    timeSeries: false,
    realtimeStats: false,
    resourceSummary: false,
  },

  errors: {
    dashboard: null,
    providerDetails: null,
    healthOverview: null,
    containerPerformance: null,
    timeSeries: null,
    realtimeStats: null,
    resourceSummary: null,
  },

  autoRefreshInterval: null,
  lastRefreshTime: null,

  // Actions
  loadDashboard: async () => {
    set((state) => ({
      loading: { ...state.loading, dashboard: true },
      errors: { ...state.errors, dashboard: null },
    }));

    try {
      const response = await providerMonitoringApi.getProviderDashboard();
      set({
        providers: response.providers,
        summary: response.summary,
        dashboardGeneratedAt: response.generated_at,
        lastRefreshTime: new Date(),
        loading: (state) => ({ ...state.loading, dashboard: false }),
      });
    } catch (error) {
      set((state) => ({
        loading: { ...state.loading, dashboard: false },
        errors: {
          ...state.errors,
          dashboard: error instanceof Error ? error.message : 'Failed to load dashboard',
        },
      }));
    }
  },

  loadProviderDetails: async (providerId: string) => {
    set((state) => ({
      loading: { ...state.loading, providerDetails: true },
      errors: { ...state.errors, providerDetails: null },
    }));

    try {
      const response = await providerMonitoringApi.getProviderDetailedStatus(providerId);
      set({
        selectedProviderDetails: response,
        loading: (state) => ({ ...state.loading, providerDetails: false }),
      });
    } catch (error) {
      set((state) => ({
        loading: { ...state.loading, providerDetails: false },
        errors: {
          ...state.errors,
          providerDetails: error instanceof Error ? error.message : 'Failed to load provider details',
        },
      }));
    }
  },

  loadHealthOverview: async () => {
    set((state) => ({
      loading: { ...state.loading, healthOverview: true },
      errors: { ...state.errors, healthOverview: null },
    }));

    try {
      const response = await providerMonitoringApi.getHealthOverview();
      set({
        healthOverview: response,
        loading: (state) => ({ ...state.loading, healthOverview: false }),
      });
    } catch (error) {
      set((state) => ({
        loading: { ...state.loading, healthOverview: false },
        errors: {
          ...state.errors,
          healthOverview: error instanceof Error ? error.message : 'Failed to load health overview',
        },
      }));
    }
  },

  loadContainerPerformance: async () => {
    set((state) => ({
      loading: { ...state.loading, containerPerformance: true },
      errors: { ...state.errors, containerPerformance: null },
    }));

    try {
      const response = await providerMonitoringApi.getAllContainersPerformance();
      set({
        containerPerformance: response,
        loading: (state) => ({ ...state.loading, containerPerformance: false }),
      });
    } catch (error) {
      set((state) => ({
        loading: { ...state.loading, containerPerformance: false },
        errors: {
          ...state.errors,
          containerPerformance: error instanceof Error ? error.message : 'Failed to load container performance',
        },
      }));
    }
  },

  loadTimeSeriesMetrics: async (params: TimeSeriesMetricsParams) => {
    const cacheKey = `${params.provider_id}-${params.metric_name}-${params.time_range}-${params.interval}`;

    set((state) => ({
      loading: { ...state.loading, timeSeries: true },
      errors: { ...state.errors, timeSeries: null },
    }));

    try {
      const response = await providerMonitoringApi.getTimeSeriesMetrics(params);

      set((state) => {
        const newCache = new Map(state.timeSeriesCache);
        newCache.set(cacheKey, response);
        return {
          timeSeriesCache: newCache,
          loading: { ...state.loading, timeSeries: false },
        };
      });
    } catch (error) {
      set((state) => ({
        loading: { ...state.loading, timeSeries: false },
        errors: {
          ...state.errors,
          timeSeries: error instanceof Error ? error.message : 'Failed to load time series metrics',
        },
      }));
    }
  },

  loadRealtimeStats: async () => {
    set((state) => ({
      loading: { ...state.loading, realtimeStats: true },
      errors: { ...state.errors, realtimeStats: null },
    }));

    try {
      const response = await providerMonitoringApi.getRealtimeStats();
      set({
        realtimeStats: response,
        loading: (state) => ({ ...state.loading, realtimeStats: false }),
      });
    } catch (error) {
      set((state) => ({
        loading: { ...state.loading, realtimeStats: false },
        errors: {
          ...state.errors,
          realtimeStats: error instanceof Error ? error.message : 'Failed to load realtime stats',
        },
      }));
    }
  },

  loadResourceSummary: async () => {
    set((state) => ({
      loading: { ...state.loading, resourceSummary: true },
      errors: { ...state.errors, resourceSummary: null },
    }));

    try {
      const response = await providerMonitoringApi.getResourceSummary();
      set({
        resourceSummary: response,
        loading: (state) => ({ ...state.loading, resourceSummary: false }),
      });
    } catch (error) {
      set((state) => ({
        loading: { ...state.loading, resourceSummary: false },
        errors: {
          ...state.errors,
          resourceSummary: error instanceof Error ? error.message : 'Failed to load resource summary',
        },
      }));
    }
  },

  selectProvider: (providerId: string | null) => {
    set({ selectedProviderId: providerId });
    if (providerId) {
      get().loadProviderDetails(providerId);
    } else {
      set({ selectedProviderDetails: null });
    }
  },

  setProviderFilters: (filters: ProviderFilters) => {
    set({ providerFilters: filters });
  },

  setContainerFilters: (filters: ContainerFilters) => {
    set({ containerFilters: filters });
  },

  startAutoRefresh: (intervalMs: number) => {
    const { stopAutoRefresh, refreshAll } = get();

    // Stop any existing interval
    stopAutoRefresh();

    // Start new interval
    const interval = window.setInterval(() => {
      refreshAll();
    }, intervalMs);

    set({ autoRefreshInterval: interval });
  },

  stopAutoRefresh: () => {
    const { autoRefreshInterval } = get();
    if (autoRefreshInterval !== null) {
      window.clearInterval(autoRefreshInterval);
      set({ autoRefreshInterval: null });
    }
  },

  refreshAll: async () => {
    const {
      loadDashboard,
      loadHealthOverview,
      loadRealtimeStats,
      selectedProviderId,
      loadProviderDetails,
    } = get();

    // Load all data in parallel
    const promises = [
      loadDashboard(),
      loadHealthOverview(),
      loadRealtimeStats(),
    ];

    if (selectedProviderId) {
      promises.push(loadProviderDetails(selectedProviderId));
    }

    await Promise.all(promises);
  },

  clearErrors: () => {
    set({
      errors: {
        dashboard: null,
        providerDetails: null,
        healthOverview: null,
        containerPerformance: null,
        timeSeries: null,
        realtimeStats: null,
        resourceSummary: null,
      },
    });
  },

  clearCache: () => {
    set({
      timeSeriesCache: new Map(),
    });
  },
}));

// Helper function to get filtered providers
export const getFilteredProviders = (
  providers: Provider[],
  filters: ProviderFilters
): Provider[] => {
  return providers.filter((provider) => {
    if (filters.status && filters.status.length > 0) {
      if (!filters.status.includes(provider.status)) return false;
    }
    if (filters.minHealthScore !== undefined) {
      if (provider.health_score < filters.minHealthScore) return false;
    }
    if (filters.hasAlerts === true) {
      if (provider.alerts.length === 0) return false;
    }
    if (filters.capabilities && filters.capabilities.length > 0) {
      const hasAllCapabilities = filters.capabilities.every((cap) => {
        return provider.capabilities[cap as keyof typeof provider.capabilities] === true;
      });
      if (!hasAllCapabilities) return false;
    }
    return true;
  });
};

// Helper function to get filtered containers
export const getFilteredContainers = (
  containers: ContainerPerformance[],
  filters: ContainerFilters
): ContainerPerformance[] => {
  return containers.filter((container) => {
    if (filters.provider_id) {
      if (container.provider_id !== filters.provider_id) return false;
    }
    if (filters.container_type && filters.container_type.length > 0) {
      if (!filters.container_type.includes(container.container_type)) return false;
    }
    if (filters.minPerformanceScore !== undefined) {
      if (container.performance_score < filters.minPerformanceScore) return false;
    }
    return true;
  });
};
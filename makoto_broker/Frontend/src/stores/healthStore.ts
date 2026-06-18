import { create } from 'zustand';
import { subscribeWithSelector } from 'zustand/middleware';
import { healthApi } from '../services/api';
import type {
  HealthStore,
  HealthStatus,
  DatabaseHealthData,
  HealthSummary,
  LoadingState,
} from '../types';

const initialLoadingState: LoadingState = {
  isLoading: false,
  error: null,
  lastUpdated: null,
};

export const useHealthStore = create<HealthStore>()(
  subscribeWithSelector((set, get) => ({
    // State
    healthStatus: null,
    databaseHealth: null,
    healthSummary: null,
    healthHistory: [],
    loading: initialLoadingState,

    // Actions
    fetchHealthStatus: async () => {
      set((state) => ({
        loading: { ...state.loading, isLoading: true, error: null },
      }));

      try {
        const data = await healthApi.checkHealth();
        set((state) => ({
          healthStatus: data,
          loading: {
            ...state.loading,
            isLoading: false,
            lastUpdated: new Date().toISOString(),
          },
        }));
      } catch (error) {
        set((state) => ({
          loading: {
            ...state.loading,
            isLoading: false,
            error: error instanceof Error ? error.message : 'Unknown error',
          },
        }));
      }
    },

    fetchDatabaseHealth: async () => {
      set((state) => ({
        loading: { ...state.loading, isLoading: true, error: null },
      }));

      try {
        const data = await healthApi.checkDatabaseHealth();
        set((state) => ({
          databaseHealth: data,
          loading: {
            ...state.loading,
            isLoading: false,
            lastUpdated: new Date().toISOString(),
          },
        }));
      } catch (error) {
        set((state) => ({
          loading: {
            ...state.loading,
            isLoading: false,
            error: error instanceof Error ? error.message : 'Unknown error',
          },
        }));
      }
    },

    fetchHealthSummary: async () => {
      set((state) => ({
        loading: { ...state.loading, isLoading: true, error: null },
      }));

      try {
        const data = await healthApi.getHealthSummary();
        set((state) => ({
          healthSummary: data,
          loading: {
            ...state.loading,
            isLoading: false,
            lastUpdated: new Date().toISOString(),
          },
        }));
      } catch (error) {
        set((state) => ({
          loading: {
            ...state.loading,
            isLoading: false,
            error: error instanceof Error ? error.message : 'Unknown error',
          },
        }));
      }
    },

    fetchHealthHistory: async () => {
      set((state) => ({
        loading: { ...state.loading, isLoading: true, error: null },
      }));

      try {
        const data = await healthApi.getHealthHistory();
        set((state) => ({
          healthHistory: data,
          loading: {
            ...state.loading,
            isLoading: false,
            lastUpdated: new Date().toISOString(),
          },
        }));
      } catch (error) {
        set((state) => ({
          loading: {
            ...state.loading,
            isLoading: false,
            error: error instanceof Error ? error.message : 'Unknown error',
          },
        }));
      }
    },

    refreshAll: async () => {
      const { fetchHealthStatus, fetchDatabaseHealth, fetchHealthSummary, fetchHealthHistory } = get();
      
      set((state) => ({
        loading: { ...state.loading, isLoading: true, error: null },
      }));

      try {
        await Promise.all([
          fetchHealthStatus(),
          fetchDatabaseHealth(),
          fetchHealthSummary(),
          fetchHealthHistory(),
        ]);
      } catch (error) {
        set((state) => ({
          loading: {
            ...state.loading,
            isLoading: false,
            error: error instanceof Error ? error.message : 'Failed to refresh data',
          },
        }));
      }
    },

    clearError: () => {
      set((state) => ({
        loading: { ...state.loading, error: null },
      }));
    },
  }))
);

// Auto-refresh functionality
let refreshInterval: NodeJS.Timeout | null = null;

export const startAutoRefresh = (intervalMs: number = 30000) => {
  if (refreshInterval) {
    clearInterval(refreshInterval);
  }

  refreshInterval = setInterval(() => {
    const { refreshAll } = useHealthStore.getState();
    refreshAll();
  }, intervalMs);
};

export const stopAutoRefresh = () => {
  if (refreshInterval) {
    clearInterval(refreshInterval);
    refreshInterval = null;
  }
};

// Selectors for computed values
export const selectHealthStatus = (state: HealthStore) => state.healthStatus;
export const selectDatabaseHealth = (state: HealthStore) => state.databaseHealth;
export const selectHealthSummary = (state: HealthStore) => state.healthSummary;
export const selectHealthHistory = (state: HealthStore) => state.healthHistory;
export const selectLoading = (state: HealthStore) => state.loading;
export const selectIsLoading = (state: HealthStore) => state.loading.isLoading;
export const selectError = (state: HealthStore) => state.loading.error;
export const selectLastUpdated = (state: HealthStore) => state.loading.lastUpdated;

// Computed selectors
export const selectOverallHealth = (state: HealthStore) => {
  if (!state.databaseHealth) return null;
  return state.databaseHealth.overall_healthy;
};

export const selectServicesCount = (state: HealthStore) => {
  if (!state.databaseHealth) return 0;
  return Object.keys(state.databaseHealth.services).length;
};

export const selectHealthyServicesCount = (state: HealthStore) => {
  if (!state.databaseHealth) return 0;
  return Object.values(state.databaseHealth.services).filter(
    (service) => service.healthy
  ).length;
};

export const selectUnhealthyServicesCount = (state: HealthStore) => {
  if (!state.databaseHealth) return 0;
  return Object.values(state.databaseHealth.services).filter(
    (service) => !service.healthy
  ).length;
}; 
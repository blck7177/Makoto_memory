import { create } from 'zustand';
import { persist } from 'zustand/middleware';
import type { ObjectServiceInfo, ObjectServiceStore, LoadingState, RegisteredObjectService } from '../types';
import { brokerApi } from '../services/api';

const initialLoadingState: LoadingState = {
  isLoading: false,
  error: null,
  lastUpdated: null,
};

export const useObjectServiceStore = create<ObjectServiceStore>()(
  persist(
    (set, get) => ({
      // State
      objectServices: [],
      activeObjectServiceId: null,
      loading: initialLoadingState,

      // Actions
      loadInitialObjectServices: async () => {
        set({ loading: { isLoading: true, error: null, lastUpdated: null } });
        try {
          const registeredServices = await brokerApi.getObjectServices();
          const services: ObjectServiceInfo[] = registeredServices.map(s => ({
            id: s.object_service_id,
            name: s.service_name || 'Unnamed Object Service',
            port: s.port,
            url: `http://${s.internal_ip}:${s.port}`,
            status: 'checking',
            lastChecked: new Date().toISOString(),
            description: s.service_description || '',
            storageType: s.storage_type || 'minio',
            minioEndpoint: s.minio_endpoint || undefined,
            capabilities: s.capabilities || undefined,
          }));

          set({ objectServices: services });

          // If there's no active service, set the first one as active
          if (!get().activeObjectServiceId && services.length > 0) {
            set({ activeObjectServiceId: services[0].id });
          }

          // Check status of all loaded services
          get().checkAllObjectServices();
        } catch (error) {
          set({
            loading: {
              isLoading: false,
              error: error instanceof Error ? error.message : 'Failed to load object services',
              lastUpdated: null
            },
          });
        }
      },

      updateObjectService: (id, updates) => {
        set((state) => ({
          objectServices: state.objectServices.map(s => 
            s.id === id ? { ...s, ...updates } : s
          ),
        }));
      },

      setActiveObjectService: (id) => {
        set({ activeObjectServiceId: id });
      },

      checkObjectServiceStatus: async (id) => {
        const service = get().objectServices.find(s => s.id === id);
        if (!service) return;

        get().updateObjectService(id, { status: 'checking' });

        try {
          // Get object service stats from broker
          const response = await brokerApi.getObjectServiceReports(id);
          
          // If we have recent reports, the service is connected
          if (response && response.reports && response.reports.length > 0) {
            const latestReport = response.reports[0];
            get().updateObjectService(id, {
              status: 'connected',
              lastChecked: new Date().toISOString(),
              statsSummary: {
                total_objects: latestReport.total_objects,
                total_users: latestReport.total_users,
                total_conversations: latestReport.total_conversations,
                total_size_bytes: latestReport.total_size_bytes,
                storage_stats: latestReport.storage_stats,
              },
            });
          } else {
            // No recent reports means disconnected
            get().updateObjectService(id, {
              status: 'disconnected',
              lastChecked: new Date().toISOString(),
            });
          }
        } catch (error) {
          get().updateObjectService(id, {
            status: 'disconnected',
            lastChecked: new Date().toISOString(),
          });
        }
      },

      checkAllObjectServices: async () => {
        set((state) => ({
          loading: { ...state.loading, isLoading: true },
        }));

        const services = get().objectServices;
        await Promise.all(services.map(s => get().checkObjectServiceStatus(s.id)));

        set((state) => ({
          loading: { 
            ...state.loading, 
            isLoading: false,
            lastUpdated: new Date().toISOString(),
          },
        }));
      },
    }),
    {
      name: 'object-service-storage',
      partialize: (state) => ({
        activeObjectServiceId: state.activeObjectServiceId,
      }),
    }
  )
);
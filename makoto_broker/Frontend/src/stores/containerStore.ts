import { create } from 'zustand';
import { persist } from 'zustand/middleware';
import type { ContainerInfo, ContainerStore, LoadingState, RegisteredContainer } from '../types';
import { brokerApi, containerApi } from '../services/api';

const initialLoadingState: LoadingState = {
  isLoading: false,
  error: null,
  lastUpdated: null,
};

export const useContainerStore = create<ContainerStore>()(
  persist(
    (set, get) => ({
      // State
      containers: [],
      activeContainerId: null,
      loading: initialLoadingState,
      users: [],
      selectedUserId: null,

      // Actions
      loadInitialContainers: async () => {
        set({ loading: { isLoading: true, error: null, lastUpdated: null } });
        try {
          const registeredContainers = await brokerApi.getContainers();
          const containers: ContainerInfo[] = registeredContainers.map(c => ({
            id: c.container_id,
            name: c.container_name || 'Unnamed Container',
            port: c.port,
            url: `http://${c.internal_ip}:${c.port}`,
            status: 'checking',
            lastChecked: new Date().toISOString(),
            description: c.container_description || '',
            ecs_id: c.ecs_id || 'N/A',
            isDefault: false, // This concept is removed
          }));

          set({ containers });

          // If there's no active container, set the first one as active.
          if (!get().activeContainerId && containers.length > 0) {
            set({ activeContainerId: containers[0].id });
          }

          // Check status of all loaded containers
          get().checkAllContainers();
        } catch (error) {
          set({
            loading: {
              isLoading: false,
              error: error instanceof Error ? error.message : 'Failed to load containers',
              lastUpdated: null
            },
          });
        }
      },

      updateContainer: (id, updates) => {
        set((state) => ({
          containers: state.containers.map(c => 
            c.id === id ? { ...c, ...updates } : c
          ),
        }));
      },

      setActiveContainer: (id) => {
        set({ activeContainerId: id });
      },

      checkContainerStatus: async (id) => {
        const container = get().containers.find(c => c.id === id);
        if (!container) return;

        get().updateContainer(id, { status: 'checking' });

        try {
          // Fetch all details in parallel
          const [health, dbHealth, statsSummary] = await Promise.all([
            containerApi.checkHealth(id),
            containerApi.checkDatabaseHealth(id),
            containerApi.getUserStatisticsSummary(id)
          ]);

          get().updateContainer(id, {
            status: 'connected',
            lastChecked: new Date().toISOString(),
            healthData: dbHealth,
            statsSummary: statsSummary,
          });
        } catch (error) {
          get().updateContainer(id, {
            status: 'disconnected',
            lastChecked: new Date().toISOString(),
          });
        }
      },

      checkAllContainers: async () => {
        set((state) => ({
          loading: { ...state.loading, isLoading: true },
        }));

        const { containers } = get();
        const checkPromises = containers.map(container =>
          get().checkContainerStatus(container.id)
        );

        try {
          await Promise.all(checkPromises);
          set((state) => ({
            loading: {
              ...state.loading,
              isLoading: false,
              error: null,
              lastUpdated: new Date().toISOString(),
            },
          }));
        } catch (error) {
          set((state) => ({
            loading: {
              ...state.loading,
              isLoading: false,
              error: error instanceof Error ? error.message : 'Failed to check containers',
            },
          }));
        }
      },

      loadContainers: () => {
        // This is handled by the persist middleware
      },

      saveContainers: () => {
        // This is handled by the persist middleware
      },

      loadContainerUsers: async (containerId: string) => {
        try {
          const response = await containerApi.getContainerUsers(containerId);
          const users = response.users || [];
          
          set({ 
            users,
            // Auto-select first user if none selected
            selectedUserId: users.length > 0 ? users[0] : null
          });
          
          console.log(`Loaded ${users.length} users for container ${containerId}`);
        } catch (error) {
          console.error('Failed to load container users:', error);
          set({ users: [], selectedUserId: null });
        }
      },

      setSelectedUser: (userId: string) => {
        set({ selectedUserId: userId });
      },

      /**
       * Get filtered users based on filter type
       * @param filterType - 'all' | 'non-agent' | 'agent-only'
       * 'all': return all users
       * 'non-agent': filter out users ending with '_agent'
       * 'agent-only': only return users ending with '_agent'
       */
      getFilteredUsers: (filterType: 'all' | 'non-agent' | 'agent-only' = 'all'): string[] => {
        const { users } = get();
        
        switch (filterType) {
          case 'non-agent':
            // Filter out users ending with '_agent'
            return users.filter(userId => !userId.endsWith('_agent'));
          
          case 'agent-only':
            // Only return users ending with '_agent'
            return users.filter(userId => userId.endsWith('_agent'));
          
          case 'all':
          default:
            return users;
        }
      },
    }),
    {
      name: 'memory-container-store',
      partialize: (state) => ({
        // Only persist the active container ID
        activeContainerId: state.activeContainerId,
      }),
    }
  )
); 
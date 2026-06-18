import React, { useState, useEffect } from 'react';
import { BrowserRouter as Router, Routes, Route } from 'react-router-dom';
import { Activity, Database, Settings, Menu, X, RefreshCw, Server, BarChart3, Network, FileText, Search, Users, GitBranch, MessageSquare, Workflow, Key, ChevronDown, ChevronRight, Cloud, HardDrive, Upload, Package, Brain, LogOut, TrendingUp, Coins, Code, Radio, Star, Zap, Monitor, Gauge, Grid } from 'lucide-react';
import { HealthDashboard } from './components/HealthDashboard';
import { ContainerDashboard } from './components/ContainerDashboard';
import { ProviderMonitoringDashboard } from './components/provider-monitoring/ProviderMonitoringDashboard';
import { ProviderDetailView } from './components/provider-monitoring/ProviderDetailView';
import { MemoryContainerSelector } from './components/MemoryContainerSelector';
import { DatabaseDashboard } from './components/DatabaseDashboard';
import { TaskMonitoringDashboard } from './components/TaskMonitoringDashboard';
import { MemoryGraphDashboard } from './components/MemoryGraphDashboard';
import { LogsDashboard } from './components/LogsDashboard';
import { UserManagement } from './components/UserManagement';
import { ContainerUserMappings } from './components/ContainerUserMappings';
import SystemArchitectureVisualization from './components/SystemArchitectureVisualization';
import { MakotoGraphStructure } from './components/MakotoGraphStructure';
import { InviteCodeManager } from './components/InviteCodeManager';
import { ObjectServiceDashboard } from './components/ObjectServiceDashboard';
import { ObjectStorageStats } from './components/ObjectStorageStats';
import { ObjectServiceSelector } from './components/ObjectServiceSelector';
import { TrafficMonitorDashboard } from './components/TrafficMonitorDashboard';
import { TokenUsageEnhanced } from './components/TokenUsageEnhanced';
import { EndpointsExplorer } from './components/EndpointsExplorer';
import RedisMonitor from './components/RedisMonitor';
import SearchTest from './components/SearchTest';
import BroadcastDashboard from './components/BroadcastDashboard';
import { FeedbackDashboard } from './components/FeedbackDashboard';
import { FeedbackStats } from './components/FeedbackStats';
import { RunwayPrediction } from './components/RunwayPrediction';
import { ComponentShowcase } from './components/ComponentShowcase';
import { useContainerStore } from './stores/containerStore';
import { useAdminAuthStore } from './stores/adminAuthStore';
import { cn } from './utils/helpers';
import { AdminLogin } from './components/AdminLogin';
import { ProtectedRoute } from './components/ProtectedRoute';
import { NavigationProvider } from './contexts/NavigationContext';

// Task Monitoring wrapper component to handle active container
const TaskMonitoringWrapper: React.FC = () => {
  const { activeContainerId } = useContainerStore();
  
  if (!activeContainerId) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="text-center">
          <BarChart3 className="w-12 h-12 text-gray-400 mx-auto mb-4" />
          <h3 className="text-lg font-medium text-gray-900 mb-2">No Active Container</h3>
          <p className="text-gray-500 mb-4">
            Please connect to a container to view task monitoring
          </p>
          <p className="text-sm text-gray-400">
            Go to Containers tab to select an active container
          </p>
        </div>
      </div>
    );
  }
  
  return <TaskMonitoringDashboard />;
};

// Define navigation item type
type NavigationItem = {
  key: string;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
  component: React.ComponentType;
};

type NavigationSection = {
  key: string;
  label: string;
  items: NavigationItem[];
};

// Hierarchical navigation structure
const navigationSections: NavigationSection[] = [
  {
    key: 'design-system',
    label: 'Design System',
    items: [
      {
        key: 'component-showcase',
        label: 'Component Showcase',
        icon: Zap,
        component: ComponentShowcase,
      },
    ],
  },
  {
    key: 'system-overview',
    label: 'System Overview',
    items: [
      {
        key: 'system-architecture',
        label: 'System Overview',
        icon: GitBranch,
        component: SystemArchitectureVisualization,
      },
      {
        key: 'traffic-monitor',
        label: 'Traffic Monitor',
        icon: TrendingUp,
        component: TrafficMonitorDashboard,
      },
      {
        key: 'token-usage',
        label: 'Token Analytics',
        icon: Coins,
        component: TokenUsageEnhanced,
      },
      {
        key: 'api-explorer',
        label: 'API Explorer',
        icon: Code,
        component: EndpointsExplorer,
      },
    ],
  },
  {
    key: 'container-management',
    label: 'Container Management',
    items: [
      {
        key: 'containers-instances',
        label: 'Container Instances',
        icon: Server,
        component: ContainerDashboard,
      },
      {
        key: 'container-mappings',
        label: 'User Mappings',
        icon: Users,
        component: ContainerUserMappings,
      },
    ],
  },
  {
    key: 'provider-monitoring',
    label: 'Provider Monitoring',
    items: [
      {
        key: 'provider-dashboard',
        label: 'Provider Dashboard',
        icon: Monitor,
        component: ProviderMonitoringDashboard,
      },
      {
        key: 'provider-details',
        label: 'Provider Details',
        icon: Gauge,
        component: ProviderDetailView,
      },
    ],
  },
  {
    key: 'user-management',
    label: 'User Management',
    items: [
      {
        key: 'user-registry',
        label: 'User Registry',
        icon: Users,
        component: UserManagement,
      },
      {
        key: 'invite-codes',
        label: 'Invite Codes',
        icon: Key,
        component: InviteCodeManager,
      },
      {
        key: 'broadcast-management',
        label: 'Broadcast Management',
        icon: Radio,
        component: BroadcastDashboard,
      },
      {
        key: 'feedback-dashboard',
        label: 'Feedback Management',
        icon: MessageSquare,
        component: FeedbackDashboard,
      },
    ],
  },
  {
    key: 'memory-database',
    label: 'Memory Database',
    items: [
      {
        key: 'memory-container-selector',
        label: 'Memory Container',
        icon: Database,
        component: MemoryContainerSelector,
      },
      {
        key: 'tasks',
        label: 'Task Monitoring',
        icon: BarChart3,
        component: TaskMonitoringWrapper,
      },
      {
        key: 'database',
        label: 'Database Status',
        icon: Database,
        component: DatabaseDashboard,
      },
      {
        key: 'memory-graph',
        label: 'Memory Graph',
        icon: Network,
        component: MemoryGraphDashboard,
      },
      {
        key: 'logs',
        label: 'Memory Viz',
        icon: FileText,
        component: LogsDashboard,
      },
      {
        key: 'search-test',
        label: 'Search Test',
        icon: Search,
        component: SearchTest,
      },
    ],
  },
  {
    key: 'agent-services',
    label: 'Agent Services',
    items: [
      {
        key: 'graph-structure',
        label: 'Graph Structure',
        icon: Workflow,
        component: MakotoGraphStructure,
      },
      {
        key: 'redis-monitor',
        label: 'Redis Monitor',
        icon: Database,
        component: RedisMonitor,
      },
    ],
  },
  {
    key: 'object-storage',
    label: 'Object Storage',
    items: [
      {
        key: 'object-selector',
        label: 'Service Selector',
        icon: Package,
        component: ObjectServiceSelector,
      },
      {
        key: 'object-dashboard',
        label: 'Storage Dashboard',
        icon: Cloud,
        component: ObjectServiceDashboard,
      },
      {
        key: 'object-stats',
        label: 'Storage Statistics',
        icon: BarChart3,
        component: ObjectStorageStats,
      },
    ],
  },
  {
    key: 'runway-prediction',
    label: 'Runway Prediction',
    items: [
      {
        key: 'runway-models',
        label: 'Prediction Models',
        icon: Zap,
        component: RunwayPrediction,
      },
    ],
  },
];

// Standalone settings item (not in a collapsible section)
const settingsItem: NavigationItem = {
  key: 'settings',
  label: 'Settings',
  icon: Settings,
  component: () => <div className="p-6">Settings - Coming Soon</div>,
};

function Dashboard() {
  const [activeTab, setActiveTab] = useState('system-architecture');
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [connectionStatus, setConnectionStatus] = useState<'connected' | 'disconnected' | 'checking'>('checking');
  const { adminId, logout } = useAdminAuthStore();
  
  // Initialize collapsed state - all sections collapsed by default
  const [collapsedSections, setCollapsedSections] = useState<Record<string, boolean>>(() => {
    const saved = localStorage.getItem('sidebarCollapsedSections');
    if (saved) {
      try {
        return JSON.parse(saved);
      } catch {
        // Default to all collapsed
        const defaultState: Record<string, boolean> = {};
        navigationSections.forEach(section => {
          defaultState[section.key] = true;
        });
        return defaultState;
      }
    }
    // Default to all collapsed
    const defaultState: Record<string, boolean> = {};
    navigationSections.forEach(section => {
      defaultState[section.key] = true;
    });
    return defaultState;
  });

  // Find active item across all sections
  let activeItem: NavigationItem | undefined;
  for (const section of navigationSections) {
    const item = section.items.find(item => item.key === activeTab);
    if (item) {
      activeItem = item;
      break;
    }
  }
  // Check settings separately
  if (!activeItem && activeTab === 'settings') {
    activeItem = settingsItem;
  }
  
  const ActiveComponent = activeItem?.component || (() => <div>Component not found</div>);

  // Toggle section collapse state - accordion behavior
  const toggleSection = (sectionKey: string) => {
    setCollapsedSections(prev => {
      const newState: Record<string, boolean> = {};
      // Collapse all sections first
      navigationSections.forEach(section => {
        newState[section.key] = true;
      });
      // Toggle the clicked section
      newState[sectionKey] = !prev[sectionKey];
      localStorage.setItem('sidebarCollapsedSections', JSON.stringify(newState));
      return newState;
    });
  };

  // Check API connection on mount
  useEffect(() => {
    const checkConnection = async () => {
      try {
        const response = await fetch('http://localhost:8080/health');
        setConnectionStatus(response.ok ? 'connected' : 'disconnected');
      } catch (error) {
        setConnectionStatus('disconnected');
      }
    };

    checkConnection();
    const interval = setInterval(checkConnection, 30000); // Check every 30s
    return () => clearInterval(interval);
  }, []);

  return (
    <NavigationProvider activeTab={activeTab} setActiveTab={setActiveTab}>
      <div className="min-h-screen bg-gray-50">
        {/* Sidebar */}
        <div className={cn(
        "fixed inset-y-0 left-0 z-50 w-64 bg-white shadow-lg transform transition-transform duration-200 ease-in-out",
        sidebarOpen ? "translate-x-0" : "-translate-x-full lg:translate-x-0"
      )}>
        <div className="flex flex-col h-full">
          {/* Header */}
          <div className="flex items-center justify-between p-4 border-b border-gray-200">
            <div className="flex items-center space-x-3">
              <div className="w-8 h-8 bg-gradient-to-br from-primary-500 to-primary-600 rounded-lg flex items-center justify-center">
                <Activity className="w-5 h-5 text-white" />
              </div>
              <div>
                <h1 className="text-lg font-semibold text-gray-900">Makoto Admin</h1>
                <p className="text-sm text-gray-500">
                  API {connectionStatus === 'connected' ? 'Online' :
                   connectionStatus === 'disconnected' ? 'Offline' : 'Checking...'}
                </p>
              </div>
            </div>
            <button
              onClick={() => setSidebarOpen(false)}
              className="p-1 rounded-md hover:bg-gray-100 lg:hidden"
            >
              <X className="w-5 h-5" />
            </button>
          </div>


          {/* Navigation */}
          <nav className="flex-1 p-4 space-y-2 overflow-y-auto scrollbar-hide">
            {/* Render all navigation sections */}
            {navigationSections.map((section) => {
              const isCollapsed = collapsedSections[section.key];
              
              return (
                <div key={section.key} className="mb-4">
                  {/* Section Header with Collapse Toggle */}
                  <button
                    onClick={() => toggleSection(section.key)}
                    className="w-full flex items-center justify-between text-xs font-semibold text-gray-500 uppercase tracking-wider mb-2 px-3 hover:text-gray-700 transition-colors"
                  >
                    <span>{section.label}</span>
                    {isCollapsed ? (
                      <ChevronRight className="w-4 h-4" />
                    ) : (
                      <ChevronDown className="w-4 h-4" />
                    )}
                  </button>
                  
                  {/* Section Items (with collapse animation) */}
                  <div
                    className={cn(
                      "space-y-1 transition-all duration-200 ease-in-out overflow-hidden",
                      isCollapsed ? "max-h-0" : "max-h-[1000px]"
                    )}
                  >
                    {section.items.map((item) => {
                      const Icon = item.icon;
                      return (
                        <button
                          key={item.key}
                          onClick={() => setActiveTab(item.key)}
                          className={cn(
                            "w-full flex items-center space-x-3 px-3 py-2 rounded-lg text-left transition-colors",
                            activeTab === item.key
                              ? "bg-primary-50 text-primary-700 border border-primary-200"
                              : "text-gray-700 hover:bg-gray-50 hover:text-gray-900"
                          )}
                        >
                          <Icon className="w-5 h-5" />
                          <span className="font-medium">{item.label}</span>
                        </button>
                      );
                    })}
                  </div>
                </div>
              );
            })}

            {/* Settings Section (always visible) */}
            <div className="border-t border-gray-200 pt-4">
              <button
                onClick={() => setActiveTab(settingsItem.key)}
                className={cn(
                  "w-full flex items-center space-x-3 px-3 py-2 rounded-lg text-left transition-colors",
                  activeTab === settingsItem.key
                    ? "bg-primary-50 text-primary-700 border border-primary-200"
                    : "text-gray-700 hover:bg-gray-50 hover:text-gray-900"
                )}
              >
                <settingsItem.icon className="w-5 h-5" />
                <span className="font-medium">{settingsItem.label}</span>
              </button>
            </div>
          </nav>

          {/* Footer */}
          <div className="p-4 border-t border-gray-200">
            <div className="space-y-3">
              <div className="text-xs text-gray-500">
                <p>Memory Management</p>
                <p>Container v1.0.0</p>
              </div>
              <div className="border-t pt-3">
                <div className="flex items-center justify-between">
                  <div className="text-xs text-gray-600">
                    <p className="font-medium">Admin: {adminId}</p>
                  </div>
                  <button
                    onClick={logout}
                    className="flex items-center space-x-1 text-xs text-red-600 hover:text-red-700 transition-colors"
                  >
                    <LogOut className="w-3 h-3" />
                    <span>Logout</span>
                  </button>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Main Content */}
      <div className={cn(
        "transition-all duration-200 ease-in-out h-screen",
        "lg:ml-64", // Always have margin on desktop
        sidebarOpen ? "ml-64" : "ml-0" // Mobile responsive
      )}>
        {/* Page Content - Takes full height */}
        <div className="h-full p-6 overflow-y-auto bg-gray-50">
          {/* Mobile menu toggle */}
          <button
            onClick={() => setSidebarOpen(!sidebarOpen)}
            className={cn(
              "fixed top-4 left-4 z-40 p-2 bg-white rounded-md shadow-md hover:bg-gray-100 lg:hidden",
              sidebarOpen && "hidden"
            )}
          >
            <Menu className="w-5 h-5" />
          </button>
          <ActiveComponent />
        </div>
      </div>

      {/* Mobile Sidebar Overlay */}
      {sidebarOpen && (
        <div 
          className="fixed inset-0 bg-black bg-opacity-50 z-40 lg:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}
      </div>
    </NavigationProvider>
  );
}

function App() {
  return (
    <Router>
      <Routes>
        <Route path="/login" element={<AdminLogin />} />
        <Route
          path="/*"
          element={
            <ProtectedRoute>
              <Dashboard />
            </ProtectedRoute>
          }
        />
      </Routes>
    </Router>
  );
}

export default App;

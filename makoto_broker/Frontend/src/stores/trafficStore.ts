// Traffic monitoring state management
import { create } from 'zustand';
import type { TrafficMetrics } from '../types/traffic';
import type { AnalyzedTrafficData } from '../utils/trafficAnalysis';

interface TrafficStore {
  // Raw metrics data
  rawMetrics: TrafficMetrics[];
  
  // Analyzed data
  analyzedData: AnalyzedTrafficData | null;
  
  // Loading state
  isLoading: boolean;
  error: string | null;
  
  // Time range
  timeRange: number; // hours
  
  // Last update time
  lastUpdate: Date | null;
  
  // Actions
  setRawMetrics: (metrics: TrafficMetrics[]) => void;
  setAnalyzedData: (data: AnalyzedTrafficData) => void;
  setLoading: (isLoading: boolean) => void;
  setError: (error: string | null) => void;
  setTimeRange: (hours: number) => void;
  clear: () => void;
}

export const useTrafficStore = create<TrafficStore>((set) => ({
  // Initial state
  rawMetrics: [],
  analyzedData: null,
  isLoading: false,
  error: null,
  timeRange: 24,
  lastUpdate: null,
  
  // Actions
  setRawMetrics: (metrics) => set({ 
    rawMetrics: metrics,
    lastUpdate: new Date()
  }),
  
  setAnalyzedData: (data) => set({ 
    analyzedData: data 
  }),
  
  setLoading: (isLoading) => set({ 
    isLoading 
  }),
  
  setError: (error) => set({ 
    error 
  }),
  
  setTimeRange: (hours) => set({ 
    timeRange: hours 
  }),
  
  clear: () => set({ 
    rawMetrics: [],
    analyzedData: null,
    error: null,
    lastUpdate: null
  }),
}));
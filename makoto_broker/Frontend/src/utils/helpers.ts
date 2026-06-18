// Timezone-aware utilities for handling UTC timestamps from backend
export const convertUTCToLocal = (utcTimestamp: string | Date | number): Date => {
  if (utcTimestamp instanceof Date) {
    return utcTimestamp;
  }
  
  // Handle Unix timestamps (numbers)
  if (typeof utcTimestamp === 'number') {
    // Unix timestamps from Python/Celery are typically in seconds with decimal places
    // JavaScript Date expects milliseconds
    // If the number is less than 10000000000 (year 2286 in seconds), it's likely in seconds
    const timestamp = utcTimestamp < 10000000000 ? utcTimestamp * 1000 : utcTimestamp;
    return new Date(timestamp);
  }
  
  // Ensure we have a string
  if (typeof utcTimestamp !== 'string') {
    console.warn('Invalid timestamp type:', typeof utcTimestamp, utcTimestamp);
    return new Date();
  }
  
  // Handle string timestamps
  let timestampStr = utcTimestamp;
  
  // Check if it's already a timezone-aware timestamp
  const hasTimezone = timestampStr.includes('Z') || 
                     timestampStr.includes('+') || 
                     (timestampStr.includes('-') && timestampStr.lastIndexOf('-') > 10) || // Check for timezone minus, not date minus
                     /[+-]\d{2}:\d{2}$/.test(timestampStr);
  
  if (!hasTimezone) {
    // Backend sends UTC timestamps without timezone indicator
    // Format: "2025-07-05T10:59:48.794632"
    // We need to add 'Z' to indicate UTC
    timestampStr = timestampStr + 'Z';
  }
  
  const date = new Date(timestampStr);
  
  // Check if date is valid
  if (isNaN(date.getTime())) {
    console.warn('Invalid timestamp:', utcTimestamp);
    return new Date(); // Return current date as fallback
  }
  
  return date;
};

export const formatDateTimeLocal = (timestamp: string | Date | number): string => {
  const localDate = convertUTCToLocal(timestamp);
  return localDate.toLocaleString('en-US', {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    timeZoneName: 'short',
  });
};

export const formatTimeAgoLocal = (timestamp: string | Date | number): string => {
  const now = new Date();
  const localDate = convertUTCToLocal(timestamp);
  const diffMs = now.getTime() - localDate.getTime();
  const diffSeconds = Math.floor(diffMs / 1000);
  const diffMinutes = Math.floor(diffSeconds / 60);
  const diffHours = Math.floor(diffMinutes / 60);
  const diffDays = Math.floor(diffHours / 24);

  if (diffSeconds < 0) {
    return 'just now';
  } else if (diffSeconds < 60) {
    return `${diffSeconds}s ago`;
  } else if (diffMinutes < 60) {
    return `${diffMinutes}m ago`;
  } else if (diffHours < 24) {
    return `${diffHours}h ago`;
  } else if (diffDays < 7) {
    return `${diffDays}d ago`;
  } else {
    return formatDateTimeLocal(timestamp);
  }
};

export const getTimezoneInfo = (): { name: string; offset: string; abbreviation: string } => {
  const now = new Date();
  const timeZoneName = Intl.DateTimeFormat().resolvedOptions().timeZone;
  
  // Get timezone offset in hours
  const offsetMinutes = now.getTimezoneOffset();
  const offsetHours = Math.floor(Math.abs(offsetMinutes) / 60);
  const offsetMins = Math.abs(offsetMinutes) % 60;
  const offsetSign = offsetMinutes <= 0 ? '+' : '-';
  const offsetString = `${offsetSign}${offsetHours.toString().padStart(2, '0')}:${offsetMins.toString().padStart(2, '0')}`;
  
  // Get timezone abbreviation
  const abbreviation = now.toLocaleString('en', { timeZoneName: 'short' }).split(' ').pop() || 'LT';
  
  return {
    name: timeZoneName,
    offset: offsetString,
    abbreviation: abbreviation,
  };
};

// Time formatting utilities
export const formatDateTime = (timestamp: string | Date): string => {
  const date = new Date(timestamp);
  return date.toLocaleString('en-US', {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  });
};

export const formatTimeAgo = (timestamp: string | Date): string => {
  const now = new Date();
  const date = new Date(timestamp);
  const diffMs = now.getTime() - date.getTime();
  const diffSeconds = Math.floor(diffMs / 1000);
  const diffMinutes = Math.floor(diffSeconds / 60);
  const diffHours = Math.floor(diffMinutes / 60);
  const diffDays = Math.floor(diffHours / 24);

  if (diffSeconds < 60) {
    return `${diffSeconds}s ago`;
  } else if (diffMinutes < 60) {
    return `${diffMinutes}m ago`;
  } else if (diffHours < 24) {
    return `${diffHours}h ago`;
  } else {
    return `${diffDays}d ago`;
  }
};

export const formatDuration = (seconds: number): string => {
  if (seconds < 60) {
    return `${seconds}s`;
  } else if (seconds < 3600) {
    return `${Math.floor(seconds / 60)}m ${seconds % 60}s`;
  } else {
    const hours = Math.floor(seconds / 3600);
    const minutes = Math.floor((seconds % 3600) / 60);
    return `${hours}h ${minutes}m`;
  }
};

// Data formatting utilities
export const formatBytes = (bytes: number): string => {
  if (bytes === 0) return '0 B';
  
  const k = 1024;
  const sizes = ['B', 'KB', 'MB', 'GB', 'TB'];
  const i = Math.floor(Math.log(bytes) / Math.log(k));
  
  return `${parseFloat((bytes / Math.pow(k, i)).toFixed(2))} ${sizes[i]}`;
};

export const formatNumber = (num: number): string => {
  if (num >= 1000000) {
    return `${(num / 1000000).toFixed(1)}M`;
  } else if (num >= 1000) {
    return `${(num / 1000).toFixed(1)}K`;
  }
  return num.toString();
};

export const formatPercentage = (value: number, total: number): string => {
  if (total === 0) return '0%';
  return `${Math.round((value / total) * 100)}%`;
};

export const formatResponseTime = (ms: number): string => {
  if (ms < 1) {
    return `${Math.round(ms * 1000)}µs`;
  } else if (ms < 1000) {
    return `${Math.round(ms)}ms`;
  } else {
    return `${(ms / 1000).toFixed(2)}s`;
  }
};

// Status utilities
export const getStatusColor = (status: 'healthy' | 'unhealthy' | 'unknown'): string => {
  switch (status) {
    case 'healthy':
      return 'text-success-600';
    case 'unhealthy':
      return 'text-error-600';
    case 'unknown':
    default:
      return 'text-gray-600';
  }
};

export const getStatusBgColor = (status: 'healthy' | 'unhealthy' | 'unknown'): string => {
  switch (status) {
    case 'healthy':
      return 'bg-success-50 border-success-200';
    case 'unhealthy':
      return 'bg-error-50 border-error-200';
    case 'unknown':
    default:
      return 'bg-gray-50 border-gray-200';
  }
};

export const getResponseTimeColor = (ms: number): string => {
  if (ms < 100) {
    return 'text-success-600';
  } else if (ms < 500) {
    return 'text-warning-600';
  } else {
    return 'text-error-600';
  }
};

// URL utilities
export const buildApiUrl = (endpoint: string, baseUrl?: string): string => {
  const base = baseUrl || 'http://localhost:8080';
  return `${base.replace(/\/$/, '')}/${endpoint.replace(/^\//, '')}`;
};

// Validation utilities
export const isValidUUID = (uuid: string): boolean => {
  const uuidRegex = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;
  return uuidRegex.test(uuid);
};

export const isValidEmail = (email: string): boolean => {
  const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
  return emailRegex.test(email);
};

export const isValidTimestamp = (timestamp: string): boolean => {
  const date = new Date(timestamp);
  return !isNaN(date.getTime());
};

// Array utilities
export const groupBy = <T, K extends keyof T>(array: T[], key: K): Record<string, T[]> => {
  return array.reduce((groups, item) => {
    const value = item[key] as unknown as string;
    if (!groups[value]) {
      groups[value] = [];
    }
    groups[value].push(item);
    return groups;
  }, {} as Record<string, T[]>);
};

export const sortBy = <T>(array: T[], key: keyof T, order: 'asc' | 'desc' = 'asc'): T[] => {
  return [...array].sort((a, b) => {
    const aValue = a[key];
    const bValue = b[key];
    
    if (aValue < bValue) return order === 'asc' ? -1 : 1;
    if (aValue > bValue) return order === 'asc' ? 1 : -1;
    return 0;
  });
};

// Local storage utilities
export const setLocalStorage = (key: string, value: any): void => {
  try {
    localStorage.setItem(key, JSON.stringify(value));
  } catch (error) {
    console.error('Error saving to localStorage:', error);
  }
};

export const getLocalStorage = <T>(key: string, defaultValue: T): T => {
  try {
    const item = localStorage.getItem(key);
    return item ? JSON.parse(item) : defaultValue;
  } catch (error) {
    console.error('Error reading from localStorage:', error);
    return defaultValue;
  }
};

export const removeLocalStorage = (key: string): void => {
  try {
    localStorage.removeItem(key);
  } catch (error) {
    console.error('Error removing from localStorage:', error);
  }
};

// CSS utilities
export const cn = (...classes: (string | undefined | null | boolean)[]): string => {
  return classes.filter(Boolean).join(' ');
};

// Debounce utility
export const debounce = <T extends (...args: any[]) => void>(
  func: T,
  wait: number
): ((...args: Parameters<T>) => void) => {
  let timeout: number | undefined;
  return (...args: Parameters<T>) => {
    clearTimeout(timeout);
    timeout = window.setTimeout(() => func(...args), wait);
  };
};

// Throttle utility
export const throttle = <T extends (...args: any[]) => void>(
  func: T,
  limit: number
): ((...args: Parameters<T>) => void) => {
  let inThrottle: boolean;
  return (...args: Parameters<T>) => {
    if (!inThrottle) {
      func(...args);
      inThrottle = true;
      setTimeout(() => (inThrottle = false), limit);
    }
  };
}; 
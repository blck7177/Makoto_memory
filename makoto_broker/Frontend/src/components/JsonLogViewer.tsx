import React, { useState, useMemo } from 'react';
import { FileJson, Search, Copy, Check, ChevronDown, ChevronRight, Maximize2, Minimize2, Filter } from 'lucide-react';
import TreeView from './RedisMonitor/TreeView';
import { cn } from '../utils/helpers';

interface JsonLogViewerProps {
  data: any;
  title?: string;
  className?: string;
  maxHeight?: string;
}

export const JsonLogViewer: React.FC<JsonLogViewerProps> = ({ 
  data, 
  title = "JSON Log Data",
  className = "",
  maxHeight = "600px"
}) => {
  const [searchTerm, setSearchTerm] = useState('');
  const [isExpanded, setIsExpanded] = useState(false);
  const [copied, setCopied] = useState(false);
  const [filterPath, setFilterPath] = useState('');

  // Filter data based on search term
  const filteredData = useMemo(() => {
    if (!searchTerm && !filterPath) return data;
    
    const searchLower = searchTerm.toLowerCase();
    const pathParts = filterPath.split('.').filter(Boolean);
    
    // Navigate to the filtered path
    let currentData = data;
    if (filterPath) {
      for (const part of pathParts) {
        if (currentData && typeof currentData === 'object') {
          currentData = currentData[part];
        } else {
          currentData = undefined;
          break;
        }
      }
      if (currentData === undefined) {
        return { error: `Path not found: ${filterPath}` };
      }
    }
    
    // Apply search filter
    if (searchTerm) {
      const filterObject = (obj: any): any => {
        if (obj === null || obj === undefined) return obj;
        
        if (typeof obj === 'string') {
          return obj.toLowerCase().includes(searchLower) ? obj : undefined;
        }
        
        if (typeof obj === 'number' || typeof obj === 'boolean') {
          return obj.toString().toLowerCase().includes(searchLower) ? obj : undefined;
        }
        
        if (Array.isArray(obj)) {
          const filtered = obj.map(item => filterObject(item)).filter(item => item !== undefined);
          return filtered.length > 0 ? filtered : undefined;
        }
        
        if (typeof obj === 'object') {
          const filtered: any = {};
          let hasContent = false;
          
          for (const [key, value] of Object.entries(obj)) {
            if (key.toLowerCase().includes(searchLower)) {
              filtered[key] = value;
              hasContent = true;
            } else {
              const filteredValue = filterObject(value);
              if (filteredValue !== undefined) {
                filtered[key] = filteredValue;
                hasContent = true;
              }
            }
          }
          
          return hasContent ? filtered : undefined;
        }
        
        return undefined;
      };
      
      const result = filterObject(currentData);
      return result !== undefined ? result : { message: 'No matches found' };
    }
    
    return currentData;
  }, [data, searchTerm, filterPath]);

  const handleCopyAll = () => {
    const textToCopy = JSON.stringify(filteredData, null, 2);
    navigator.clipboard.writeText(textToCopy).then(() => {
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    });
  };

  const handleExpandToggle = () => {
    setIsExpanded(!isExpanded);
  };

  // Calculate statistics
  const stats = useMemo(() => {
    const countNodes = (obj: any): { total: number, objects: number, arrays: number, primitives: number } => {
      let counts = { total: 0, objects: 0, arrays: 0, primitives: 0 };
      
      const traverse = (current: any) => {
        counts.total++;
        
        if (current === null || current === undefined) {
          counts.primitives++;
        } else if (Array.isArray(current)) {
          counts.arrays++;
          current.forEach(item => traverse(item));
        } else if (typeof current === 'object') {
          counts.objects++;
          Object.values(current).forEach(value => traverse(value));
        } else {
          counts.primitives++;
        }
      };
      
      traverse(obj);
      return counts;
    };
    
    return countNodes(data);
  }, [data]);

  return (
    <div className={cn("bg-white rounded-lg shadow-sm border border-gray-200", className)}>
      {/* Header */}
      <div className="p-4 border-b border-gray-200 bg-gradient-to-r from-indigo-50 to-blue-50">
        <div className="flex items-center justify-between">
          <div className="flex items-center space-x-2">
            <FileJson className="w-5 h-5 text-indigo-600" />
            <h3 className="text-lg font-semibold text-gray-900">{title}</h3>
            <span className="text-sm text-gray-500">
              ({stats.total} nodes: {stats.objects} objects, {stats.arrays} arrays, {stats.primitives} primitives)
            </span>
          </div>
          
          <div className="flex items-center space-x-2">
            <button
              onClick={handleExpandToggle}
              className="p-2 rounded-lg hover:bg-white/50 transition-colors"
              title={isExpanded ? "Collapse view" : "Expand view"}
            >
              {isExpanded ? (
                <Minimize2 className="w-4 h-4 text-gray-600" />
              ) : (
                <Maximize2 className="w-4 h-4 text-gray-600" />
              )}
            </button>
            
            <button
              onClick={handleCopyAll}
              className="flex items-center space-x-1 px-3 py-1.5 bg-white rounded-lg hover:bg-gray-50 transition-colors border border-gray-200"
            >
              {copied ? (
                <>
                  <Check className="w-4 h-4 text-green-600" />
                  <span className="text-sm text-green-600">Copied!</span>
                </>
              ) : (
                <>
                  <Copy className="w-4 h-4 text-gray-600" />
                  <span className="text-sm text-gray-600">Copy All</span>
                </>
              )}
            </button>
          </div>
        </div>
        
        {/* Search and Filter Bar */}
        <div className="mt-3 flex items-center space-x-2">
          <div className="flex-1 relative">
            <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 w-4 h-4 text-gray-400" />
            <input
              type="text"
              placeholder="Search keys and values..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              className="w-full pl-10 pr-3 py-2 border border-gray-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500"
            />
          </div>
          
          <div className="relative">
            <Filter className="absolute left-3 top-1/2 transform -translate-y-1/2 w-4 h-4 text-gray-400" />
            <input
              type="text"
              placeholder="Filter path (e.g., data.logs)"
              value={filterPath}
              onChange={(e) => setFilterPath(e.target.value)}
              className="w-64 pl-10 pr-3 py-2 border border-gray-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500"
            />
          </div>
        </div>
      </div>
      
      {/* Tree View Content */}
      <div 
        className={cn(
          "p-4 overflow-auto bg-gray-50",
          isExpanded ? "max-h-none" : ""
        )}
        style={{ maxHeight: isExpanded ? 'none' : maxHeight }}
      >
        {Object.keys(filteredData).length === 0 ? (
          <div className="text-center py-8 text-gray-500">
            <FileJson className="w-12 h-12 mx-auto mb-2 opacity-50" />
            <p>No data to display</p>
          </div>
        ) : (
          <div className="font-mono text-sm">
            <TreeView keyName="root" value={filteredData} depth={0} />
          </div>
        )}
      </div>
    </div>
  );
};

export default JsonLogViewer;
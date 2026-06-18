import React, { useState } from 'react';
import { 
  X, 
  Copy, 
  Download, 
  Search, 
  ChevronLeft, 
  ChevronRight,
  ChevronDown,
  ChevronUp,
  FileText,
  Hash,
  Database,
  Calendar,
  User,
  Package,
  Clock,
  CheckCircle,
  XCircle,
  AlertCircle,
  Code
} from 'lucide-react';
import { cn, formatDateTime } from '../utils/helpers';
import type { DatabaseExtractionResponse } from '../types';

interface DataViewerProps {
  data: DatabaseExtractionResponse;
  isOpen: boolean;
  onClose: () => void;
}

interface DataTableProps {
  data: any[];
  type: string;
}

const DataTable: React.FC<DataTableProps> = ({ data, type }) => {
  const [currentPage, setCurrentPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);
  const [searchTerm, setSearchTerm] = useState('');
  const [selectedColumns, setSelectedColumns] = useState<string[]>([]);

  if (!data || data.length === 0) {
    return (
      <div className="text-center py-8">
        <FileText className="w-12 h-12 text-gray-400 mx-auto mb-4" />
        <p className="text-gray-600">No data available</p>
      </div>
    );
  }

  // Get all columns from the first data item
  const allColumns = Object.keys(data[0]);
  const displayColumns = selectedColumns.length > 0 ? selectedColumns : allColumns;

  // Filter data based on search term
  const filteredData = data.filter(item =>
    Object.values(item).some(value =>
      String(value).toLowerCase().includes(searchTerm.toLowerCase())
    )
  );

  // Pagination
  const totalPages = Math.ceil(filteredData.length / pageSize);
  const startIndex = (currentPage - 1) * pageSize;
  const endIndex = startIndex + pageSize;
  const currentData = filteredData.slice(startIndex, endIndex);

  const handleColumnToggle = (column: string) => {
    setSelectedColumns(prev => 
      prev.includes(column) 
        ? prev.filter(c => c !== column)
        : [...prev, column]
    );
  };

  const formatCellValue = (value: any, column?: string) => {
    if (value === null || value === undefined) {
      return <span className="text-gray-400">null</span>;
    }
    
    if (typeof value === 'boolean') {
      // Special formatting for the processed field
      if (column === 'processed') {
        return (
          <span className={cn(
            "inline-flex items-center px-2 py-1 rounded-full text-xs font-medium",
            value 
              ? "bg-green-100 text-green-800 border border-green-200" 
              : "bg-yellow-100 text-yellow-800 border border-yellow-200"
          )}>
            {value ? 'Processed' : 'Unprocessed'}
          </span>
        );
      }
      return value ? 'true' : 'false';
    }
    
    if (Array.isArray(value)) {
      return `[${value.length} items]`;
    }
    
    if (typeof value === 'object') {
      return JSON.stringify(value);
    }
    
    if (typeof value === 'string' && value.length > 100) {
      return value.substring(0, 100) + '...';
    }
    
    return String(value);
  };

  const getCellClassName = (column: string) => {
    const baseClasses = "px-4 py-2 text-sm";
    
    if (column === 'id') {
      return `${baseClasses} font-mono text-gray-600`;
    }
    
    if (column.includes('timestamp') || column.includes('_at')) {
      return `${baseClasses} text-gray-600`;
    }
    
    if (column.includes('user_id')) {
      return `${baseClasses} font-medium text-blue-600`;
    }
    
    if (column === 'processed') {
      return `${baseClasses} text-center`;
    }
    
    return `${baseClasses} text-gray-900`;
  };

  return (
    <div className="space-y-4">
      {/* Controls */}
      <div className="flex flex-col sm:flex-row gap-4 items-start sm:items-center justify-between">
        <div className="flex items-center space-x-2">
          <Search className="w-4 h-4 text-gray-400" />
          <input
            type="text"
            placeholder="Search data..."
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            className="px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent"
          />
        </div>
        
        <div className="flex items-center space-x-2">
          <select
            value={pageSize}
            onChange={(e) => setPageSize(Number(e.target.value))}
            className="px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent"
          >
            <option value={10}>10 per page</option>
            <option value={25}>25 per page</option>
            <option value={50}>50 per page</option>
            <option value={100}>100 per page</option>
          </select>
        </div>
      </div>

      {/* Column Selection */}
      <div className="bg-gray-50 rounded-lg p-4">
        <h4 className="text-sm font-medium text-gray-700 mb-2">Visible Columns</h4>
        <div className="flex flex-wrap gap-2">
          {allColumns.map(column => (
            <button
              key={column}
              onClick={() => handleColumnToggle(column)}
              className={cn(
                "px-3 py-1 rounded-full text-sm transition-colors",
                selectedColumns.length === 0 || selectedColumns.includes(column)
                  ? "bg-blue-100 text-blue-700"
                  : "bg-gray-200 text-gray-600 hover:bg-gray-300"
              )}
            >
              {column}
            </button>
          ))}
        </div>
      </div>

      {/* Data Table */}
      <div className="overflow-auto border border-gray-200 rounded-lg">
        <table className="w-full">
          <thead className="bg-gray-50">
            <tr>
              {displayColumns.map(column => (
                <th
                  key={column}
                  className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider"
                >
                  {column}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="bg-white divide-y divide-gray-200">
            {currentData.map((row, index) => (
              <tr key={index} className="hover:bg-gray-50">
                {displayColumns.map(column => (
                  <td key={column} className={getCellClassName(column)}>
                    {formatCellValue(row[column], column)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Pagination */}
      <div className="flex items-center justify-between">
        <div className="text-sm text-gray-600">
          Showing {startIndex + 1} to {Math.min(endIndex, filteredData.length)} of {filteredData.length} entries
          {searchTerm && ` (filtered from ${data.length} total)`}
        </div>
        
        <div className="flex items-center space-x-2">
          <button
            onClick={() => setCurrentPage(prev => Math.max(1, prev - 1))}
            disabled={currentPage === 1}
            className="p-2 rounded-lg border border-gray-300 disabled:opacity-50 disabled:cursor-not-allowed hover:bg-gray-50"
          >
            <ChevronLeft className="w-4 h-4" />
          </button>
          
          <span className="px-4 py-2 text-sm text-gray-600">
            Page {currentPage} of {totalPages}
          </span>
          
          <button
            onClick={() => setCurrentPage(prev => Math.min(totalPages, prev + 1))}
            disabled={currentPage === totalPages}
            className="p-2 rounded-lg border border-gray-300 disabled:opacity-50 disabled:cursor-not-allowed hover:bg-gray-50"
          >
            <ChevronRight className="w-4 h-4" />
          </button>
        </div>
      </div>
    </div>
  );
};

const QdrantDataViewer: React.FC<{ data: any }> = ({ data }) => {
  const [selectedCollection, setSelectedCollection] = useState<string | null>(null);

  const collections = Object.keys(data);
  const currentCollection = selectedCollection || collections[0];
  const collectionData = data[currentCollection];

  if (!collectionData) {
    return (
      <div className="text-center py-8">
        <Database className="w-12 h-12 text-gray-400 mx-auto mb-4" />
        <p className="text-gray-600">No collection data available</p>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Collection Selection */}
      {collections.length > 1 && (
        <div className="flex items-center space-x-4">
          <label className="text-sm font-medium text-gray-700">Collection:</label>
          <select
            value={currentCollection}
            onChange={(e) => setSelectedCollection(e.target.value)}
            className="px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent"
          >
            {collections.map(collection => (
              <option key={collection} value={collection}>
                {collection}
              </option>
            ))}
          </select>
        </div>
      )}

      {/* Collection Info */}
      {collectionData.collection_info && (
        <div className="bg-blue-50 rounded-lg p-4">
          <h4 className="text-sm font-medium text-blue-900 mb-2">Collection Information</h4>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-sm">
            <div>
              <span className="text-blue-700">Points:</span>
              <span className="ml-2 font-medium text-blue-900">
                {collectionData.collection_info.total_chunks || collectionData.collection_info.points_count || 0}
              </span>
            </div>
            <div>
              <span className="text-blue-700">Vector Size:</span>
              <span className="ml-2 font-medium text-blue-900">
                {collectionData.collection_info.vector_size || collectionData.collection_info.config?.params?.vector_size || 'N/A'}
              </span>
            </div>
            <div>
              <span className="text-blue-700">Distance:</span>
              <span className="ml-2 font-medium text-blue-900">
                {collectionData.collection_info.distance_metric || collectionData.collection_info.config?.params?.distance || 'N/A'}
              </span>
            </div>
          </div>
        </div>
      )}

      {/* Points Data */}
      {collectionData.points && collectionData.points.length > 0 && (
        <div className="space-y-4">
          <h4 className="text-lg font-medium text-gray-900">Points Data</h4>
          <div className="space-y-3">
            {collectionData.points.map((point: any, index: number) => (
              <div key={index} className="bg-white border border-gray-200 rounded-lg p-4">
                <div className="flex items-center space-x-2 mb-3">
                  <Hash className="w-4 h-4 text-gray-500" />
                  <span className="font-mono text-sm text-gray-900">{point.id}</span>
                </div>
                
                {point.payload && Object.keys(point.payload).length > 0 && (
                  <div className="mt-3">
                    <h5 className="text-sm font-medium text-gray-700 mb-2">Payload</h5>
                    <div className="bg-gray-50 rounded-lg p-3">
                      <pre className="text-xs text-gray-600 overflow-auto">
                        {JSON.stringify(point.payload, null, 2)}
                      </pre>
                    </div>
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};

const MongoDBDataViewer: React.FC<{ data: any }> = ({ data }) => {
  const [expandedItems, setExpandedItems] = useState<Set<string>>(new Set());
  const [searchTerm, setSearchTerm] = useState('');

  if (!data || !Array.isArray(data) || data.length === 0) {
    return (
      <div className="text-center py-8">
        <FileText className="w-12 h-12 text-gray-400 mx-auto mb-4" />
        <p className="text-gray-600">No task data available</p>
      </div>
    );
  }

  const toggleExpand = (id: string) => {
    setExpandedItems(prev => {
      const newSet = new Set(prev);
      if (newSet.has(id)) {
        newSet.delete(id);
      } else {
        newSet.add(id);
      }
      return newSet;
    });
  };

  const getStatusIcon = (status: string) => {
    switch (status) {
      case 'completed':
        return <CheckCircle className="w-4 h-4 text-green-500" />;
      case 'failed':
        return <XCircle className="w-4 h-4 text-red-500" />;
      case 'pending':
        return <Clock className="w-4 h-4 text-yellow-500" />;
      default:
        return <AlertCircle className="w-4 h-4 text-gray-500" />;
    }
  };

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'completed':
        return 'bg-green-50 text-green-700 border-green-200';
      case 'failed':
        return 'bg-red-50 text-red-700 border-red-200';
      case 'pending':
        return 'bg-yellow-50 text-yellow-700 border-yellow-200';
      default:
        return 'bg-gray-50 text-gray-700 border-gray-200';
    }
  };

  const renderJsonTree = (obj: any, depth: number = 0): React.ReactNode => {
    if (obj === null || obj === undefined) {
      return <span className="text-gray-400">null</span>;
    }

    if (typeof obj !== 'object') {
      if (typeof obj === 'string' && obj.length > 100) {
        return <span className="text-gray-700">"{obj.substring(0, 100)}..."</span>;
      }
      return <span className="text-gray-700">{JSON.stringify(obj)}</span>;
    }

    if (Array.isArray(obj)) {
      if (obj.length === 0) {
        return <span className="text-gray-400">[]</span>;
      }
      return (
        <div className="ml-4">
          {obj.map((item, index) => (
            <div key={index} className="flex items-start space-x-2">
              <span className="text-gray-500">[{index}]:</span>
              {renderJsonTree(item, depth + 1)}
            </div>
          ))}
        </div>
      );
    }

    const entries = Object.entries(obj);
    if (entries.length === 0) {
      return <span className="text-gray-400">{}</span>;
    }

    return (
      <div className="ml-4">
        {entries.map(([key, value]) => (
          <div key={key} className="flex items-start space-x-2">
            <span className="text-blue-600 font-medium">{key}:</span>
            {renderJsonTree(value, depth + 1)}
          </div>
        ))}
      </div>
    );
  };

  // Filter data based on search term
  const filteredData = data.filter(item => {
    if (!searchTerm) return true;
    const searchLower = searchTerm.toLowerCase();
    return (
      item.service?.toLowerCase().includes(searchLower) ||
      item.execution_id?.toLowerCase().includes(searchLower) ||
      item.status?.state?.toLowerCase().includes(searchLower) ||
      JSON.stringify(item).toLowerCase().includes(searchLower)
    );
  });

  return (
    <div className="space-y-4">
      {/* Search Bar */}
      <div className="relative">
        <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 w-4 h-4 text-gray-400" />
        <input
          type="text"
          placeholder="Search tasks..."
          value={searchTerm}
          onChange={(e) => setSearchTerm(e.target.value)}
          className="w-full pl-10 pr-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-amber-500 focus:border-transparent"
        />
      </div>

      {/* Task Items */}
      <div className="space-y-3">
        {filteredData.map((item, index) => {
          const itemId = item._id || `item-${index}`;
          const isExpanded = expandedItems.has(itemId);
          const status = item.status?.state || 'unknown';

          return (
            <div 
              key={itemId}
              className={cn(
                "bg-white border rounded-lg overflow-hidden transition-all",
                getStatusColor(status)
              )}
            >
              {/* Task Header */}
              <div 
                className="p-4 cursor-pointer hover:bg-opacity-50 transition-colors"
                onClick={() => toggleExpand(itemId)}
              >
                <div className="flex items-center justify-between">
                  <div className="flex items-center space-x-3">
                    {isExpanded ? <ChevronDown className="w-5 h-5" /> : <ChevronRight className="w-5 h-5" />}
                    {getStatusIcon(status)}
                    <div>
                      <div className="flex items-center space-x-2">
                        <span className="font-medium text-gray-900">{item.service || 'Unknown Service'}</span>
                        <span className="text-xs text-gray-500">#{index + 1}</span>
                      </div>
                      <div className="flex items-center space-x-4 mt-1 text-sm text-gray-600">
                        <span className="flex items-center space-x-1">
                          <Hash className="w-3 h-3" />
                          <span className="font-mono text-xs">{item.execution_id?.substring(0, 8) || 'N/A'}</span>
                        </span>
                        {item.status?.created_at && (
                          <span className="flex items-center space-x-1">
                            <Clock className="w-3 h-3" />
                            <span>{new Date(item.status.created_at).toLocaleString()}</span>
                          </span>
                        )}
                      </div>
                    </div>
                  </div>
                  <div className="flex items-center space-x-2">
                    <span className={cn(
                      "px-2 py-1 rounded-full text-xs font-medium capitalize",
                      status === 'completed' && "bg-green-100 text-green-800",
                      status === 'failed' && "bg-red-100 text-red-800",
                      status === 'pending' && "bg-yellow-100 text-yellow-800",
                      status === 'unknown' && "bg-gray-100 text-gray-800"
                    )}>
                      {status}
                    </span>
                  </div>
                </div>
              </div>

              {/* Expanded Content */}
              {isExpanded && (
                <div className="border-t bg-white p-4 space-y-4">
                  {/* Request Data */}
                  {item.request_data && (
                    <div className="space-y-2">
                      <div className="flex items-center space-x-2 text-sm font-medium text-gray-700">
                        <Package className="w-4 h-4" />
                        <span>Request Data</span>
                      </div>
                      <div className="bg-gray-50 rounded-lg p-3 font-mono text-xs">
                        {renderJsonTree(item.request_data)}
                      </div>
                    </div>
                  )}

                  {/* Status Details */}
                  {item.status && (
                    <div className="space-y-2">
                      <div className="flex items-center space-x-2 text-sm font-medium text-gray-700">
                        <Clock className="w-4 h-4" />
                        <span>Status Details</span>
                      </div>
                      <div className="bg-gray-50 rounded-lg p-3 font-mono text-xs">
                        {renderJsonTree(item.status)}
                      </div>
                    </div>
                  )}

                  {/* Results */}
                  {item.results && (
                    <div className="space-y-2">
                      <div className="flex items-center space-x-2 text-sm font-medium text-gray-700">
                        <CheckCircle className="w-4 h-4" />
                        <span>Results</span>
                      </div>
                      <div className="bg-gray-50 rounded-lg p-3 font-mono text-xs">
                        {renderJsonTree(item.results)}
                      </div>
                    </div>
                  )}

                  {/* Error */}
                  {item.error && (
                    <div className="space-y-2">
                      <div className="flex items-center space-x-2 text-sm font-medium text-red-700">
                        <XCircle className="w-4 h-4" />
                        <span>Error</span>
                      </div>
                      <div className="bg-red-50 rounded-lg p-3 font-mono text-xs text-red-800">
                        {renderJsonTree(item.error)}
                      </div>
                    </div>
                  )}

                  {/* Metadata */}
                  {item.metadata && (
                    <div className="space-y-2">
                      <div className="flex items-center space-x-2 text-sm font-medium text-gray-700">
                        <Code className="w-4 h-4" />
                        <span>Metadata</span>
                      </div>
                      <div className="bg-gray-50 rounded-lg p-3 font-mono text-xs">
                        {renderJsonTree(item.metadata)}
                      </div>
                    </div>
                  )}

                  {/* Raw JSON (fallback for any other fields) */}
                  <details className="mt-4">
                    <summary className="cursor-pointer text-sm text-gray-600 hover:text-gray-900">
                      View Raw JSON
                    </summary>
                    <pre className="mt-2 bg-gray-50 rounded-lg p-3 text-xs overflow-auto">
                      {JSON.stringify(item, null, 2)}
                    </pre>
                  </details>
                </div>
              )}
            </div>
          );
        })}
      </div>

      {/* Results Summary */}
      <div className="text-sm text-gray-600 text-center py-2">
        Showing {filteredData.length} of {data.length} tasks
      </div>
    </div>
  );
};

const VectorDataViewer: React.FC<{ data: any }> = ({ data }) => {
  const tables = Object.keys(data);
  const currentTable = tables[0]; // Use the first (and should be only) table in the data
  const tableData = data[currentTable];

  if (!tableData || !Array.isArray(tableData)) {
    return (
      <div className="text-center py-8">
        <Database className="w-12 h-12 text-gray-400 mx-auto mb-4" />
        <p className="text-gray-600">No table data available</p>
      </div>
    );
  }

  // Define table descriptions
  const tableDescriptions: Record<string, string> = {
    schemas: 'High-level experience categories with embeddings',
    topics: 'Specific topics within schemas with embeddings',
    subnodes: 'Entity nodes (person, emotion, concept, tool) with relationships',
    centroids: 'K-means cluster centroids for topics and schemas'
  };

  return (
    <div className="space-y-6">
      {/* Table Info Header */}
      <div className="bg-blue-50 rounded-lg p-4">
        <div className="flex items-center space-x-3 mb-2">
          <Database className="w-5 h-5 text-blue-600" />
          <h4 className="text-sm font-medium text-blue-900">
            {currentTable.charAt(0).toUpperCase() + currentTable.slice(1)} Table
          </h4>
          <span className="text-xs text-blue-700 bg-blue-100 px-2 py-1 rounded-full">
            {tableData.length} records
          </span>
        </div>
        {tableDescriptions[currentTable] && (
          <p className="text-sm text-blue-900">{tableDescriptions[currentTable]}</p>
        )}
      </div>

      {/* Table Data */}
      <DataTable data={tableData} type={`vector-${currentTable}`} />
    </div>
  );
};

export const DataViewer: React.FC<DataViewerProps> = ({ data, isOpen, onClose }) => {
  if (!isOpen || !data) return null;

  const recordCount = Array.isArray(data.data) 
    ? data.data.length 
    : (data.data && typeof data.data === 'object' 
        ? Object.values(data.data).reduce((acc: number, val: any) => acc + (Array.isArray(val) ? val.length : 0), 0)
        : 0);

  return (
    <div className="fixed inset-0 bg-black bg-opacity-50 z-50 flex items-center justify-center p-4">
      <div className="bg-white rounded-xl shadow-xl w-full max-w-6xl max-h-[90vh] flex flex-col">
        {/* Header */}
        <div className="flex items-center justify-between p-6 border-b border-gray-200">
          <div>
            <h2 className="text-2xl font-bold text-gray-900">
              {data.database_type.charAt(0).toUpperCase() + data.database_type.slice(1)} Database Data
            </h2>
            <p className="text-gray-600 mt-1">
              Extracted on {new Date(data.timestamp).toLocaleString()} • {recordCount} records
            </p>
          </div>
          <button
            onClick={onClose}
            className="p-2 hover:bg-gray-100 rounded-lg transition-colors"
          >
            <X className="w-6 h-6 text-gray-500" />
          </button>
        </div>

        {/* Metadata */}
        {data.metadata && (
          <div className="px-6 py-4 bg-gray-50 border-b border-gray-200">
            <div className="grid grid-cols-2 md:grid-cols-4 gap-4 text-sm">
              {data.metadata.total_records !== undefined && (
                <div>
                  <span className="text-gray-600">Total Records:</span>
                  <span className="ml-2 font-medium text-gray-900">{data.metadata.total_records}</span>
                </div>
              )}
              {data.metadata.returned_records !== undefined && (
                <div>
                  <span className="text-gray-600">Returned:</span>
                  <span className="ml-2 font-medium text-gray-900">{data.metadata.returned_records}</span>
                </div>
              )}
              {data.metadata.limit_applied && (
                <div>
                  <span className="text-gray-600">Limit:</span>
                  <span className="ml-2 font-medium text-gray-900">{data.metadata.limit_value}</span>
                </div>
              )}
              {data.metadata.table_name && (
                <div>
                  <span className="text-gray-600">Table:</span>
                  <span className="ml-2 font-medium text-gray-900">{data.metadata.table_name}</span>
                </div>
              )}
              {data.metadata.collection_names && data.metadata.collection_names.length > 0 && (
                <div>
                  <span className="text-gray-600">Collections:</span>
                  <span className="ml-2 font-medium text-gray-900">{data.metadata.collection_names.length}</span>
                </div>
              )}
            </div>
          </div>
        )}

        <div className="flex-1 overflow-auto p-6">
          {data.database_type === 'mongodb' ? (
            <MongoDBDataViewer data={data.data} />
          ) : data.database_type === 'qdrant' ? (
            <QdrantDataViewer data={data.data} />
          ) : data.database_type === 'vector' && typeof data.data === 'object' && !Array.isArray(data.data) ? (
            <VectorDataViewer data={data.data} />
          ) : (
            <DataTable data={Array.isArray(data.data) ? data.data : []} type={data.database_type} />
          )}
        </div>
      </div>
    </div>
  );
}; 
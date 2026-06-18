import React, { useState, useCallback } from 'react';
import { ChevronDown, ChevronRight, Copy, FileText, Hash, Type, ToggleLeft, Box, List } from 'lucide-react';

interface TreeViewProps {
  keyName: string;
  value: any;
  depth?: number;
}

const TreeView: React.FC<TreeViewProps> = ({ keyName, value, depth = 0 }) => {
  const [isExpanded, setIsExpanded] = useState(depth < 2); // Auto-expand first 2 levels
  const [copied, setCopied] = useState(false);
  const [isTextExpanded, setIsTextExpanded] = useState(false);

  const handleCopy = useCallback(() => {
    const textToCopy = typeof value === 'object' ? JSON.stringify(value, null, 2) : String(value);
    navigator.clipboard.writeText(textToCopy).then(() => {
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    });
  }, [value]);

  const getValueType = (val: any): string => {
    if (val === null) return 'null';
    if (Array.isArray(val)) return 'array';
    return typeof val;
  };

  const getIcon = (type: string) => {
    switch (type) {
      case 'object':
        return <Box className="w-3 h-3" />;
      case 'array':
        return <List className="w-3 h-3" />;
      case 'string':
        return <Type className="w-3 h-3" />;
      case 'number':
        return <Hash className="w-3 h-3" />;
      case 'boolean':
        return <ToggleLeft className="w-3 h-3" />;
      default:
        return <FileText className="w-3 h-3" />;
    }
  };

  const getColorClass = (type: string): string => {
    switch (type) {
      case 'string':
        return 'text-orange-500';
      case 'number':
        return 'text-green-500';
      case 'boolean':
        return 'text-blue-500';
      case 'null':
      case 'undefined':
        return 'text-gray-500';
      default:
        return 'text-gray-700';
    }
  };

  const renderValue = (val: any): React.ReactNode => {
    const type = getValueType(val);

    if (type === 'object' || type === 'array') {
      const items = type === 'array' ? val : Object.entries(val);
      const itemCount = type === 'array' ? val.length : Object.keys(val).length;

      return (
        <div className="inline-block">
          <div className="inline-flex items-center">
            <button
              onClick={() => setIsExpanded(!isExpanded)}
              className="inline-flex items-center space-x-1 hover:bg-gray-100 rounded px-1 py-0.5 transition-colors"
            >
              {isExpanded ? (
                <ChevronDown className="w-3 h-3 text-gray-500" />
              ) : (
                <ChevronRight className="w-3 h-3 text-gray-500" />
              )}
              <span className="text-cyan-600 font-medium">{keyName}</span>
              <span className="text-gray-500 text-xs">
                {type === 'array' ? `[${itemCount}]` : `{${itemCount}}`}
              </span>
              </button>
            
            <button
              onClick={handleCopy}
              className="ml-2 p-1 rounded hover:bg-gray-100 transition-colors inline-flex items-center"
              title="Copy to clipboard"
            >
              <Copy className="w-3 h-3 text-gray-400" />
              {copied && <span className="text-xs text-green-600 ml-1">Copied!</span>}
            </button>
          </div>

          {isExpanded && (
            <div className="ml-4 mt-1 border-l-2 border-gray-200 pl-3">
              {type === 'array' ? (
                val.map((item: any, index: number) => (
                  <div key={index} className="py-0.5">
                    <TreeView keyName={`[${index}]`} value={item} depth={depth + 1} />
                  </div>
                ))
              ) : (
                Object.entries(val).map(([k, v]) => (
                  <div key={k} className="py-0.5">
                    <TreeView keyName={k} value={v} depth={depth + 1} />
                  </div>
                ))
              )}
            </div>
          )}
        </div>
      );
    }

    // Render primitive values
    let displayValue: React.ReactNode = val;
    
    if (type === 'string') {
      // Handle long strings with expand/collapse
      const maxLength = 500;
      if (val.length > maxLength) {
        if (!isTextExpanded) {
          displayValue = (
            <span>
              "{val.substring(0, maxLength)}..."
              <button 
                onClick={() => setIsTextExpanded(true)} 
                className="text-blue-500 hover:text-blue-700 ml-2 text-xs underline"
              >
                Show all ({val.length} chars)
              </button>
            </span>
          );
        } else {
          displayValue = (
            <span className="break-words">
              "{val}"
              <button 
                onClick={() => setIsTextExpanded(false)} 
                className="text-blue-500 hover:text-blue-700 ml-2 text-xs underline"
              >
                Show less
              </button>
            </span>
          );
        }
      } else {
        displayValue = `"${val}"`;
      }
    } else if (type === 'null') {
      displayValue = 'null';
    } else if (type === 'undefined') {
      displayValue = 'undefined';
    } else if (type === 'boolean') {
      displayValue = val ? 'true' : 'false';
    }

    return (
      <div className="inline-flex items-center">
        {/* Spacer to align with collapsible items */}
        <span className="inline-block w-4 h-4 mr-1" />
        <span className="text-cyan-600">{keyName}:</span>
        <span className={`${getColorClass(type)} break-words ml-2`}>
          {getIcon(type)}
          <span className="ml-1">{displayValue}</span>
        </span>
        <button
          onClick={handleCopy}
          className="ml-2 p-1 rounded hover:bg-gray-100 transition-colors"
          title="Copy value"
        >
          <Copy className="w-3 h-3 text-gray-400" />
        </button>
        {copied && <span className="text-xs text-green-600">Copied!</span>}
      </div>
    );
  };

  return renderValue(value);
};

export default TreeView;
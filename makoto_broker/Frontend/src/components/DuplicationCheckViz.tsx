import React, { useState, useMemo } from 'react';
import { BarChart, Search, X, Layers, Brain, Tag, FileText, ChevronRight, Users, Heart, Wrench } from 'lucide-react';
import { cn } from '../utils/helpers';
import type { DuplicationCheckLogResponse } from '../types';

interface ComparisonEntry {
  existing_item_label: string;
  similarity_score: number;
  existing_item_id: string;
}

interface NewFormatComparisonEntry {
  target_id: string;
  target_label: string;
  similarity: number;
}

interface NewFormatComparison {
  source_id: string;
  source_label: string;
  top_5_similar: NewFormatComparisonEntry[];
}

interface ParsedDuplicationData {
  [itemType: string]: {
    [newItemLabel: string]: ComparisonEntry[];
  };
}

interface DuplicationCheckVizProps {
  logData?: DuplicationCheckLogResponse;
  finalState?: any; // New format: pass final_state directly
  sessionId?: string;
  userId?: string;
  onClose: () => void;
}

const itemTypeConfig = {
    node: { icon: FileText, color: 'blue' },
    schema: { icon: Layers, color: 'purple' },
    topic: { icon: Brain, color: 'indigo' },
    entity: { icon: Tag, color: 'rose' },
    Person: { icon: Users, color: 'blue' },
    Emotion: { icon: Heart, color: 'red' },
    Concept: { icon: Tag, color: 'green' },
    Tool: { icon: Wrench, color: 'purple' },
};

export const DuplicationCheckViz: React.FC<DuplicationCheckVizProps> = ({ logData, finalState, sessionId, userId, onClose }) => {

  const parseLogContent = (content: string): ParsedDuplicationData => {
    const data: ParsedDuplicationData = {};
    if (!content) return data;

    const lines = content.split('\n');
    for (const line of lines) {
      if (!line.trim()) continue;
      try {
        const log = JSON.parse(line);
        if (log && log.event === 'comparison_matrix') {
          const item_type = log.item_type;
          const new_item_label = log.new_item_label;
          const comparisons = log.comparisons;

          if (item_type && new_item_label && comparisons) {
            if (!data[item_type]) {
              data[item_type] = {};
            }
            data[item_type][new_item_label] = comparisons;
          }
        }
      } catch (e) {
        console.warn('Failed to parse duplication log line:', line, e);
      }
    }
    return data;
  };

  const parseNewFormatData = (): ParsedDuplicationData => {
    const data: ParsedDuplicationData = {};
    
    if (!finalState) return data;
    
    // Process node comparison matrix
    if (finalState.node_comparison_matrix && Array.isArray(finalState.node_comparison_matrix)) {
      data.node = {};
      finalState.node_comparison_matrix.forEach((comparison: NewFormatComparison) => {
        data.node[comparison.source_label] = comparison.top_5_similar.map((item: NewFormatComparisonEntry) => ({
          existing_item_label: item.target_label,
          similarity_score: item.similarity,
          existing_item_id: item.target_id
        }));
      });
    }
    
    // Process entity comparison matrix
    if (finalState.entity_comparison_matrix) {
      Object.entries(finalState.entity_comparison_matrix).forEach(([entityType, comparisons]) => {
        if (Array.isArray(comparisons) && comparisons.length > 0) {
          data[entityType] = {};
          comparisons.forEach((comparison: NewFormatComparison) => {
            data[entityType][comparison.source_label] = comparison.top_5_similar.map((item: NewFormatComparisonEntry) => ({
              existing_item_label: item.target_label,
              similarity_score: item.similarity,
              existing_item_id: item.target_id
            }));
          });
        }
      });
    }
    
    return data;
  };

  const parsedData = useMemo(() => {
    if (finalState) {
      return parseNewFormatData();
    } else if (logData?.content) {
      return parseLogContent(logData.content);
    }
    return {};
  }, [logData?.content, finalState]);
  const itemTypes = Object.keys(parsedData);

  const [activeTab, setActiveTab] = useState<string>(itemTypes[0] || '');
  const [selectedItem, setSelectedItem] = useState<string | null>(null);

  // Set initial selected item when tab changes
  useState(() => {
    if (itemTypes.length > 0) {
      const firstType = itemTypes[0];
      const firstItem = Object.keys(parsedData[firstType])[0];
      setActiveTab(firstType);
      setSelectedItem(firstItem || null);
    }
  });

  const handleItemSelect = (itemLabel: string) => {
    setSelectedItem(itemLabel);
  };
  
  const selectedItemComparisons = activeTab && selectedItem ? parsedData[activeTab]?.[selectedItem] : [];

  return (
    <div className="fixed inset-0 bg-black/60 flex items-center justify-center z-50 p-4">
      <div className="bg-white rounded-2xl w-full max-w-7xl h-full max-h-[90vh] flex flex-col shadow-2xl">
        <header className="p-6 border-b border-gray-200 bg-gradient-to-r from-pink-600 to-rose-600 text-white flex items-center justify-between flex-shrink-0">
          <div className="flex items-center space-x-4">
            <div className="p-2 bg-white/20 rounded-lg">
              <Search className="w-6 h-6" />
            </div>
            <div>
              <h2 className="text-2xl font-bold">Duplication Check Analysis</h2>
              <p className="text-pink-100 mt-1">
                Session: {(sessionId || logData?.session_id || 'unknown')?.slice(0, 8)}... | 
                User: {(userId || logData?.user_id || 'unknown').slice(0, 8)}...
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-2 bg-white/20 rounded-lg hover:bg-white/30 transition-colors"
          >
            <X className="w-5 h-5" />
          </button>
        </header>
        <main className="flex-1 flex flex-col overflow-hidden">
          {/* Tabs for item types */}
          <div className="flex border-b border-gray-200 bg-gray-50 flex-shrink-0">
            {itemTypes.map(type => {
              const config = itemTypeConfig[type as keyof typeof itemTypeConfig] || { icon: Tag, color: 'gray' };
              const Icon = config.icon;
              return (
                <button
                  key={type}
                  onClick={() => {
                      setActiveTab(type);
                      setSelectedItem(Object.keys(parsedData[type])[0] || null);
                  }}
                  className={cn(
                    "flex items-center space-x-2 px-6 py-4 text-sm font-medium focus:outline-none transition-colors",
                    activeTab === type 
                      ? `border-b-2 border-rose-500 text-rose-600`
                      : 'text-gray-500 hover:text-gray-700'
                  )}
                >
                  <Icon className="w-5 h-5" />
                  <span className="capitalize">{type}s</span>
                </button>
              );
            })}
          </div>

          {/* Horizontally scrolling item list */}
          <div className="p-4 border-b border-gray-200 bg-white flex-shrink-0 overflow-x-auto">
              <div className="flex space-x-2">
                {activeTab && parsedData[activeTab] && Object.keys(parsedData[activeTab]).map(itemLabel => (
                    <button
                        key={itemLabel}
                        onClick={() => handleItemSelect(itemLabel)}
                        className={cn(
                            "px-4 py-2 text-sm rounded-full whitespace-nowrap transition-colors",
                            selectedItem === itemLabel
                                ? "bg-rose-600 text-white font-semibold shadow-md"
                                : "bg-gray-100 text-gray-700 hover:bg-gray-200"
                        )}
                    >
                        {itemLabel}
                    </button>
                ))}
              </div>
          </div>

          {/* Comparison results visualization */}
          <div className="flex-1 p-6 overflow-y-auto bg-gray-50">
            {selectedItem && selectedItemComparisons && selectedItemComparisons.length > 0 ? (
                <div>
                    <h3 className="text-lg font-semibold text-gray-800 mb-4">
                        Comparison Matrix for: <span className="text-rose-600 font-bold">"{selectedItem}"</span>
                    </h3>
                    <div className="space-y-2">
                        {selectedItemComparisons.map((comp, index) => (
                            <div key={index} className="flex items-center space-x-4 bg-white p-3 rounded-lg">
                                <span className="text-sm font-medium text-gray-500 w-12 text-right">
                                    {(comp.similarity_score * 100).toFixed(1)}%
                                </span>
                                <div className="flex-1 bg-gray-200 rounded-full h-6">
                                    <div
                                        className="bg-gradient-to-r from-rose-400 to-pink-500 h-6 rounded-full text-white text-xs flex items-center px-2"
                                        style={{ width: `${comp.similarity_score * 100}%` }}
                                    >
                                      {comp.existing_item_label}
                                    </div>
                                </div>
                            </div>
                        ))}
                    </div>
                </div>
            ) : (
                <div className="text-center py-16 text-gray-500">
                    <BarChart className="w-12 h-12 mx-auto mb-4" />
                    <p>Select an item above to view its duplication comparison matrix.</p>
                </div>
            )}
          </div>
        </main>
      </div>
    </div>
  );
}; 
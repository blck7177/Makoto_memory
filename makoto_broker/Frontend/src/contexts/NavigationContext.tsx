import React, { createContext, useContext, useState, useCallback } from 'react';

interface NavigationContextType {
  activeTab: string;
  setActiveTab: (tabKey: string) => void;
  navigateTo: (tabKey: string) => void;
}

const NavigationContext = createContext<NavigationContextType | undefined>(undefined);

export const NavigationProvider: React.FC<{
  children: React.ReactNode;
  activeTab: string;
  setActiveTab: (tabKey: string) => void;
}> = ({ children, activeTab, setActiveTab }) => {
  const navigateTo = useCallback((tabKey: string) => {
    setActiveTab(tabKey);
  }, [setActiveTab]);

  return (
    <NavigationContext.Provider value={{ activeTab, setActiveTab, navigateTo }}>
      {children}
    </NavigationContext.Provider>
  );
};

export const useNavigation = () => {
  const context = useContext(NavigationContext);
  if (!context) {
    throw new Error('useNavigation must be used within NavigationProvider');
  }
  return context;
};
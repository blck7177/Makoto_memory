import React, { useState } from 'react';
import {
  Activity, Users, Database, Server, Clock, CheckCircle, XCircle, AlertCircle,
  TrendingUp, TrendingDown, RefreshCw, Download, Filter, Search, Plus, Edit,
  Trash2, Eye, Settings, ChevronDown, ChevronUp, Info, AlertTriangle, Bell,
  BarChart3, PieChart, Calendar, Zap, Coins, Brain, Cloud, Package
} from 'lucide-react';
import {
  LineChart, Line, BarChart, Bar, PieChart as RePieChart, Pie, Cell,
  XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer,
  Area, AreaChart
} from 'recharts';
import { PageLayout, PageHeader, PageSection, Card } from './common';
import { cn } from '../utils/helpers';

// Sample data for charts
const chartData = [
  { name: 'Jan', value: 400, value2: 240 },
  { name: 'Feb', value: 300, value2: 139 },
  { name: 'Mar', value: 200, value2: 980 },
  { name: 'Apr', value: 278, value2: 390 },
  { name: 'May', value: 189, value2: 480 },
  { name: 'Jun', value: 239, value2: 380 },
];

const pieData = [
  { name: 'Category A', value: 400, color: '#3b82f6' },
  { name: 'Category B', value: 300, color: '#10b981' },
  { name: 'Category C', value: 200, color: '#f59e0b' },
  { name: 'Category D', value: 100, color: '#ef4444' },
];

const tableData = [
  { id: 1, name: 'John Doe', status: 'active', value: 1234, date: '2024-01-15' },
  { id: 2, name: 'Jane Smith', status: 'pending', value: 5678, date: '2024-01-16' },
  { id: 3, name: 'Bob Johnson', status: 'inactive', value: 9012, date: '2024-01-17' },
  { id: 4, name: 'Alice Brown', status: 'active', value: 3456, date: '2024-01-18' },
];

export const ComponentShowcase: React.FC = () => {
  const [activeTab, setActiveTab] = useState('overview');
  const [showFilter, setShowFilter] = useState(false);
  const [selectedValue, setSelectedValue] = useState('option1');

  const tabs = [
    { key: 'overview', label: 'Overview', icon: BarChart3 },
    { key: 'details', label: 'Details', icon: Eye },
    { key: 'settings', label: 'Settings', icon: Settings },
  ];

  const formatLastUpdate = () => {
    return new Date().toLocaleTimeString();
  };

  const headerActions = (
    <>
      <select
        value={selectedValue}
        onChange={(e) => setSelectedValue(e.target.value)}
        className="px-4 py-2 border border-gray-200 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-primary-500"
      >
        <option value="option1">Option 1</option>
        <option value="option2">Option 2</option>
        <option value="option3">Option 3</option>
      </select>

      <button className="px-4 py-2 bg-primary-600 text-white rounded-lg flex items-center space-x-2 hover:bg-primary-700 transition-colors">
        <RefreshCw className="w-4 h-4" />
        <span>Refresh</span>
      </button>

      <button className="p-2 bg-gray-50 hover:bg-gray-100 rounded-lg transition-colors">
        <Download className="w-5 h-5 text-gray-600" />
      </button>
    </>
  );

  return (
    <PageLayout>
      {/* Page Header with Tabs */}
      <PageHeader
        title="Component Showcase"
        subtitle="Reference design for all UI components"
        icon={Zap}
        iconGradient="from-purple-500 to-pink-600"
        lastUpdate={formatLastUpdate()}
        dataCount="42 items"
        actions={headerActions}
        tabs={tabs}
        activeTab={activeTab}
        onTabChange={setActiveTab}
      />

      {/* Alert/Banner Examples */}
      <PageSection title="Alerts & Notifications">
        <div className="space-y-3">
          <Card className="bg-blue-50 border-blue-200">
            <div className="flex items-center space-x-2">
              <Info className="w-5 h-5 text-blue-600" />
              <span className="text-blue-700">Information message with blue theme</span>
            </div>
          </Card>

          <Card className="bg-green-50 border-green-200">
            <div className="flex items-center space-x-2">
              <CheckCircle className="w-5 h-5 text-green-600" />
              <span className="text-green-700">Success message with green theme</span>
            </div>
          </Card>

          <Card className="bg-yellow-50 border-yellow-200">
            <div className="flex items-center space-x-2">
              <AlertTriangle className="w-5 h-5 text-yellow-600" />
              <span className="text-yellow-700">Warning message with yellow theme</span>
            </div>
          </Card>

          <Card className="bg-red-50 border-red-200">
            <div className="flex items-center space-x-2">
              <XCircle className="w-5 h-5 text-red-600" />
              <span className="text-red-700">Error message with red theme</span>
            </div>
          </Card>
        </div>
      </PageSection>

      {/* Stats Cards */}
      <PageSection title="Statistics Cards">
        <div className="grid grid-cols-1 md:grid-cols-3 lg:grid-cols-5 gap-4">
          {[
            { title: 'Total Users', value: '1,234', icon: Users, color: 'from-blue-500 to-blue-600', trend: 'up', change: '+12%' },
            { title: 'Response Time', value: '45ms', icon: Clock, color: 'from-purple-500 to-purple-600', trend: 'down', change: '-5%' },
            { title: 'Error Rate', value: '0.5%', icon: AlertCircle, color: 'from-green-500 to-green-600', trend: 'stable', change: '0%' },
            { title: 'Active Sessions', value: '89', icon: Activity, color: 'from-indigo-500 to-indigo-600', trend: 'up', change: '+23%' },
            { title: 'Storage Used', value: '2.4GB', icon: Database, color: 'from-teal-500 to-teal-600', trend: 'up', change: '+8%' },
          ].map((stat, index) => {
            const Icon = stat.icon;
            const TrendIcon = stat.trend === 'up' ? TrendingUp : stat.trend === 'down' ? TrendingDown : Activity;
            return (
              <Card key={index} padding="sm">
                <div className="flex items-center justify-between mb-3">
                  <div className={cn(
                    "w-10 h-10 rounded-lg flex items-center justify-center",
                    "bg-gradient-to-br text-white",
                    stat.color
                  )}>
                    <Icon className="w-5 h-5" />
                  </div>
                  <div className="flex items-center space-x-1 text-sm">
                    <TrendIcon className={cn(
                      "w-4 h-4",
                      stat.trend === 'up' ? "text-green-500" :
                      stat.trend === 'down' ? "text-red-500" :
                      "text-gray-500"
                    )} />
                    <span className={cn(
                      "font-medium",
                      stat.trend === 'up' ? "text-green-600" :
                      stat.trend === 'down' ? "text-red-600" :
                      "text-gray-600"
                    )}>{stat.change}</span>
                  </div>
                </div>
                <div>
                  <p className="text-2xl font-bold text-gray-900">{stat.value}</p>
                  <p className="text-sm text-gray-500 mt-1">{stat.title}</p>
                </div>
              </Card>
            );
          })}
        </div>
      </PageSection>

      {/* Buttons */}
      <PageSection title="Buttons & Actions">
        <Card>
          <div className="space-y-4">
            <div className="flex flex-wrap gap-3">
              <button className="px-4 py-2 bg-primary-600 text-white rounded-lg hover:bg-primary-700 transition-colors">
                Primary Button
              </button>
              <button className="px-4 py-2 bg-gray-100 text-gray-700 rounded-lg hover:bg-gray-200 transition-colors">
                Secondary Button
              </button>
              <button className="px-4 py-2 bg-green-600 text-white rounded-lg hover:bg-green-700 transition-colors">
                Success Button
              </button>
              <button className="px-4 py-2 bg-red-600 text-white rounded-lg hover:bg-red-700 transition-colors">
                Danger Button
              </button>
              <button className="px-4 py-2 border border-gray-300 text-gray-700 rounded-lg hover:bg-gray-50 transition-colors">
                Outline Button
              </button>
            </div>

            <div className="flex flex-wrap gap-3">
              <button className="px-4 py-2 bg-primary-600 text-white rounded-lg flex items-center space-x-2 hover:bg-primary-700 transition-colors">
                <Plus className="w-4 h-4" />
                <span>Add Item</span>
              </button>
              <button className="px-4 py-2 bg-gray-100 text-gray-700 rounded-lg flex items-center space-x-2 hover:bg-gray-200 transition-colors">
                <Edit className="w-4 h-4" />
                <span>Edit</span>
              </button>
              <button className="px-4 py-2 bg-red-100 text-red-700 rounded-lg flex items-center space-x-2 hover:bg-red-200 transition-colors">
                <Trash2 className="w-4 h-4" />
                <span>Delete</span>
              </button>
              <button className="px-4 py-2 bg-gray-100 text-gray-700 rounded-lg flex items-center space-x-2 hover:bg-gray-200 transition-colors disabled:opacity-50 disabled:cursor-not-allowed" disabled>
                <RefreshCw className="w-4 h-4" />
                <span>Disabled</span>
              </button>
            </div>

            <div className="flex flex-wrap gap-3">
              <button className="p-2 bg-gray-50 hover:bg-gray-100 rounded-lg transition-colors">
                <Settings className="w-5 h-5 text-gray-600" />
              </button>
              <button className="p-2 bg-gray-50 hover:bg-gray-100 rounded-lg transition-colors">
                <Download className="w-5 h-5 text-gray-600" />
              </button>
              <button className="p-2 bg-gray-50 hover:bg-gray-100 rounded-lg transition-colors">
                <Filter className="w-5 h-5 text-gray-600" />
              </button>
              <button className="p-2 bg-gray-50 hover:bg-gray-100 rounded-lg transition-colors">
                <Search className="w-5 h-5 text-gray-600" />
              </button>
            </div>
          </div>
        </Card>
      </PageSection>

      {/* Filters */}
      <PageSection title="Filters & Form Controls">
        <Card>
          <div
            className="flex items-center justify-between cursor-pointer hover:bg-gray-50 -m-6 p-4 mb-0"
            onClick={() => setShowFilter(!showFilter)}
          >
            <div className="flex items-center space-x-2">
              <Filter className="w-5 h-5 text-gray-500" />
              <span className="font-medium text-gray-700">Expandable Filter Section</span>
            </div>
            {showFilter ? <ChevronUp className="w-5 h-5 text-gray-500" /> : <ChevronDown className="w-5 h-5 text-gray-500" />}
          </div>

          {showFilter && (
            <div className="grid grid-cols-1 md:grid-cols-4 gap-4 mt-4">
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">Text Input</label>
                <input
                  type="text"
                  placeholder="Enter text..."
                  className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary-500"
                />
              </div>

              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">Select Dropdown</label>
                <select className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary-500">
                  <option>Option 1</option>
                  <option>Option 2</option>
                  <option>Option 3</option>
                </select>
              </div>

              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">Date Picker</label>
                <input
                  type="date"
                  className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary-500"
                />
              </div>

              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">Search</label>
                <div className="relative">
                  <input
                    type="search"
                    placeholder="Search..."
                    className="w-full pl-10 pr-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary-500"
                  />
                  <Search className="absolute left-3 top-2.5 w-4 h-4 text-gray-400" />
                </div>
              </div>
            </div>
          )}
        </Card>
      </PageSection>

      {/* Charts */}
      <PageSection title="Charts & Visualizations">
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <Card>
            <h3 className="text-lg font-semibold text-gray-900 mb-4">Line Chart</h3>
            <ResponsiveContainer width="100%" height={300}>
              <LineChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
                <XAxis dataKey="name" tick={{ fontSize: 12 }} />
                <YAxis tick={{ fontSize: 12 }} />
                <Tooltip contentStyle={{ backgroundColor: '#fff', border: '1px solid #e5e7eb', borderRadius: '8px' }} />
                <Legend />
                <Line type="monotone" dataKey="value" stroke="#3b82f6" strokeWidth={2} name="Series 1" />
                <Line type="monotone" dataKey="value2" stroke="#10b981" strokeWidth={2} name="Series 2" />
              </LineChart>
            </ResponsiveContainer>
          </Card>

          <Card>
            <h3 className="text-lg font-semibold text-gray-900 mb-4">Bar Chart</h3>
            <ResponsiveContainer width="100%" height={300}>
              <BarChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
                <XAxis dataKey="name" tick={{ fontSize: 12 }} />
                <YAxis tick={{ fontSize: 12 }} />
                <Tooltip contentStyle={{ backgroundColor: '#fff', border: '1px solid #e5e7eb', borderRadius: '8px' }} />
                <Legend />
                <Bar dataKey="value" fill="#3b82f6" name="Series 1" />
                <Bar dataKey="value2" fill="#10b981" name="Series 2" />
              </BarChart>
            </ResponsiveContainer>
          </Card>

          <Card>
            <h3 className="text-lg font-semibold text-gray-900 mb-4">Area Chart</h3>
            <ResponsiveContainer width="100%" height={300}>
              <AreaChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
                <XAxis dataKey="name" tick={{ fontSize: 12 }} />
                <YAxis tick={{ fontSize: 12 }} />
                <Tooltip contentStyle={{ backgroundColor: '#fff', border: '1px solid #e5e7eb', borderRadius: '8px' }} />
                <Legend />
                <Area type="monotone" dataKey="value" stackId="1" stroke="#3b82f6" fill="#93c5fd" name="Series 1" />
                <Area type="monotone" dataKey="value2" stackId="1" stroke="#10b981" fill="#86efac" name="Series 2" />
              </AreaChart>
            </ResponsiveContainer>
          </Card>

          <Card>
            <h3 className="text-lg font-semibold text-gray-900 mb-4">Pie Chart</h3>
            <ResponsiveContainer width="100%" height={300}>
              <RePieChart>
                <Pie
                  data={pieData}
                  cx="50%"
                  cy="50%"
                  labelLine={false}
                  label={({ name, value }) => `${name}: ${value}`}
                  outerRadius={100}
                  fill="#8884d8"
                  dataKey="value"
                >
                  {pieData.map((entry, index) => (
                    <Cell key={`cell-${index}`} fill={entry.color} />
                  ))}
                </Pie>
                <Tooltip />
              </RePieChart>
            </ResponsiveContainer>
          </Card>
        </div>
      </PageSection>

      {/* Table */}
      <PageSection title="Tables">
        <Card>
          <div className="overflow-x-auto">
            <table className="min-w-full">
              <thead>
                <tr className="border-b border-gray-200">
                  <th className="text-left py-3 px-4 text-sm font-medium text-gray-700">ID</th>
                  <th className="text-left py-3 px-4 text-sm font-medium text-gray-700">Name</th>
                  <th className="text-left py-3 px-4 text-sm font-medium text-gray-700">Status</th>
                  <th className="text-right py-3 px-4 text-sm font-medium text-gray-700">Value</th>
                  <th className="text-left py-3 px-4 text-sm font-medium text-gray-700">Date</th>
                  <th className="text-right py-3 px-4 text-sm font-medium text-gray-700">Actions</th>
                </tr>
              </thead>
              <tbody>
                {tableData.map((row, index) => (
                  <tr key={row.id} className={index % 2 === 0 ? 'bg-white' : 'bg-gray-50'}>
                    <td className="py-3 px-4 text-sm text-gray-900">{row.id}</td>
                    <td className="py-3 px-4 text-sm text-gray-900">{row.name}</td>
                    <td className="py-3 px-4">
                      <span className={cn(
                        "inline-flex px-2 py-1 text-xs font-medium rounded-full",
                        row.status === 'active' ? "bg-green-100 text-green-800" :
                        row.status === 'pending' ? "bg-yellow-100 text-yellow-800" :
                        "bg-gray-100 text-gray-800"
                      )}>
                        {row.status}
                      </span>
                    </td>
                    <td className="py-3 px-4 text-sm text-gray-900 text-right">{row.value.toLocaleString()}</td>
                    <td className="py-3 px-4 text-sm text-gray-900">{row.date}</td>
                    <td className="py-3 px-4 text-right">
                      <div className="flex items-center justify-end space-x-2">
                        <button className="p-1 hover:bg-gray-100 rounded">
                          <Eye className="w-4 h-4 text-gray-500" />
                        </button>
                        <button className="p-1 hover:bg-gray-100 rounded">
                          <Edit className="w-4 h-4 text-gray-500" />
                        </button>
                        <button className="p-1 hover:bg-gray-100 rounded">
                          <Trash2 className="w-4 h-4 text-red-500" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      </PageSection>

      {/* List Items */}
      <PageSection title="List & Detail Cards">
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <Card>
            <h3 className="text-lg font-semibold text-gray-900 mb-4">Simple List</h3>
            <div className="space-y-3">
              {['Item 1', 'Item 2', 'Item 3', 'Item 4'].map((item, index) => (
                <div key={index} className="flex items-center justify-between py-2 border-b border-gray-100 last:border-0">
                  <div className="flex items-center space-x-3">
                    <div className="w-10 h-10 bg-gray-100 rounded-lg flex items-center justify-center">
                      <Package className="w-5 h-5 text-gray-600" />
                    </div>
                    <div>
                      <p className="font-medium text-gray-900">{item}</p>
                      <p className="text-sm text-gray-500">Description for {item}</p>
                    </div>
                  </div>
                  <ChevronDown className="w-5 h-5 text-gray-400" />
                </div>
              ))}
            </div>
          </Card>

          <Card>
            <h3 className="text-lg font-semibold text-gray-900 mb-4">Detail Card</h3>
            <div className="space-y-4">
              <div className="flex items-center space-x-3">
                <div className="w-12 h-12 bg-gradient-to-br from-blue-500 to-purple-600 rounded-lg flex items-center justify-center">
                  <Server className="w-6 h-6 text-white" />
                </div>
                <div>
                  <h4 className="font-semibold text-gray-900">Server Instance</h4>
                  <p className="text-sm text-gray-500">Production Environment</p>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-4 pt-4 border-t border-gray-200">
                <div>
                  <p className="text-sm text-gray-500">Status</p>
                  <p className="font-medium text-gray-900 flex items-center space-x-1">
                    <CheckCircle className="w-4 h-4 text-green-500" />
                    <span>Online</span>
                  </p>
                </div>
                <div>
                  <p className="text-sm text-gray-500">Uptime</p>
                  <p className="font-medium text-gray-900">99.9%</p>
                </div>
                <div>
                  <p className="text-sm text-gray-500">Memory</p>
                  <p className="font-medium text-gray-900">4.2 GB / 8 GB</p>
                </div>
                <div>
                  <p className="text-sm text-gray-500">CPU</p>
                  <p className="font-medium text-gray-900">45%</p>
                </div>
              </div>

              <div className="flex space-x-2 pt-4 border-t border-gray-200">
                <button className="flex-1 px-3 py-2 bg-primary-600 text-white text-sm rounded-lg hover:bg-primary-700 transition-colors">
                  Manage
                </button>
                <button className="flex-1 px-3 py-2 bg-gray-100 text-gray-700 text-sm rounded-lg hover:bg-gray-200 transition-colors">
                  View Details
                </button>
              </div>
            </div>
          </Card>
        </div>
      </PageSection>

      {/* Badge Examples */}
      <PageSection title="Badges & Tags">
        <Card>
          <div className="space-y-4">
            <div className="flex flex-wrap gap-2">
              <span className="inline-flex px-3 py-1 text-xs font-medium rounded-full bg-gray-100 text-gray-800">Default</span>
              <span className="inline-flex px-3 py-1 text-xs font-medium rounded-full bg-blue-100 text-blue-800">Primary</span>
              <span className="inline-flex px-3 py-1 text-xs font-medium rounded-full bg-green-100 text-green-800">Success</span>
              <span className="inline-flex px-3 py-1 text-xs font-medium rounded-full bg-yellow-100 text-yellow-800">Warning</span>
              <span className="inline-flex px-3 py-1 text-xs font-medium rounded-full bg-red-100 text-red-800">Danger</span>
              <span className="inline-flex px-3 py-1 text-xs font-medium rounded-full bg-purple-100 text-purple-800">Purple</span>
              <span className="inline-flex px-3 py-1 text-xs font-medium rounded-full bg-indigo-100 text-indigo-800">Indigo</span>
            </div>

            <div className="flex flex-wrap gap-2">
              <span className="inline-flex items-center space-x-1 px-3 py-1 text-xs font-medium rounded-full bg-blue-100 text-blue-800">
                <Bell className="w-3 h-3" />
                <span>With Icon</span>
              </span>
              <span className="inline-flex items-center space-x-1 px-3 py-1 text-xs font-medium rounded-full bg-green-100 text-green-800">
                <CheckCircle className="w-3 h-3" />
                <span>Verified</span>
              </span>
              <span className="inline-flex items-center space-x-1 px-3 py-1 text-xs font-medium rounded-full bg-yellow-100 text-yellow-800">
                <Clock className="w-3 h-3" />
                <span>Pending</span>
              </span>
            </div>

            <div className="flex flex-wrap gap-2">
              <span className="inline-flex px-2 py-1 text-xs font-medium rounded border border-gray-300 text-gray-700">Outlined</span>
              <span className="inline-flex px-2 py-1 text-xs font-medium rounded border border-blue-300 text-blue-700">Primary</span>
              <span className="inline-flex px-2 py-1 text-xs font-medium rounded border border-green-300 text-green-700">Success</span>
              <span className="inline-flex px-2 py-1 text-xs font-medium rounded border border-red-300 text-red-700">Danger</span>
            </div>
          </div>
        </Card>
      </PageSection>

      {/* Progress Indicators */}
      <PageSection title="Loading States & Progress">
        <Card>
          <div className="space-y-6">
            <div className="flex items-center space-x-4">
              <RefreshCw className="w-6 h-6 animate-spin text-primary-500" />
              <span className="text-gray-600">Loading spinner</span>
            </div>

            <div>
              <div className="flex items-center justify-between mb-2">
                <span className="text-sm text-gray-600">Progress Bar</span>
                <span className="text-sm text-gray-600">65%</span>
              </div>
              <div className="w-full bg-gray-200 rounded-full h-2">
                <div className="bg-primary-600 h-2 rounded-full" style={{ width: '65%' }}></div>
              </div>
            </div>

            <div className="grid grid-cols-3 gap-4">
              <div className="bg-gray-100 rounded-lg p-4 animate-pulse">
                <div className="w-20 h-4 bg-gray-300 rounded mb-2"></div>
                <div className="w-32 h-6 bg-gray-300 rounded"></div>
              </div>
              <div className="bg-gray-100 rounded-lg p-4 animate-pulse">
                <div className="w-20 h-4 bg-gray-300 rounded mb-2"></div>
                <div className="w-32 h-6 bg-gray-300 rounded"></div>
              </div>
              <div className="bg-gray-100 rounded-lg p-4 animate-pulse">
                <div className="w-20 h-4 bg-gray-300 rounded mb-2"></div>
                <div className="w-32 h-6 bg-gray-300 rounded"></div>
              </div>
            </div>
          </div>
        </Card>
      </PageSection>
    </PageLayout>
  );
};
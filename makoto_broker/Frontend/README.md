# Memory Management Container - Frontend Dashboard

Modern React TypeScript dashboard for monitoring and managing Memory Management Container services.

## 🏗️ Architecture

This dashboard provides a comprehensive web interface for monitoring multiple Memory Management Container instances. Built with modern web technologies, it offers real-time health monitoring, service management, and system analytics.

```
┌─────────────────────────────────────────────────────────────────┐
│                  Frontend Dashboard Architecture                 │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  ┌─────────────────────────────────────────────────────────────┐ │
│  │                   React Application                        │ │
│  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐        │ │
│  │  │   Health    │  │ Conversation│  │   Database  │        │ │
│  │  │  Monitor    │  │  Management │  │   Status    │        │ │
│  │  │    Tab      │  │     Tab     │  │    Tab      │        │ │
│  │  └─────────────┘  └─────────────┘  └─────────────┘        │ │
│  └─────────────────────────────────────────────────────────────┘ │
│                              ▲                                   │
│                              │ HTTP/REST API                     │
│                              │                                   │
│  ┌─────────────────────────────────────────────────────────────┐ │
│  │                   State Management                          │ │
│  │    ┌─────────────────────────────────────────────────────┐  │ │
│  │    │              Zustand Stores                        │  │ │
│  │    │  ┌─────────────┐  ┌─────────────┐  ┌───────────┐  │  │ │
│  │    │  │ Health Store│  │Conversation │  │ UI Store  │  │  │ │
│  │    │  │             │  │   Store     │  │           │  │  │ │
│  │    │  └─────────────┘  └─────────────┘  └───────────┘  │  │ │
│  │    └─────────────────────────────────────────────────────┘  │ │
│  └─────────────────────────────────────────────────────────────┘ │
│                              ▲                                   │
│                              │ API Calls                         │
│                              │                                   │
│  ┌─────────────────────────────────────────────────────────────┐ │
│  │                    API Service Layer                       │ │
│  │    ┌─────────────────────────────────────────────────────┐  │ │
│  │    │              Axios HTTP Client                     │  │ │
│  │    │  ┌─────────────┐  ┌─────────────┐  ┌───────────┐  │  │ │
│  │    │  │ Health API  │  │Conversation │  │ Utilities │  │  │ │
│  │    │  │             │  │     API     │  │           │  │  │ │
│  │    │  └─────────────┘  └─────────────┘  └───────────┘  │  │ │
│  │    └─────────────────────────────────────────────────────┘  │ │
│  └─────────────────────────────────────────────────────────────┘ │
│                              ▲                                   │
│                              │ HTTP Requests                     │
│                              ▼                                   │
└─────────────────────────────────────────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────────┐
│           Memory Management Container API Server                │
│                         (Port 8000)                            │
│                                                                 │
│  Health Check Endpoints:                                        │
│  • GET /health                 - Basic health check             │
│  • GET /health/databases       - Detailed database health      │
│  • GET /health/databases/summary - Health summary              │
│  • GET /health/databases/history - Historical data             │
│                                                                 │
│  Conversation Endpoints:                                        │
│  • POST /conversation/add      - Submit conversation data      │
│  • GET /conversation/task/{id} - Check task status             │
│  • GET /conversation/health    - Conversation service health   │
└─────────────────────────────────────────────────────────────────┘
```

## 🚀 Technology Stack

### Framework & Core
- **React 18** - Modern React with Hooks and Concurrent Features
- **TypeScript** - Type-safe development
- **Vite** - Fast build tool and development server

### State Management
- **Zustand** - Lightweight state management
- **React Hooks** - Built-in state management for local component state

### HTTP Client
- **Axios** - Promise-based HTTP client with interceptors
- **Custom API Layer** - Structured API service layer

### UI & Styling
- **Tailwind CSS** - Utility-first CSS framework
- **Ant Design** - Enterprise-grade UI components
- **Lucide React** - Beautiful icon library
- **Custom Design System** - Consistent design tokens

### Data Visualization
- **Recharts** - Composable charting library
- **AntV X6** - Graph visualization engine

### Development Tools
- **ESLint** - Code linting
- **TypeScript Compiler** - Type checking
- **PostCSS** - CSS processing
- **Autoprefixer** - CSS vendor prefixes

## 📁 Project Structure

```
Frontend/
├── src/
│   ├── components/                # Reusable UI components
│   │   ├── HealthDashboard.tsx   # Health monitoring dashboard
│   │   ├── ServiceCard.tsx       # Service status card
│   │   ├── MetricCard.tsx        # Metric display card
│   │   └── ErrorBoundary.tsx     # Error handling component
│   │
│   ├── services/                  # API service layer
│   │   ├── api.ts                # Main API client
│   │   ├── healthApi.ts          # Health check API
│   │   └── conversationApi.ts    # Conversation API
│   │
│   ├── stores/                    # State management
│   │   ├── healthStore.ts        # Health data store
│   │   ├── conversationStore.ts  # Conversation data store
│   │   └── uiStore.ts            # UI state store
│   │
│   ├── types/                     # TypeScript type definitions
│   │   └── index.ts              # All type definitions
│   │
│   ├── utils/                     # Utility functions
│   │   └── helpers.ts            # Helper functions
│   │
│   ├── App.tsx                    # Main application component
│   ├── main.tsx                   # Application entry point
│   └── index.css                  # Global styles
│
├── public/                        # Static assets
├── package.json                   # Dependencies and scripts
├── tailwind.config.js             # Tailwind configuration
├── tsconfig.json                  # TypeScript configuration
├── vite.config.ts                 # Vite configuration
└── README.md                      # This file
```

## 🎯 Core Features

### 1. Health Monitoring Dashboard
- **Real-time Service Status**: Monitor all container services in real-time
- **Service Metrics**: Response times, uptime, error rates
- **Visual Status Indicators**: Color-coded health status
- **Historical Data**: View health trends over time
- **Auto-refresh**: Automatic updates every 30 seconds

### 2. Service Management
- **Service Details**: Detailed information for each service
- **Performance Metrics**: Response times, resource usage
- **Error Tracking**: View and track service errors
- **Connection Status**: Real-time API connection monitoring

### 3. Interactive Dashboard
- **Responsive Design**: Works on desktop, tablet, and mobile
- **Modern UI**: Clean, professional interface
- **Real-time Updates**: Live data refresh
- **Error Handling**: Graceful error handling and retry mechanisms

### 4. Multi-Container Support
- **Scalable Architecture**: Support for multiple container instances
- **Container Selection**: Switch between different container endpoints
- **Unified Monitoring**: Monitor multiple containers from single dashboard

## 🔧 Configuration

### Environment Variables

Create a `.env` file in the Frontend directory:

```env
# API Configuration
VITE_API_BASE_URL=http://localhost:8000
VITE_API_TIMEOUT=10000

# Application Configuration
VITE_APP_NAME=Memory Management Dashboard
VITE_APP_VERSION=1.0.0

# Development Configuration
VITE_DEV_MODE=true
VITE_DEBUG_API=true
```

### API Endpoints Configuration

The application connects to the following API endpoints:

```typescript
// Health Check Endpoints
GET /health                      // Basic health check
GET /health/databases            // Detailed database health
GET /health/databases/summary    // Health summary
GET /health/databases/history    // Historical health data

// Conversation Management Endpoints
POST /conversation/add           // Submit conversation data
GET /conversation/task/{id}      // Check task status
GET /conversation/health         // Conversation service health
```

## 🚀 Quick Start

### Prerequisites
- Node.js 18+ and npm 8+
- Memory Management Container running on port 8000

### Installation & Development

```bash
# Navigate to Frontend directory
cd Frontend

# Copy environment variables file
cp .env.example .env

# Edit .env file with your broker URL
# For local development: VITE_API_BASE_URL=http://localhost:8080
# For production: VITE_API_BASE_URL=https://your-broker-domain.com

# Install dependencies
npm install

# Start development server
npm run dev

# Access the dashboard
open http://localhost:5173
```

### Environment Configuration

The frontend uses environment variables to configure API endpoints:

| Variable | Description | Default | Example |
|----------|-------------|---------|---------|
| `VITE_API_BASE_URL` | Broker service URL | `http://localhost:8080` | `https://api.example.com` |
| `VITE_WS_URL` | WebSocket URL (optional) | Derived from API_BASE_URL | `wss://api.example.com` |
| `VITE_DEBUG` | Enable debug logging | `false` | `true` |
| `VITE_ENV` | Environment mode | `development` | `production` |

Create a `.env` file in the Frontend directory with your configuration:

```bash
# .env
VITE_API_BASE_URL=http://your-broker-url:8080
VITE_DEBUG=true
```

### Build for Production

```bash
# Build for production
npm run build

# Preview production build
npm run preview
```

## 📊 Dashboard Features

### Health Monitor Tab
- **Overall System Status**: System-wide health indicator
- **Service Grid**: Individual service health cards
- **Metrics Overview**: Key performance indicators
- **Response Time Charts**: Visual performance data

### Service Details
Each service displays:
- **Status Indicator**: Green (healthy) / Red (unhealthy)
- **Response Time**: Real-time performance metrics
- **Last Check**: When the service was last monitored
- **Error Messages**: Detailed error information when issues occur

### Real-time Updates
- **Auto-refresh**: Data updates every 30 seconds
- **Manual Refresh**: Click refresh button for immediate updates
- **Connection Status**: Live API connection monitoring
- **Error Recovery**: Automatic retry on connection failures

## 🎨 Design System

### Color Palette
- **Primary**: Blue (#3B82F6) - Main brand color
- **Success**: Green (#22C55E) - Healthy status
- **Warning**: Yellow (#F59E0B) - Warning status
- **Error**: Red (#EF4444) - Error status
- **Gray**: Various shades for text and borders

### Typography
- **Font Family**: System fonts for optimal performance
- **Font Weights**: Regular (400), Medium (500), Semibold (600), Bold (700)
- **Font Sizes**: Responsive sizing from 12px to 32px

### Components
- **Cards**: Rounded corners, subtle shadows
- **Buttons**: Consistent padding, hover effects
- **Status Indicators**: Color-coded, clear visual hierarchy
- **Icons**: Lucide React icon library

## 🔄 Data Flow

### Health Data Flow
1. **Zustand Store** triggers API call
2. **API Service** fetches data from container
3. **Store Updates** with new data
4. **Components Re-render** with fresh data
5. **Auto-refresh** continues cycle

### Error Handling
1. **API Errors** caught by service layer
2. **Error State** stored in Zustand
3. **UI Components** display error messages
4. **Retry Logic** attempts reconnection
5. **Recovery** automatic when connection restored

## 🧪 Testing

### Manual Testing
```bash
# Test health check API
curl http://localhost:8000/health

# Test database health
curl http://localhost:8000/health/databases

# Test with frontend
npm run dev
# Open http://localhost:5173
```

### API Testing
The dashboard automatically tests API connectivity:
- Connection status indicator in sidebar
- Error messages when API unavailable
- Automatic retry on connection recovery

## 🚀 Deployment

### Development Deployment
```bash
# Start development server
npm run dev

# Available at http://localhost:5173
```

### Production Deployment
```bash
# Build for production
npm run build

# Serve with static server
npm install -g serve
serve -s dist -l 3000
```

### Docker Deployment
```dockerfile
FROM node:18-alpine AS builder
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM nginx:alpine
COPY --from=builder /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/nginx.conf
EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]
```

## 🔍 Monitoring & Debugging

### Browser Console
- API calls logged with request/response details
- Error messages with context
- Performance metrics
- State changes tracked

### Network Tab
- Monitor API requests
- Check response times
- Debug connection issues
- Verify data formats

### Development Tools
- React DevTools for component inspection
- Redux DevTools for state management
- Network debugging tools
- Performance profiling

## 🤝 Contributing

### Development Workflow
1. Fork the repository
2. Create feature branch (`git checkout -b feature/new-feature`)
3. Make changes following code style
4. Test changes thoroughly
5. Submit pull request with description

### Code Style
- TypeScript strict mode enabled
- ESLint configuration enforced
- Prettier formatting
- Meaningful component and function names
- Comprehensive type definitions

## 📄 License

This project is part of the Memory Management Container system and follows the same licensing terms.

## 🆘 Support & Troubleshooting

### Common Issues

#### API Connection Failed
- Verify Memory Management Container is running on port 8000
- Check API endpoints are accessible
- Ensure CORS settings allow frontend domain

#### Build Errors
- Clear node_modules and reinstall dependencies
- Check Node.js version compatibility
- Verify TypeScript configuration

#### Performance Issues
- Check for console errors
- Monitor network requests
- Verify API response times

### Support Resources
- **Documentation**: README files and inline comments
- **API Documentation**: OpenAPI spec at `/docs` endpoint
- **Error Logs**: Browser console and network tab
- **Health Checks**: Built-in system monitoring

---

**Memory Management Container Frontend Dashboard** - Modern React interface for container monitoring and management 🚀💻📊

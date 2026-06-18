import { BrowserRouter as Router, Routes, Route } from 'react-router-dom'
import { ThemeProvider } from './contexts/ThemeContext'
import { AuthProvider } from './contexts/AuthContext'
import { BroadcastProvider } from './contexts/BroadcastContext'
import { Layout } from './components/layout/Layout'
import { HomePage } from './pages/HomePage'
import { WhyMakotoPage } from './pages/WhyMakotoPage'
import { ChatPage } from './pages/ChatPage'

function App() {
  return (
    <Router>
      <ThemeProvider>
        <AuthProvider>
          <BroadcastProvider>
            <Routes>
              <Route path="/" element={<Layout />}>
                <Route index element={<HomePage />} />
                <Route path="why-makoto" element={<WhyMakotoPage />} />
                <Route path="chat" element={<ChatPage />} />
              </Route>
            </Routes>
          </BroadcastProvider>
        </AuthProvider>
      </ThemeProvider>
    </Router>
  )
}

export default App

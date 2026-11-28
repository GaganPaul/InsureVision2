import { useEffect, useState } from 'react'
import { Navigate, Route, Routes, useLocation } from 'react-router-dom'
import Header from './components/Header.jsx'
import Assistant from './components/Assistant.jsx'
import { useAuth } from './context/Auth.jsx'
import { useReveal } from './hooks.js'
import Home from './pages/Home.jsx'
import Dashboard from './pages/Dashboard.jsx'
import Incidents from './pages/Incidents.jsx'
import Services from './pages/Services.jsx'
import Insurance from './pages/Insurance.jsx'
import Login from './pages/Login.jsx'
import Help from './pages/Help.jsx'
import DamageAssessment from './pages/DamageAssessment.jsx'

function Protected({ children }) {
  const { user, loading } = useAuth()
  const location = useLocation()
  if (loading) return <p className="muted" role="status">Verifying your session…</p>
  if (!user) return <Navigate to="/login" state={{ from: location }} replace />
  return children
}

export default function App() {
  const { pathname } = useLocation()
  const [theme, setTheme] = useState(() => { try { return localStorage.getItem('ivt') === 'dark' ? 'dark' : 'light' } catch { return 'light' } })
  useEffect(() => { document.documentElement.dataset.theme = theme; try { localStorage.setItem('ivt', theme) } catch { /* storage unavailable */ } }, [theme])
  useEffect(() => { scrollTo(0, 0) }, [pathname])
  useReveal(pathname)
  return (
    <>
      <Header theme={theme} setTheme={setTheme} />
      <main>
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/dashboard" element={<Protected><Dashboard /></Protected>} />
          <Route path="/incidents" element={<Protected><Incidents /></Protected>} />
          <Route path="/services" element={<Services />} />
          <Route path="/insurance" element={<Protected><Insurance /></Protected>} />
          <Route path="/damage-assessment" element={<Protected><DamageAssessment /></Protected>} />
          <Route path="/login" element={<Login />} />
          <Route path="/help" element={<Protected><Help /></Protected>} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
      <Assistant />
    </>
  )
}

import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { api } from '../api.js'
import { useAuth } from './Auth.jsx'
import { useToast } from './Toast.jsx'

const Ctx = createContext(null)
const numberFrom = value => Number.parseFloat(String(value || '').replace(/[^\d.]/g, '')) || 0
const formatDate = value => {
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString()
}

const mapIncident = incident => ({
  ...incident,
  loc: incident.location,
  d: `${incident.date} ${incident.time}`,
  sev: incident.severity,
  sp: numberFrom(incident.speed),
  lim: numberFrom(incident.speed_limit),
  st: incident.status,
  simulated: true,
  real: false,
})

const mapPolicy = policy => ({
  ...policy,
  prov: policy.provider,
  no: policy.policy_number,
  exp: policy.expiry_date,
  cov: policy.coverage_type,
  veh: policy.vehicle_type,
})

const mapRequest = request => ({
  ...request,
  type: request.assistance_type,
  createdAt: formatDate(request.created_at),
})

export function DemoDataProvider({ children }) {
  const { token } = useAuth()
  const toast = useToast()
  const [incidents, setIncidents] = useState([])
  const [policies, setPolicies] = useState([])
  const [contacts, setContacts] = useState([])
  const [sosRequests, setSosRequests] = useState([])
  const [assistanceRequests, setAssistanceRequests] = useState([])
  const [dashboard, setDashboard] = useState(null)
  const [loading, setLoading] = useState(false)

  const refresh = useCallback(async () => {
    if (!token) {
      setIncidents([])
      setPolicies([])
      setContacts([])
      setSosRequests([])
      setAssistanceRequests([])
      setDashboard(null)
      setLoading(false)
      return
    }

    setLoading(true)
    try {
      const [incidentData, policyData, contactData, sosData, assistanceData, dashboardData] = await Promise.all([
        api.incidents.list(),
        api.insurance.list(),
        api.contacts.list(),
        api.sos.list(),
        api.assistance.list(),
        api.dashboard(),
      ])
      setIncidents((incidentData.items || []).map(mapIncident))
      setPolicies(policyData.map(mapPolicy))
      setContacts(contactData)
      setSosRequests(sosData.map(mapRequest))
      setAssistanceRequests(assistanceData.map(mapRequest))
      setDashboard(dashboardData)
    } finally {
      setLoading(false)
    }
  }, [token])

  useEffect(() => {
    refresh().catch(error => toast(`Could not load your account data: ${error.message}`))
  }, [refresh, toast])

  return (
    <Ctx.Provider value={{
      incidents, policies, contacts, sosRequests, assistanceRequests, dashboard, loading, refresh,
    }}>
      {children}
    </Ctx.Provider>
  )
}

export const useDemoData = () => {
  const value = useContext(Ctx)
  if (!value) throw new Error('useDemoData must be used inside DemoDataProvider')
  return value
}

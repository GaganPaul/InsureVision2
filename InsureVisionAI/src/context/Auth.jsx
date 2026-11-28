import { createContext, useContext, useEffect, useState } from 'react'
import { api, getAccessToken, setAccessToken } from '../api.js'
import { useToast } from './Toast.jsx'

const Ctx = createContext({ user: null, token: null, loading: false, signIn() {}, signOut() {} })
export const useAuth = () => useContext(Ctx)

export function AuthProvider({ children }) {
  const [token, setToken] = useState(getAccessToken)
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(Boolean(getAccessToken()))
  const toast = useToast()

  useEffect(() => {
    let active = true
    if (!token) {
      setUser(null)
      setLoading(false)
      return () => { active = false }
    }
    setLoading(true)
    api.auth.me().then(profile => {
      if (active) setUser(profile)
    }).catch(error => {
      if (!active) return
      if (error.status === 401) {
        setAccessToken(null)
        setToken(null)
        setUser(null)
      } else {
        toast(`Could not verify your session: ${error.message}`)
      }
    }).finally(() => {
      if (active) setLoading(false)
    })
    return () => { active = false }
  }, [token, toast])

  const signIn = (accessToken, profile) => {
    setAccessToken(accessToken)
    setToken(accessToken)
    setUser(profile)
  }

  const signOut = async () => {
    try {
      if (token) await api.auth.logout()
    } finally {
      setAccessToken(null)
      setToken(null)
      setUser(null)
    }
  }

  return <Ctx.Provider value={{ user, token, loading, signIn, signOut }}>{children}</Ctx.Provider>
}

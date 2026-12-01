import {
  createContext,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from 'react'
import {
  getStoredToken,
  rpcCall,
  setStoredToken,
} from '../services/rpcClient'

export interface User {
  id: string
  name: string
  email: string
  created_at?: string
}

interface AuthResponse {
  user: User
  access_token: string
  token_type: string
}

interface AuthContextValue {
  user: User | null
  loading: boolean
  login: (email: string, password: string) => Promise<void>
  register: (name: string, email: string, password: string) => Promise<void>
  logout: () => void
  refreshProfile: () => Promise<void>
}

const AuthContext = createContext<AuthContextValue | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [loading, setLoading] = useState(true)

  async function refreshProfile() {
    const profile = await rpcCall<User>('me', {})
    setUser(profile)
  }

  useEffect(() => {
    const token = getStoredToken()
    if (!token) {
      setLoading(false)
      return
    }

    refreshProfile()
      .catch(() => {
        setStoredToken(null)
        setUser(null)
      })
      .finally(() => setLoading(false))
  }, [])

  async function login(email: string, password: string) {
    const data = await rpcCall<AuthResponse>('login', { email, password })
    setStoredToken(data.access_token)
    setUser(data.user)
  }

  async function register(name: string, email: string, password: string) {
    const data = await rpcCall<AuthResponse>('registrar', {
      name,
      email,
      password,
    })
    setStoredToken(data.access_token)
    setUser(data.user)
  }

  function logout() {
    setStoredToken(null)
    setUser(null)
  }

  return (
    <AuthContext.Provider
      value={{ user, loading, login, register, logout, refreshProfile }}
    >
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) {
    throw new Error('useAuth deve ser usado dentro de AuthProvider')
  }
  return ctx
}
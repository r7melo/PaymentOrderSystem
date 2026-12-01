import { useState } from 'react'
import { AuthProvider, useAuth } from './contexts/AuthContext'
import { DashboardPage } from './pages/DashboardPage'
import { LoginPage } from './pages/LoginPage'
import { RegisterPage } from './pages/RegisterPage'

function AppRoutes() {
  const { user, loading } = useAuth()
  const [authScreen, setAuthScreen] = useState<'login' | 'register'>('login')

  if (loading) {
    return (
      <div className="loading-screen">
        <div className="spinner" />
        <p>Carregando...</p>
      </div>
    )
  }

  if (user) {
    return <DashboardPage />
  }

  return authScreen === 'login' ? (
    <LoginPage onNavigateRegister={() => setAuthScreen('register')} />
  ) : (
    <RegisterPage onNavigateLogin={() => setAuthScreen('login')} />
  )
}

export default function App() {
  return (
    <AuthProvider>
      <AppRoutes />
    </AuthProvider>
  )
}
import { useState, type FormEvent } from 'react'
import { useAuth } from '../contexts/AuthContext'
import { RpcRequestError } from '../services/rpcClient'

interface LoginPageProps {
  onNavigateRegister: () => void
}

export function LoginPage({ onNavigateRegister }: LoginPageProps) {
  const { login } = useAuth()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)

  async function handleSubmit(e: FormEvent) {
    e.preventDefault()
    setError(null)
    setSubmitting(true)

    try {
      await login(email, password)
    } catch (err) {
      if (err instanceof RpcRequestError) {
        setError(err.message)
      } else {
        setError('Não foi possível conectar ao servidor. Tente novamente.')
      }
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="auth-layout">
      <aside className="auth-hero">
        <div className="brand">
          <div className="brand-mark">P</div>
          <span>PaymentOrder</span>
        </div>

        <div className="hero-content">
          <span className="pill">Conta Digital</span>
          <h2>Envie e receba ordens de pagamento com simplicidade.</h2>
          <p>
            Gerencie seu saldo, adicione seus contatos de confiança e realize
            transferências instantâneas em um só lugar.
          </p>

          <ul className="hero-features">
            <li>Transferências diretas entre contatos</li>
            <li>Histórico completo de movimentações</li>
            <li>Proteção de conta e controle de sessão</li>
          </ul>
        </div>

        <div className="hero-footer">
          <span>PaymentOrder © 2026</span>
        </div>
      </aside>

      <main className="auth-panel">
        <div className="auth-box">
          <div className="auth-header">
            <h1>Entrar na sua conta</h1>
            <p>Informe seu e-mail e senha para continuar.</p>
          </div>

          <form onSubmit={handleSubmit} className="auth-form">
            <div className="field">
              <label htmlFor="login-email">E-mail</label>
              <input
                id="login-email"
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="nome@dominio.com"
                autoComplete="email"
                required
              />
            </div>

            <div className="field">
              <label htmlFor="login-password">Senha</label>
              <input
                id="login-password"
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••"
                autoComplete="current-password"
                required
              />
            </div>

            {error && <div className="alert-error">{error}</div>}

            <button type="submit" className="btn-primary" disabled={submitting}>
              {submitting ? 'Entrando...' : 'Entrar'}
            </button>
          </form>

          <div className="auth-switch">
            <span>Ainda não tem uma conta?</span>
            <button type="button" className="btn-link" onClick={onNavigateRegister}>
              Criar conta
            </button>
          </div>
        </div>
      </main>
    </div>
  )
}
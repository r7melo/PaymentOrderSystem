import { useState, type FormEvent } from 'react'
import { useAuth } from '../contexts/AuthContext'
import { RpcRequestError } from '../services/rpcClient'

interface RegisterPageProps {
  onNavigateLogin: () => void
}

export function RegisterPage({ onNavigateLogin }: RegisterPageProps) {
  const { register } = useAuth()
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)

  async function handleSubmit(e: FormEvent) {
    e.preventDefault()
    setError(null)

    if (password !== confirmPassword) {
      setError('As senhas digitadas não coincidem.')
      return
    }

    setSubmitting(true)
    try {
      await register(name, email, password)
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
          <span className="pill">Abertura de Conta</span>
          <h2>Comece a movimentar seu dinheiro em poucos segundos.</h2>
          <p>
            Cadastre-se gratuitamente para ter acesso à sua carteira digital e
            conectar-se com outros usuários da plataforma.
          </p>

          <ul className="hero-features">
            <li>Cadastro rápido sem burocracia</li>
            <li>Carteira digital pronta para uso</li>
            <li>Rede de contatos para envios rápidos</li>
          </ul>
        </div>

        <div className="hero-footer">
          <span>PaymentOrder © 2026</span>
        </div>
      </aside>

      <main className="auth-panel">
        <div className="auth-box">
          <div className="auth-header">
            <h1>Criar nova conta</h1>
            <p>Preencha seus dados abaixo para começar.</p>
          </div>

          <form onSubmit={handleSubmit} className="auth-form">
            <div className="field">
              <label htmlFor="reg-name">Nome completo</label>
              <input
                id="reg-name"
                type="text"
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="Ex: Antônio Romário"
                minLength={2}
                required
              />
            </div>

            <div className="field">
              <label htmlFor="reg-email">E-mail</label>
              <input
                id="reg-email"
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="nome@dominio.com"
                autoComplete="email"
                required
              />
            </div>

            <div className="field-row">
              <div className="field">
                <label htmlFor="reg-password">Senha</label>
                <input
                  id="reg-password"
                  type="password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Mín. 6 caracteres"
                  minLength={6}
                  required
                />
              </div>

              <div className="field">
                <label htmlFor="reg-confirm">Confirmar senha</label>
                <input
                  id="reg-confirm"
                  type="password"
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  placeholder="Repita a senha"
                  minLength={6}
                  required
                />
              </div>
            </div>

            {error && <div className="alert-error">{error}</div>}

            <button type="submit" className="btn-primary" disabled={submitting}>
              {submitting ? 'Criando conta...' : 'Criar minha conta'}
            </button>
          </form>

          <div className="auth-switch">
            <span>Já possui uma conta?</span>
            <button type="button" className="btn-link" onClick={onNavigateLogin}>
              Fazer login
            </button>
          </div>
        </div>
      </main>
    </div>
  )
}
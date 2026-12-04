import { type FormEvent, useCallback, useEffect, useState } from 'react'
import { useAuth } from '../contexts/AuthContext'
import { rpcCall, RpcRequestError } from '../services/rpcClient'

type NavSection = 'overview' | 'deposit' | 'transfers' | 'profile'

interface BalanceResult {
  email?: string
  balance: number
  updated_at?: string
}

interface TransferItem {
  id: string | number
  sender: string
  recipient: string
  amount: number
  status: string
  created_at?: string
}

export function DashboardPage() {
  const { user, logout } = useAuth()
  const [activeNav, setActiveNav] = useState<NavSection>('overview')

  // Saldo e extrato
  const [balance, setBalance] = useState<number>(0)
  const [transfers, setTransfers] = useState<TransferItem[]>([])
  const [loadingData, setLoadingData] = useState(false)

  // Depósito
  const [depositAmount, setDepositAmount] = useState('')
  const [depositing, setDepositing] = useState(false)

  // Transferência
  const [recipientEmail, setRecipientEmail] = useState('')
  const [transferAmount, setTransferAmount] = useState('')
  const [transferring, setTransferring] = useState(false)

  // Feedback
  const [toast, setToast] = useState<string | null>(null)
  const [errorMsg, setErrorMsg] = useState<string | null>(null)

  const initials = (user?.name || 'U')
    .split(' ')
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0].toUpperCase())
    .join('')

  const formatBRL = (value: number) =>
    Number(value || 0).toLocaleString('pt-BR', {
      style: 'currency',
      currency: 'BRL',
    })

  const getErrorMessage = (err: unknown, fallback: string) => {
    if (err instanceof RpcRequestError) return err.message
    if (err instanceof Error) return err.message
    return fallback
  }

  const loadAccountData = useCallback(async () => {
    if (!user?.email) return
    setLoadingData(true)
    setErrorMsg(null)

    const [saldoResult, extratoResult] = await Promise.allSettled([
      rpcCall<BalanceResult>('consultar-saldo', { email: user.email }),
      rpcCall<TransferItem[] | { transfers: TransferItem[] }>(
        'listar-transferencias',
        {},
      ),
    ])

    if (saldoResult.status === 'fulfilled') {
      setBalance(Number(saldoResult.value?.balance ?? 0))
    } else {
      setErrorMsg(
        getErrorMessage(
          saldoResult.reason,
          'Não foi possível consultar o saldo.',
        ),
      )
    }

    if (extratoResult.status === 'fulfilled') {
      const raw = extratoResult.value
      const list = Array.isArray(raw)
        ? raw
        : Array.isArray(raw?.transfers)
          ? raw.transfers
          : []
      setTransfers(list)
    } else if (saldoResult.status === 'fulfilled') {
      setErrorMsg(
        getErrorMessage(
          extratoResult.reason,
          'Não foi possível carregar o extrato.',
        ),
      )
    }

    setLoadingData(false)
  }, [user?.email])

  useEffect(() => {
    loadAccountData()
  }, [loadAccountData])

  async function handleDeposit(e: FormEvent) {
    e.preventDefault()
    if (!user?.email) return

    const amount = Number(depositAmount)
    if (!amount || amount <= 0) {
      setErrorMsg('Informe um valor válido maior que zero.')
      return
    }

    setDepositing(true)
    setErrorMsg(null)
    setToast(null)

    try {
      await rpcCall('depositar', { email: user.email, amount })
      setDepositAmount('')
      setToast(`Depósito de ${formatBRL(amount)} realizado com sucesso!`)
      await loadAccountData()
      setActiveNav('overview')
    } catch (err) {
      setErrorMsg(getErrorMessage(err, 'Falha ao realizar depósito.'))
    } finally {
      setDepositing(false)
    }
  }

  async function handleTransfer(e: FormEvent) {
    e.preventDefault()

    const to = recipientEmail.trim().toLowerCase()
    const amount = Number(transferAmount)

    if (!to) {
      setErrorMsg('Informe o e-mail do destinatário.')
      return
    }
    if (!amount || amount <= 0) {
      setErrorMsg('Informe um valor válido maior que zero.')
      return
    }
    if (to === user?.email?.toLowerCase()) {
      setErrorMsg('Você não pode transferir para a sua própria conta.')
      return
    }

    setTransferring(true)
    setErrorMsg(null)
    setToast(null)

    try {
      await rpcCall('transferir', { to, amount })
      setRecipientEmail('')
      setTransferAmount('')
      setToast(`Transferência de ${formatBRL(amount)} enviada para ${to}!`)
      await loadAccountData()
    } catch (err) {
      setErrorMsg(getErrorMessage(err, 'Falha ao realizar transferência.'))
    } finally {
      setTransferring(false)
    }
  }

  return (
    <div className="dash-layout">
      {/* Barra Lateral */}
      <aside className="sidebar">
        <div className="sidebar-brand">
          <div className="brand-mark">P</div>
          <div>
            <strong>PaymentOrder</strong>
            <small>Conta Digital</small>
          </div>
        </div>

        <nav className="sidebar-nav">
          <span className="nav-label">MENU</span>

          <button
            type="button"
            className={`nav-item ${activeNav === 'overview' ? 'active' : ''}`}
            onClick={() => setActiveNav('overview')}
          >
            <span className="nav-dot" />
            Início
          </button>

          <button
            type="button"
            className={`nav-item ${activeNav === 'deposit' ? 'active' : ''}`}
            onClick={() => setActiveNav('deposit')}
          >
            <span className="nav-dot" />
            Depositar
          </button>

          <button
            type="button"
            className={`nav-item ${activeNav === 'transfers' ? 'active' : ''}`}
            onClick={() => setActiveNav('transfers')}
          >
            <span className="nav-dot" />
            Transferências e Extrato
          </button>

          <button
            type="button"
            className={`nav-item ${activeNav === 'profile' ? 'active' : ''}`}
            onClick={() => setActiveNav('profile')}
          >
            <span className="nav-dot" />
            Meus Dados
          </button>
        </nav>

        <div className="sidebar-footer">
          <button type="button" className="btn-logout full" onClick={logout}>
            Encerrar sessão
          </button>
        </div>
      </aside>

      {/* Área Principal */}
      <div className="dash-main">
        <header className="topbar">
          <div className="topbar-left">
            <h2>
              {activeNav === 'overview' && 'Resumo da Conta'}
              {activeNav === 'deposit' && 'Depositar'}
              {activeNav === 'transfers' && 'Transferências e Extrato'}
              {activeNav === 'profile' && 'Meus Dados'}
            </h2>
            <span className="topbar-sub">
              Bem-vindo, <strong>{user?.name}</strong>
            </span>
          </div>

          <div className="topbar-right">
            <div className="user-chip">
              <div className="avatar">{initials}</div>
              <div className="user-chip-info">
                <strong>{user?.name}</strong>
                <small>{user?.email}</small>
              </div>
            </div>
          </div>
        </header>

        <main className="dash-content">
          {toast && (
            <div className="alert-success">
              <span>{toast}</span>
              <button type="button" onClick={() => setToast(null)}>
                ×
              </button>
            </div>
          )}

          {errorMsg && (
            <div className="alert-error">
              <span>{errorMsg}</span>
              <button type="button" onClick={() => setErrorMsg(null)}>
                ×
              </button>
            </div>
          )}

          {/* INÍCIO */}
          {activeNav === 'overview' && (
            <>
              <section className="kpi-grid">
                <div className="kpi-card highlight">
                  <span className="kpi-title">Saldo em conta</span>
                  <div className="kpi-value">
                    {loadingData ? 'Carregando...' : formatBRL(balance)}
                  </div>
                  <span className="kpi-hint">Disponível para transferências</span>
                </div>

                <div className="kpi-card">
                  <span className="kpi-title">Transferências</span>
                  <div className="kpi-value">{transfers.length}</div>
                  <span className="kpi-hint">Total registrado no extrato</span>
                </div>
              </section>

              <section className="panel-grid">
                <div className="panel-card">
                  <div className="panel-header">
                    <h3>Acesso Rápido</h3>
                  </div>

                  <div className="quick-actions">
                    <button
                      type="button"
                      className="action-tile"
                      onClick={() => setActiveNav('deposit')}
                    >
                      <strong>Depositar</strong>
                      <span>Adicionar saldo à sua conta</span>
                    </button>

                    <button
                      type="button"
                      className="action-tile"
                      onClick={() => setActiveNav('transfers')}
                    >
                      <strong>Nova Transferência</strong>
                      <span>Enviar valor por e-mail</span>
                    </button>
                  </div>
                </div>

                <div className="panel-card">
                  <div className="panel-header">
                    <h3>Últimas Movimentações</h3>
                    <button
                      type="button"
                      className="btn-secondary"
                      onClick={loadAccountData}
                      disabled={loadingData}
                    >
                      {loadingData ? 'Atualizando...' : 'Atualizar'}
                    </button>
                  </div>

                  {transfers.length === 0 ? (
                    <p className="muted-empty">
                      Você ainda não realizou nem recebeu nenhuma transferência.
                    </p>
                  ) : (
                    <div className="detail-list">
                      {transfers.slice(0, 5).map((item) => {
                        const isSent = item.sender === user?.email
                        return (
                          <div key={item.id} className="detail-row">
                            <div>
                              <strong>
                                {isSent
                                  ? `Enviada para ${item.recipient}`
                                  : `Recebida de ${item.sender}`}
                              </strong>
                              <div>
                                <small>{item.status}</small>
                              </div>
                            </div>
                            <strong>
                              {isSent ? '-' : '+'} {formatBRL(item.amount)}
                            </strong>
                          </div>
                        )
                      })}
                    </div>
                  )}
                </div>
              </section>
            </>
          )}

          {/* DEPOSITAR */}
          {activeNav === 'deposit' && (
            <section className="panel-card">
              <div className="panel-header">
                <h3>Realizar Depósito</h3>
              </div>

              <form onSubmit={handleDeposit}>
                <div className="form-group">
                  <label htmlFor="deposit-amount">Valor do depósito (R$)</label>
                  <input
                    id="deposit-amount"
                    type="number"
                    step="0.01"
                    min="0.01"
                    placeholder="Ex: 100.00"
                    value={depositAmount}
                    onChange={(e) => setDepositAmount(e.target.value)}
                    required
                  />
                </div>

                <button
                  type="submit"
                  className="btn-primary"
                  disabled={depositing}
                >
                  {depositing ? 'Processando...' : 'Confirmar Depósito'}
                </button>
              </form>
            </section>
          )}

          {/* TRANSFERÊNCIAS E EXTRATO */}
          {activeNav === 'transfers' && (
            <section className="panel-grid">
              <div className="panel-card">
                <div className="panel-header">
                  <h3>Enviar Transferência</h3>
                </div>

                <form onSubmit={handleTransfer}>
                  <div className="form-group">
                    <label htmlFor="recipient-email">E-mail do destinatário</label>
                    <input
                      id="recipient-email"
                      type="email"
                      placeholder="usuario@exemplo.com"
                      value={recipientEmail}
                      onChange={(e) => setRecipientEmail(e.target.value)}
                      required
                    />
                  </div>

                  <div className="form-group">
                    <label htmlFor="transfer-amount">Valor (R$)</label>
                    <input
                      id="transfer-amount"
                      type="number"
                      step="0.01"
                      min="0.01"
                      placeholder="Ex: 50.00"
                      value={transferAmount}
                      onChange={(e) => setTransferAmount(e.target.value)}
                      required
                    />
                  </div>

                  <button
                    type="submit"
                    className="btn-primary"
                    disabled={transferring}
                  >
                    {transferring ? 'Enviando...' : 'Transferir'}
                  </button>
                </form>
              </div>

              <div className="panel-card">
                <div className="panel-header">
                  <h3>Extrato Completo</h3>
                  <button
                    type="button"
                    className="btn-secondary"
                    onClick={loadAccountData}
                    disabled={loadingData}
                  >
                    {loadingData ? 'Atualizando...' : 'Atualizar'}
                  </button>
                </div>

                {transfers.length === 0 ? (
                  <p className="muted-empty">Nenhuma transferência encontrada.</p>
                ) : (
                  <div className="detail-list">
                    {transfers.map((item) => {
                      const isSent = item.sender === user?.email
                      return (
                        <div key={item.id} className="detail-row">
                          <div>
                            <strong>
                              {isSent
                                ? `Para: ${item.recipient}`
                                : `De: ${item.sender}`}
                            </strong>
                            <div>
                              <small>
                                Status: {item.status}
                                {item.created_at
                                  ? ` • ${new Date(item.created_at).toLocaleString('pt-BR')}`
                                  : ''}
                              </small>
                            </div>
                          </div>
                          <strong>
                            {isSent ? '-' : '+'} {formatBRL(item.amount)}
                          </strong>
                        </div>
                      )
                    })}
                  </div>
                )}
              </div>
            </section>
          )}

          {/* MEUS DADOS */}
          {activeNav === 'profile' && (
            <section className="panel-card">
              <div className="panel-header">
                <h3>Informações Pessoais</h3>
              </div>

              <div className="detail-list">
                <div className="detail-row">
                  <span>Nome completo</span>
                  <strong>{user?.name}</strong>
                </div>
                <div className="detail-row">
                  <span>E-mail cadastrado</span>
                  <strong>{user?.email}</strong>
                </div>
                {user?.created_at && (
                  <div className="detail-row">
                    <span>Membro desde</span>
                    <span>
                      {new Date(user.created_at).toLocaleDateString('pt-BR')}
                    </span>
                  </div>
                )}
              </div>
            </section>
          )}
        </main>
      </div>
    </div>
  )
}
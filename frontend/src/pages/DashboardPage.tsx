import { useState } from 'react'
import { useAuth } from '../contexts/AuthContext'

type NavSection = 'overview' | 'transfers' | 'friends' | 'profile' | 'status'

export function DashboardPage() {
  const { user, logout, refreshProfile } = useAuth()
  const [activeNav, setActiveNav] = useState<NavSection>('overview')
  const [syncing, setSyncing] = useState(false)
  const [latencyMs, setLatencyMs] = useState<number | null>(null)
  const [toast, setToast] = useState<string | null>(null)

  const initials = (user?.name || 'U')
    .split(' ')
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0].toUpperCase())
    .join('')

  async function handleRefreshProfile() {
    setSyncing(true)
    setToast(null)
    const start = performance.now()
    try {
      await refreshProfile()
      setLatencyMs(Math.round(performance.now() - start))
      setToast('Dados da conta atualizados.')
    } finally {
      setSyncing(false)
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
          <span className="nav-label">NAVEGAÇÃO</span>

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
            className={`nav-item ${activeNav === 'transfers' ? 'active' : ''}`}
            onClick={() => setActiveNav('transfers')}
          >
            <span className="nav-dot" />
            Transferências
          </button>

          <button
            type="button"
            className={`nav-item ${activeNav === 'friends' ? 'active' : ''}`}
            onClick={() => setActiveNav('friends')}
          >
            <span className="nav-dot" />
            Contatos
          </button>

          <span className="nav-label">CONTA</span>

          <button
            type="button"
            className={`nav-item ${activeNav === 'profile' ? 'active' : ''}`}
            onClick={() => setActiveNav('profile')}
          >
            <span className="nav-dot" />
            Meus Dados
          </button>

          <button
            type="button"
            className={`nav-item ${activeNav === 'status' ? 'active' : ''}`}
            onClick={() => setActiveNav('status')}
          >
            <span className="nav-dot" />
            Status do Sistema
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
        {/* Barra Superior */}
        <header className="topbar">
          <div className="topbar-left">
            <h2>
              {activeNav === 'overview' && 'Resumo da Conta'}
              {activeNav === 'transfers' && 'Transferências'}
              {activeNav === 'friends' && 'Meus Contatos'}
              {activeNav === 'profile' && 'Meus Dados'}
              {activeNav === 'status' && 'Status dos Serviços'}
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

        {/* Conteúdo */}
        <main className="dash-content">
          {toast && (
            <div className="alert-success">
              <span>{toast}</span>
              <button type="button" onClick={() => setToast(null)}>
                ×
              </button>
            </div>
          )}

          {activeNav === 'overview' && (
            <>
              <section className="kpi-grid">
                <div className="kpi-card highlight">
                  <span className="kpi-title">Saldo em conta</span>
                  <div className="kpi-value">R$ 0,00</div>
                  <span className="kpi-hint">Disponível para transferências</span>
                </div>

                <div className="kpi-card">
                  <span className="kpi-title">Contatos ativos</span>
                  <div className="kpi-value">0</div>
                  <span className="kpi-hint">Nenhum contato adicionado</span>
                </div>

                <div className="kpi-card">
                  <span className="kpi-title">Ordens neste mês</span>
                  <div className="kpi-value">0</div>
                  <span className="kpi-hint">Nenhuma movimentação recente</span>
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
                      onClick={() => setActiveNav('transfers')}
                    >
                      <strong>Nova Transferência</strong>
                      <span>Enviar valor para um contato</span>
                    </button>

                    <button
                      type="button"
                      className="action-tile"
                      onClick={() => setActiveNav('friends')}
                    >
                      <strong>Adicionar Contato</strong>
                      <span>Buscar usuário por e-mail</span>
                    </button>
                  </div>
                </div>

                <div className="panel-card">
                  <div className="panel-header">
                    <h3>Últimas Movimentações</h3>
                  </div>
                  <p className="muted-empty">
                    Você ainda não realizou nem recebeu nenhuma ordem de pagamento.
                  </p>
                </div>
              </section>
            </>
          )}

          {activeNav === 'profile' && (
            <section className="panel-card">
              <div className="panel-header">
                <h3>Informações Pessoais</h3>
                <button
                  type="button"
                  className="btn-secondary"
                  onClick={handleRefreshProfile}
                  disabled={syncing}
                >
                  {syncing ? 'Atualizando...' : 'Atualizar dados'}
                </button>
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

          {activeNav === 'transfers' && (
            <section className="empty-module">
              <h3>Nenhuma transferência realizada</h3>
              <p>
                Quando o módulo de carteira e ordens estiver ativo, você poderá
                enviar e acompanhar suas transferências por aqui.
              </p>
            </section>
          )}

          {activeNav === 'friends' && (
            <section className="empty-module">
              <h3>Sua lista de contatos está vazia</h3>
              <p>
                Adicione amigos para enviar ordens de pagamento diretamente sem
                precisar digitar dados bancários.
              </p>
            </section>
          )}

          {/* Página isolada para diagnósticos de infraestrutura */}
          {activeNav === 'status' && (
            <section className="panel-card">
              <div className="panel-header">
                <h3>Diagnóstico de Serviços</h3>
                <button
                  type="button"
                  className="btn-secondary"
                  onClick={handleRefreshProfile}
                  disabled={syncing}
                >
                  {syncing ? 'Testando...' : 'Testar latência (cmd.me)'}
                </button>
              </div>

              <div className="detail-list">
                <div className="detail-row">
                  <span>API Gateway (JSON-RPC 2.0)</span>
                  <span className="status-pill online">Operacional</span>
                </div>
                <div className="detail-row">
                  <span>Serviço de Autenticação (auth_service)</span>
                  <span className="status-pill online">Operacional</span>
                </div>
                <div className="detail-row">
                  <span>Serviço de Contas (account_service)</span>
                  <span className="status-pill pending">Não implantado</span>
                </div>
                <div className="detail-row">
                  <span>Serviço de Pagamentos (payment_service)</span>
                  <span className="status-pill pending">Não implantado</span>
                </div>
                <div className="detail-row">
                  <span>ID da Sessão (UUID)</span>
                  <code>{user?.id}</code>
                </div>
                {latencyMs !== null && (
                  <div className="detail-row">
                    <span>Tempo de resposta ponta a ponta</span>
                    <code>{latencyMs} ms</code>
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
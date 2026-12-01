import { useEffect, useState, type FormEvent } from 'react'
import { rpcCall, RpcRequestError } from '../services/rpcClient'

interface RelationshipItem {
  id: string
  requester_email: string
  addressee_email: string
  contact_email: string
  direction: 'INCOMING' | 'OUTGOING'
  status: 'PENDING' | 'ACCEPTED' | 'REJECTED'
  created_at: string
  updated_at: string
}

export function ContactsSection() {
  const [targetEmail, setTargetEmail] = useState('')
  const [activeContacts, setActiveContacts] = useState<RelationshipItem[]>([])
  const [incoming, setIncoming] = useState<RelationshipItem[]>([])
  const [outgoing, setOutgoing] = useState<RelationshipItem[]>([])
  const [loading, setLoading] = useState(true)
  const [submitting, setSubmitting] = useState(false)
  const [actingId, setActingId] = useState<string | null>(null)
  const [feedback, setFeedback] = useState<{ type: 'ok' | 'err'; text: string } | null>(null)

  async function loadRelationships() {
    setLoading(true)
    try {
      const [acceptedList, incomingList, outgoingList] = await Promise.all([
        rpcCall<RelationshipItem[]>('listar-vinculos', { status: 'ACCEPTED' }),
        rpcCall<RelationshipItem[]>('listar-vinculos', { status: 'PENDING_INCOMING' }),
        rpcCall<RelationshipItem[]>('listar-vinculos', { status: 'PENDING_OUTGOING' }),
      ])
      setActiveContacts(acceptedList)
      setIncoming(incomingList)
      setOutgoing(outgoingList)
    } catch (err) {
      const message =
        err instanceof RpcRequestError ? err.message : 'Não foi possível carregar os vínculos.'
      setFeedback({ type: 'err', text: message })
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadRelationships()
  }, [])

  async function handleInviteSubmit(e: FormEvent) {
    e.preventDefault()
    const normalized = targetEmail.trim().toLowerCase()
    if (!normalized) return

    setFeedback(null)
    setSubmitting(true)
    try {
      await rpcCall('solicitar-vinculo', { target_email: normalized })
      setTargetEmail('')
      setFeedback({ type: 'ok', text: `Convite enviado para ${normalized}.` })
      await loadRelationships()
    } catch (err) {
      const message =
        err instanceof RpcRequestError ? err.message : 'Falha ao enviar solicitação de vínculo.'
      setFeedback({ type: 'err', text: message })
    } finally {
      setSubmitting(false)
    }
  }

  async function handleRespond(relationshipId: string, accept: boolean) {
    setFeedback(null)
    setActingId(relationshipId)
    try {
      await rpcCall('responder-vinculo', {
        relationship_id: relationshipId,
        accept,
      })
      setFeedback({
        type: 'ok',
        text: accept ? 'Vínculo aceito com sucesso.' : 'Solicitação recusada.',
      })
      await loadRelationships()
    } catch (err) {
      const message =
        err instanceof RpcRequestError ? err.message : 'Falha ao responder solicitação.'
      setFeedback({ type: 'err', text: message })
    } finally {
      setActingId(null)
    }
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
      {feedback && (
        <div className={feedback.type === 'ok' ? 'alert-success' : 'alert-error'}>
          <span>{feedback.text}</span>
        </div>
      )}

      <section className="panel-card">
        <div className="panel-header">
          <h3>Solicitar Novo Vínculo</h3>
        </div>
        <form onSubmit={handleInviteSubmit} style={{ display: 'flex', gap: '0.75rem' }}>
          <input
            type="email"
            value={targetEmail}
            onChange={(e) => setTargetEmail(e.target.value)}
            placeholder="E-mail do contato (ex: amigo@ufc.br)"
            required
            style={{
              flex: 1,
              padding: '0.7rem 0.9rem',
              borderRadius: '10px',
              border: '1px solid var(--border-light)',
              background: 'var(--bg-app)',
              color: 'var(--text-primary)',
            }}
          />
          <button
            type="submit"
            className="btn-primary"
            style={{ marginTop: 0 }}
            disabled={submitting}
          >
            {submitting ? 'Enviando...' : 'Solicitar vínculo'}
          </button>
        </form>
      </section>

      {incoming.length > 0 && (
        <section className="panel-card">
          <div className="panel-header">
            <h3>Solicitações Recebidas ({incoming.length})</h3>
          </div>
          <div className="detail-list">
            {incoming.map((item) => (
              <div key={item.id} className="detail-row">
                <div>
                  <strong>{item.requester_email}</strong>
                  <div style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>
                    Pendente desde {new Date(item.created_at).toLocaleString('pt-BR')}
                  </div>
                </div>
                <div style={{ display: 'flex', gap: '0.5rem' }}>
                  <button
                    type="button"
                    className="btn-primary"
                    style={{ marginTop: 0, padding: '0.45rem 0.85rem', fontSize: '0.82rem' }}
                    disabled={actingId === item.id}
                    onClick={() => handleRespond(item.id, true)}
                  >
                    Aceitar
                  </button>
                  <button
                    type="button"
                    className="btn-logout"
                    disabled={actingId === item.id}
                    onClick={() => handleRespond(item.id, false)}
                  >
                    Recusar
                  </button>
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      <section className="panel-grid">
        <div className="panel-card">
          <div className="panel-header">
            <h3>Vínculos Ativos ({activeContacts.length})</h3>
            <button
              type="button"
              className="btn-secondary"
              onClick={loadRelationships}
              disabled={loading}
            >
              {loading ? 'Atualizando...' : 'Atualizar'}
            </button>
          </div>
          {activeContacts.length === 0 ? (
            <p className="muted-empty">Nenhum vínculo ativo no momento.</p>
          ) : (
            <div className="detail-list">
              {activeContacts.map((item) => (
                <div key={item.id} className="detail-row">
                  <div>
                    <strong>{item.contact_email}</strong>
                    <div style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>
                      {item.direction === 'OUTGOING' ? 'Enviado por você' : 'Recebido por você'}
                    </div>
                  </div>
                  <span className="status-pill online">ACCEPTED</span>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="panel-card">
          <div className="panel-header">
            <h3>Solicitações Enviadas ({outgoing.length})</h3>
          </div>
          {outgoing.length === 0 ? (
            <p className="muted-empty">Nenhuma solicitação pendente de resposta.</p>
          ) : (
            <div className="detail-list">
              {outgoing.map((item) => (
                <div key={item.id} className="detail-row">
                  <div>
                    <strong>{item.addressee_email}</strong>
                    <div style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>
                      Aguardando resposta do destinatário
                    </div>
                  </div>
                  <span className="status-pill pending">PENDING</span>
                </div>
              ))}
            </div>
          )}
        </div>
      </section>
    </div>
  )
}
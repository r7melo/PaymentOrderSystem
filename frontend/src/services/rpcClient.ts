export interface RpcError {
  code: number
  message: string
  data?: unknown
}

interface JsonRpcResponse<T> {
  jsonrpc: '2.0'
  result?: T
  error?: RpcError
  id: number | string | null
}

const TOKEN_KEY = 'pos_access_token'
let requestId = 1

export function getStoredToken(): string | null {
  return localStorage.getItem(TOKEN_KEY)
}

export function setStoredToken(token: string | null): void {
  if (token) {
    localStorage.setItem(TOKEN_KEY, token)
  } else {
    localStorage.removeItem(TOKEN_KEY)
  }
}

export class RpcRequestError extends Error {
  code: number
  data?: unknown

  constructor(code: number, message: string, data?: unknown) {
    super(message)
    this.code = code
    this.data = data
  }
}

export async function rpcCall<TResult = unknown>(
  method: string,
  params: Record<string, unknown> = {},
): Promise<TResult> {
  const token = getStoredToken()
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
  }

  if (token) {
    headers.Authorization = `Bearer ${token}`
  }

  const response = await fetch('/rpc', {
    method: 'POST',
    headers,
    body: JSON.stringify({
      jsonrpc: '2.0',
      method,
      params,
      id: requestId++,
    }),
  })

  if (!response.ok) {
    if (response.status === 401) {
      setStoredToken(null)
    }
    throw new RpcRequestError(
      response.status,
      response.status === 401
        ? 'Sessão expirada ou token inválido.'
        : `Erro HTTP ${response.status} no Gateway.`,
    )
  }

  const payload = (await response.json()) as JsonRpcResponse<TResult>

  if (payload.error) {
    throw new RpcRequestError(
      payload.error.code,
      payload.error.message,
      payload.error.data,
    )
  }

  return payload.result as TResult
}
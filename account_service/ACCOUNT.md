# Documentação JSON-RPC 2.0 — Serviço de Contas (`account_service`)

Especificação dos payloads JSON-RPC 2.0 de entrada e saída trafegados pelo Gateway (`POST /rpc`) e processados pelo `account_service` via RabbitMQ.

## Convenções do Protocolo

* **Versão:** `"jsonrpc": "2.0"`
* **Requisição RPC (espera resposta com o mesmo `id`):** inclui `"id"`, `"method"` e `"params"`.
* **Notificação assíncrona (sem resposta síncrona):** omite `"id"`, mantendo `"method"` e `"params"`.
* **Resposta de sucesso:** contém `"jsonrpc": "2.0"`, `"result"` e o mesmo `"id"` da requisição.
* **Resposta de erro:** contém `"jsonrpc": "2.0"`, `"error"` (`code` e `message`) e o mesmo `"id"` da requisição.
* **Normalização de e-mail:** campos de e-mail são convertidos para minúsculas e sem espaços extras (`strip().lower()`).
* **Valores monetários:** aceitam número ou string decimal positivo maior que `0.00` (arredondado para 2 casas decimais).

---

## Métodos e Eventos Suportados

### 1. `consultar-saldo`

Consulta o saldo atual da conta associada ao e-mail. Se a conta ainda não existir no `account_db`, cria o registro de forma idempotente com saldo `0.00` (*lazy creation*).

**Entrada:**
```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "method": "consultar-saldo",
  "params": {
    "email": "alice.teste@exemplo.com"
  }
}
```

| Campo | Tipo | Obrigatório | Observação |
| :--- | :--- | :--- | :--- |
| `jsonrpc` | `string` | Sim | Valor fixo `"2.0"` |
| `id` | `integer \| string` | Sim | Identificador da requisição RPC |
| `method` | `string` | Sim | `"consultar-saldo"` |
| `params.email` | `string` | Sim | E-mail da conta a ser consultada |

**Saída (sucesso):**
```json
{
  "jsonrpc": "2.0",
  "result": {
    "email": "alice.teste@exemplo.com",
    "balance": 0.0,
    "updated_at": "2026-12-04T17:14:10.574598+00:00"
  },
  "id": 2
}
```

| Campo | Tipo | Observação |
| :--- | :--- | :--- |
| `result.email` | `string` | E-mail normalizado da conta |
| `result.balance` | `number` | Saldo atual da conta |
| `result.updated_at` | `string \| null` | Timestamp ISO 8601 UTC da última atualização |

---

### 2. `creditar-conta`

Adiciona um valor positivo ao saldo da conta. Caso a conta não exista, cria o registro inicial com o valor creditado; se já existir, soma `amount` ao saldo atual.

**Entrada:**
```json
{
  "jsonrpc": "2.0",
  "id": 3,
  "method": "creditar-conta",
  "params": {
    "email": "alice.teste@exemplo.com",
    "amount": 100.0
  }
}
```

| Campo | Tipo | Obrigatório | Observação |
| :--- | :--- | :--- | :--- |
| `jsonrpc` | `string` | Sim | Valor fixo `"2.0"` |
| `id` | `integer \| string` | Sim | Identificador da requisição RPC |
| `method` | `string` | Sim | `"creditar-conta"` |
| `params.email` | `string` | Sim | E-mail da conta que receberá o crédito |
| `params.amount` | `number \| string` | Sim | Valor maior que `0.00` |

**Saída (sucesso):**
```json
{
  "jsonrpc": "2.0",
  "result": {
    "email": "alice.teste@exemplo.com",
    "balance": 100.0,
    "updated_at": "2026-12-04T17:20:00.123456+00:00"
  },
  "id": 3
}
```

| Campo | Tipo | Observação |
| :--- | :--- | :--- |
| `result.email` | `string` | E-mail normalizado da conta |
| `result.balance` | `number` | Novo saldo após o crédito |
| `result.updated_at` | `string` | Timestamp ISO 8601 UTC da atualização |

---

### 3. `movimentar-saldo`

Transfere um valor entre conta de origem e conta de destino de forma atômica, exigindo que `sender` e `recipient` sejam distintos e que `sender` possua saldo suficiente.

**Entrada:**
```json
{
  "jsonrpc": "2.0",
  "id": 4,
  "method": "movimentar-saldo",
  "params": {
    "sender": "alice.teste@exemplo.com",
    "recipient": "bob.teste@exemplo.com",
    "amount": 25.0
  }
}
```

| Campo | Tipo | Obrigatório | Observação |
| :--- | :--- | :--- | :--- |
| `jsonrpc` | `string` | Sim | Valor fixo `"2.0"` |
| `id` | `integer \| string` | Sim | Identificador da requisição RPC |
| `method` | `string` | Sim | `"movimentar-saldo"` |
| `params.sender` | `string` | Sim | E-mail da conta de origem (também aceito via `"from"` no handler) |
| `params.recipient` | `string` | Sim | E-mail da conta de destino (também aceito via `"to"` no handler; deve diferir de `sender`) |
| `params.amount` | `number \| string` | Sim | Valor maior que `0.00` |

**Saída (sucesso):**
```json
{
  "jsonrpc": "2.0",
  "result": {
    "sender": "alice.teste@exemplo.com",
    "recipient": "bob.teste@exemplo.com",
    "amount": 25.0,
    "sender_balance": 75.0,
    "recipient_balance": 125.0,
    "status": "completed"
  },
  "id": 4
}
```

| Campo | Tipo | Observação |
| :--- | :--- | :--- |
| `result.sender` | `string` | E-mail normalizado da conta de origem |
| `result.recipient` | `string` | E-mail normalizado da conta de destino |
| `result.amount` | `number` | Valor transferido |
| `result.sender_balance` | `number` | Saldo final da conta de origem |
| `result.recipient_balance` | `number` | Saldo final da conta de destino |
| `result.status` | `string` | Status da operação (`"completed"`) |

---

### 4. `user.registered` (Evento / Notificação)

Cria a conta inicial com saldo `0.00` de forma idempotente quando um novo usuário é registrado. Por ser uma notificação JSON-RPC 2.0, não envia o campo `"id"`.

**Entrada:**
```json
{
  "jsonrpc": "2.0",
  "method": "user.registered",
  "params": {
    "email": "carol.teste@exemplo.com"
  }
}
```

| Campo | Tipo | Obrigatório | Observação |
| :--- | :--- | :--- | :--- |
| `jsonrpc` | `string` | Sim | Valor fixo `"2.0"` |
| `method` | `string` | Sim | `"user.registered"` |
| `params.email` | `string` | Sim | E-mail do usuário recém-cadastrado |

**Saída:**
* **Via Gateway (Notification sem `id`):** não retorna resposta síncrona (`HTTP 204` / `None`).
* **Retorno interno do handler no worker:**
  ```json
  {
    "email": "carol.teste@exemplo.com",
    "created": true
  }
  ```
  *(Caso `"email"` não seja informado ou esteja vazio, o handler retorna `{"ignored": true, "reason": "missing_email"}`.)*

---

## Padrão de Saída de Erro (JSON-RPC 2.0)

Quando ocorre falha de validação de negócio ou erro de protocolo, o serviço retorna o envelope padrão de erro:

```json
{
  "jsonrpc": "2.0",
  "error": {
    "code": -32000,
    "message": "Saldo insuficiente para transferência."
  },
  "id": 4
}
```

| Código | Significado | Exemplos de `message` |
| :--- | :--- | :--- |
| `-32000` | Erro de validação / regra de negócio | `"E-mail é obrigatório."`, `"Valor monetário inválido."`, `"Valor deve ser maior que zero."`, `"Conta de origem e destino não podem ser iguais."`, `"Saldo insuficiente para transferência."` |
| `-32601` | Método não encontrado | `"Method not found: '<metodo>' não suportado pelo account_service."` |
| `-32603` | Erro interno do servidor | `"Erro interno no account_service."` |
# Documentação JSON-RPC 2.0 — Serviço de Depósitos (`deposit_service`)

Especificação dos payloads JSON-RPC 2.0 de entrada e saída trafegados pelo Gateway (`POST /rpc`) e processados pelo `deposit_service` via RabbitMQ, além do evento publicado ao concluir um depósito.

## Convenções do Protocolo

* **Versão:** `"jsonrpc": "2.0"`
* **Requisição RPC (espera resposta com o mesmo `id`):** inclui `"id"`, `"method"` e `"params"`.
* **Resposta de sucesso:** contém `"jsonrpc": "2.0"`, `"result"` e o mesmo `"id"` da requisição.
* **Resposta de erro:** contém `"jsonrpc": "2.0"`, `"error"` (`code` e `message`) e o mesmo `"id"` da requisição.
* **Autenticação:** o método exige JWT (`Authorization: Bearer <token>`). O Gateway decodifica o token e repassa `user_id` e `user_email` nos **headers** da mensagem. O `deposit_service` usa **somente** o e-mail do token; qualquer `email` enviado em `params` é ignorado.
* **Normalização de e-mail:** convertido para minúsculas e sem espaços extras (`strip().lower()`).
* **Valores monetários:** aceitam número ou string decimal maior que `0.00` (arredondado para 2 casas decimais).

---

## Métodos Suportados

### 1. `depositar`

Registra um depósito para o usuário autenticado e credita o valor na conta dele. Fluxo interno:

1. Valida o `amount` e lê o e-mail do token.
2. Grava o depósito em `deposits` com status `pending`.
3. Chama `cmd.creditar-conta` no `account_service` (túnel interno síncrono), enviando o `deposit_id` como `dep_id`.
4. Atualiza o status para `completed` e publica o evento `deposit.completed`.

**Entrada:**
```json
{
  "jsonrpc": "2.0",
  "id": 3,
  "method": "depositar",
  "params": {
    "amount": 50.0
  }
}
```

| Campo | Tipo | Obrigatório | Observação |
| :--- | :--- | :--- | :--- |
| `jsonrpc` | `string` | Sim | Valor fixo `"2.0"` |
| `id` | `integer \| string` | Sim | Identificador da requisição RPC |
| `method` | `string` | Sim | `"depositar"` |
| `params.amount` | `number \| string` | Sim | Valor maior que `0.00` |

**Saída (sucesso):**
```json
{
  "jsonrpc": "2.0",
  "result": {
    "deposit_id": "6dab345b-ed8b-498d-84c6-3bd005dd56ff",
    "email": "teste@teste.com",
    "amount": 50.0,
    "status": "completed",
    "balance": 50.0,
    "created_at": "2026-12-06T20:41:47.645472+00:00"
  },
  "id": 3
}
```

| Campo | Tipo | Observação |
| :--- | :--- | :--- |
| `result.deposit_id` | `string` | UUID do depósito (também enviado ao `account_service` como `dep_id`) |
| `result.email` | `string` | E-mail normalizado, vindo do token |
| `result.amount` | `number` | Valor depositado |
| `result.status` | `string` | `"completed"` |
| `result.balance` | `number \| null` | Novo saldo da conta, devolvido pelo `account_service` |
| `result.created_at` | `string` | Timestamp ISO 8601 UTC da criação do depósito |

---

## Evento Publicado

### `deposit.completed`

Publicado depois que a conta foi creditada e o depósito marcado como `completed`. Ninguém consome esse evento hoje.

* **Fila:** `deposit.completed` (default exchange, `routing_key` igual ao nome da fila), durável, com `x-message-ttl` de 3.600.000 ms (1 hora) e `x-max-length` de 10.000. O limite evita acúmulo de mensagens enquanto não há consumidor.
* **Mensagem:** persistente, `content_type` `application/json`, header `event: "deposit.completed"` e `message_id` único.
* **Falha ao publicar:** não desfaz o depósito (a conta já foi creditada). O erro vai apenas para o log do serviço.

**Payload:**
```json
{
  "deposit_id": "6dab345b-ed8b-498d-84c6-3bd005dd56ff",
  "email": "teste@teste.com",
  "amount": "50.00",
  "created_at": "2026-12-06T20:41:47.645472+00:00"
}
```

| Campo | Tipo | Observação |
| :--- | :--- | :--- |
| `deposit_id` | `string` | UUID do depósito |
| `email` | `string` | E-mail normalizado |
| `amount` | `string` | Valor com 2 casas decimais, como **string** (diferente do `result` de `depositar`, que é número) |
| `created_at` | `string` | Timestamp ISO 8601 UTC |

> **Para quem for consumir:** declare a fila com os mesmos argumentos (`x-message-ttl: 3600000`, `x-max-length: 10000`) ou use declaração passiva. Declarar com argumentos diferentes faz o RabbitMQ rejeitar a declaração (`PRECONDITION_FAILED`) e fechar o canal.

---

## Chamada Interna: `cmd.creditar-conta` (account_service)

O `deposit_service` chama este método do `account_service` para efetivar o crédito.

```json
{
  "email": "teste@teste.com",
  "amount": "50.00",
  "dep_id": "6dab345b-ed8b-498d-84c6-3bd005dd56ff"
}
```

* Headers repassados: `method`, `user_email` e, quando existir, `user_id`.
* Antes de publicar, o serviço verifica se a fila `cmd.creditar-conta` tem consumidor ativo. Se não tiver, falha imediatamente (ver `-32000` abaixo).
* Prazo de resposta: `RPC_TIMEOUT` (padrão 3 s, menor que o timeout de 5 s do Gateway, para o `deposit_service` responder primeiro). A mensagem expira na fila no mesmo prazo.

---

## Estados do Depósito (`deposits.status`)

| Status | Significado |
| :--- | :--- |
| `pending` | Registrado, mas o resultado do crédito é desconhecido (sem resposta no prazo). Pode ter sido ou não creditado; exige conciliação. |
| `completed` | A conta foi creditada com sucesso. |
| `failed` | A conta **não** foi creditada (o `account_service` respondeu erro ou não tem worker ativo). |

Depósitos recusados na validação (valor inválido, sem token) **não** chegam a ser gravados.

---

## Padrão de Saída de Erro (JSON-RPC 2.0)

```json
{
  "jsonrpc": "2.0",
  "error": {
    "code": -32000,
    "message": "Valor deve ser maior que zero."
  },
  "id": 3
}
```

| Código | Significado | Exemplos de `message` | Estado do depósito |
| :--- | :--- | :--- | :--- |
| `-32000` | Validação ou falha definitiva no crédito | `"Valor monetário inválido."`, `"Valor deve ser maior que zero."`, `"Não foi possível creditar a conta: Method not found: 'creditar-conta' não possui worker ativo."` | Validação: não gravado. Falha no crédito: `failed` |
| `-32001` | Token ausente | `"Token Bearer obrigatório para este método."` | Não gravado |
| `-32002` | Crédito sem confirmação no prazo | `"Depósito registrado, mas a confirmação do crédito demorou. Confira o saldo antes de tentar novamente."` | `pending` |
| `-32603` | Erro interno | `"Erro interno no deposit_service."` | Indefinido; ver logs |

Se o Gateway estourar o próprio prazo antes de receber a resposta, ele devolve um erro `-32000` com `"Server error: timeout aguardando 'depositar' (5.0s)."`. Com os prazos atuais (3 s no serviço, 5 s no Gateway) isso é raro.

---

## Configuração (variáveis de ambiente)

| Variável | Padrão | Descrição |
| :--- | :--- | :--- |
| `RABBITMQ_URL` | `amqp://guest:guest@rabbitmq:5672/` | Conexão com o RabbitMQ |
| `DATABASE_URL` | `postgresql+asyncpg://deposit_user:deposit_pass@deposit_db:5432/deposit_db` | Banco do serviço |
| `QUEUE_PREFIX` | `cmd.` | Prefixo das filas de comando |
| `RPC_TIMEOUT` | `3.0` | Prazo (s) das chamadas internas, como `creditar-conta` |
| `EVENT_QUEUE_TTL_MS` | `3600000` | TTL das mensagens da fila de eventos |
| `EVENT_QUEUE_MAX_LENGTH` | `10000` | Tamanho máximo da fila de eventos |
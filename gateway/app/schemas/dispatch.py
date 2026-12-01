from typing import Any, Literal

from pydantic import BaseModel, Field


class JsonRpcRequest(BaseModel):
    jsonrpc: Literal["2.0"] = "2.0"
    method: str = Field(
        ...,
        min_length=2,
        max_length=64,
        pattern=r"^[a-z0-9][a-z0-9._-]*$",
        description="Nome do método/fila destino (ex: registrar, login, metodo-teste)",
    )
    params: dict[str, Any] = Field(
        default_factory=dict,
        description="Parâmetros encaminhados diretamente ao worker",
    )
    id: str | int | None = Field(
        default=None,
        description="Se informado, aguarda resposta RPC; se omitido/null, funciona como Notification (202)",
    )
from typing import Any

from fastapi import APIRouter, Depends, Response, status
from fastapi.responses import JSONResponse

from app.core.rpc_client import JsonRpcError, broker_client
from app.core.security import get_optional_user
from app.schemas.dispatch import JsonRpcRequest

router = APIRouter(tags=["JSON-RPC 2.0 Gateway"])


@router.post("/rpc")
async def json_rpc_endpoint(
    request: JsonRpcRequest,
    auth_user: dict[str, Any] | None = Depends(get_optional_user),
):
    try:
        worker_reply = await broker_client.dispatch(
            method=request.method,
            params=request.params,
            request_id=request.id,
            auth_user=auth_user,
        )
    except JsonRpcError as exc:
        return JSONResponse(
            status_code=status.HTTP_200_OK,
            content={
                "jsonrpc": "2.0",
                "error": {
                    "code": exc.code,
                    "message": exc.message,
                    **({"data": exc.data} if exc.data is not None else {}),
                },
                "id": request.id,
            },
        )

    # Notification (sem 'id'): padrão JSON-RPC 2.0 retorna 202 sem payload
    if request.id is None:
        return Response(status_code=status.HTTP_202_ACCEPTED)

    # Se o worker devolveu erro de domínio
    if "error" in worker_reply:
        err = worker_reply["error"]
        return JSONResponse(
            status_code=status.HTTP_200_OK,
            content={
                "jsonrpc": "2.0",
                "error": err if isinstance(err, dict) else {"code": -32001, "message": str(err)},
                "id": request.id,
            },
        )

    return JSONResponse(
        status_code=status.HTTP_200_OK,
        content={
            "jsonrpc": "2.0",
            "result": worker_reply.get("result", worker_reply.get("data", worker_reply)),
            "id": request.id,
        },
    )
class RpcError(Exception):
    """Erro de domínio com código JSON-RPC explícito."""

    def __init__(self, code: int, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(message)

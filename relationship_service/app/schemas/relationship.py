import uuid
from pydantic import BaseModel, EmailStr


class SolicitarVinculoInput(BaseModel):
    target_email: EmailStr


class ResponderVinculoInput(BaseModel):
    relationship_id: uuid.UUID
    accept: bool


class ListarVinculosInput(BaseModel):
    status: str = "ACCEPTED"


class ValidarVinculoInput(BaseModel):
    email_a: EmailStr
    email_b: EmailStr
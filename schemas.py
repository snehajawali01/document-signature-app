from pydantic import BaseModel


class UserCreate(BaseModel):
    name: str
    email: str
    password: str
    role: str = "SIGNER"


class UserLogin(BaseModel):
    email: str
    password: str
import uuid

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.apikeys.service import keyForUse
from app.generation import limits


# skad jest klucz do modelu: local / user / system; brak klucza albo niedozwolony model = 400
async def keySourceOf(db: AsyncSession, userId: uuid.UUID, provider: str, model: str) -> str:
    if provider == "lmstudio":
        return "local"
    found = await keyForUse(db, userId, provider)
    if not found:
        raise HTTPException(400, "no_api_key")
    # klucz systemowy: tylko modele z rejestru
    if found[1] == "system":
        limits.checkSystemModel(provider, model)
    return found[1]

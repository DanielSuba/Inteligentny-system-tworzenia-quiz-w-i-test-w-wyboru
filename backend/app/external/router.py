from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.deps import getCurrentUser
from app.auth.models import User
from app.common.ratelimit import rateLimit
from app.db.session import getDb
from app.external import prompts, service
from app.external.parse import BadFile
from app.external.schemas import (
    MAX_TEXT,
    VERSION,
    FormatOut,
    ImportFailed,
    ImportIn,
    PromptIn,
    PromptOut,
    QuestionFile,
)
from app.generation.router import jobOut
from app.generation.schemas import JobOut
from app.quizzes.service import getOwned
from app.sources.service import getOwnDocument

router = APIRouter(prefix="/external", tags=["external"])


# opis formatu pliku: przyklad z kazdym typem pytania i JSON Schema
@router.get("/format")
async def fileFormat() -> FormatOut:
    types = ["single", "multi", "true_false", "open", "match"]
    return FormatOut(
        version=VERSION,
        example=prompts.example(types, "pl", category=True, quote=True, media=["image", "audio", "video"]),
        jsonSchema=QuestionFile.model_json_schema(),
    )


# prompt do wklejenia w zewnetrznym czacie
@router.post("/prompt")
async def makePrompt(
    data: PromptIn, user: User = Depends(getCurrentUser), db: AsyncSession = Depends(getDb)
) -> PromptOut:
    ids = data.documentIds if data.mode == "material" else []
    docs = [await getOwnDocument(db, user, d) for d in dict.fromkeys(ids)]
    return await prompts.build(db, data, docs)


# odpowiedz czatu -> pytania do recenzji; zly plik: 422 z lista bledow i nic nie zapisane
@router.post(
    "/import",
    status_code=201,
    response_model=JobOut,
    responses={422: {"model": ImportFailed}},
    dependencies=[Depends(rateLimit("import", 60, 3600))],
)
async def importQuestions(
    data: ImportIn, user: User = Depends(getCurrentUser), db: AsyncSession = Depends(getDb)
):
    await getOwned(db, user, data.quizId)
    for docId in data.documentIds:
        await getOwnDocument(db, user, docId)
    if len(data.text) > MAX_TEXT:
        raise HTTPException(413, "import_too_large")
    try:
        job = await service.importFile(db, user, data)
    except BadFile as e:
        return JSONResponse(ImportFailed(errors=e.errors).model_dump(), status_code=422)
    await db.refresh(job)
    return await jobOut(db, job, False)

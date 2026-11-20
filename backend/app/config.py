import logging
from functools import lru_cache
from pathlib import Path

from pydantic import model_validator
from pydantic.alias_generators import to_snake
from pydantic_settings import BaseSettings, SettingsConfigDict

# plik .env lezy w glownym folderze projektu
ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SECRET = "zmien-mnie"
MIN_SECRET = 32
log = logging.getLogger("apocrypha")


# ustawienia aplikacji czytane z .env (DATABASE_URL -> databaseUrl)
class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ROOT / ".env",
        extra="ignore",
        alias_generator=to_snake,
        populate_by_name=True,
    )

    appEnv: str = "dev"
    secretKey: str = DEFAULT_SECRET
    frontendUrl: str = "http://localhost:5173"

    databaseUrl: str = "postgresql+asyncpg://quizforge:quizforge@localhost:5432/quizforge"
    redisUrl: str = "redis://localhost:6379/0"

    smtpHost: str = "localhost"
    smtpPort: int = 1025
    mailFrom: str = "Apocrypha <no-reply@apocrypha.local>"

    # pliki uzytkownikow (avatary, pozniej materialy)
    storageDir: Path = ROOT / "storage"
    avatarMaxMb: int = 2
    mediaImageMb: int = 5
    mediaAudioMb: int = 20
    mediaVideoMb: int = 100
    # przydzial miejsca na pliki jednego uzytkownika (suma wgranych mediow)
    mediaQuotaMb: int = 500

    sessionDays: int = 30

    # szyfrowanie kluczy API i sekretow 2FA (AES-256-GCM); stare klucze: "1:base64,2:base64"
    masterKey: str = ""
    masterKeyVersion: int = 1
    masterKeysOld: str = ""

    # klucze systemowe AI (na czas testow) i modele lokalne
    allowSystemKeys: bool = True
    systemDailyCalls: int = 50
    openrouterApiKey: str = ""
    openaiApiKey: str = ""
    anthropicApiKey: str = ""
    googleApiKey: str = ""
    lmstudioBaseUrl: str = "http://localhost:1234/v1"
    # model embeddingow w LM Studio (puste = bez embeddingow, duplikaty po podobienstwie tekstu)
    embedModel: str = "text-embedding-nomic-embed-text-v1.5"

    # materialy do generowania
    materialMaxMb: int = 20
    materialMaxTokens: int = 120000
    # kolejka zadan: "redis" (worker taskiq) albo "memory" (w tym samym procesie, testy i praca bez workera)
    taskBroker: str = "memory"

    # adres klienta z X-Forwarded-For tylko za zaufanym proxy (np. Caddy na VPS)
    trustProxy: bool = False

    @property
    def isProd(self) -> bool:
        return self.appEnv == "prod"

    # bledne sekrety: w prod aplikacja nie startuje, w dev tylko ostrzezenie w logu
    def secretProblems(self) -> list[str]:
        problems = []
        if self.secretKey == DEFAULT_SECRET or len(self.secretKey) < MIN_SECRET:
            problems.append(f"SECRET_KEY jest domyslny albo krotszy niz {MIN_SECRET} znaki")
        if not self.masterKey:
            problems.append("MASTER_KEY jest pusty")
        return problems

    @model_validator(mode="after")
    def checkSecrets(self):
        problems = self.secretProblems()
        if problems and self.isProd:
            raise ValueError("APP_ENV=prod: " + "; ".join(problems))
        for p in problems:
            if self.appEnv == "dev":
                log.warning("ustawienia: %s (w prod aplikacja nie wystartuje)", p)
        return self


@lru_cache
def getSettings() -> Settings:
    return Settings()

# Apocrypha

Aplikacja webowa do tworzenia i przeprowadzania quizów, z pytaniami generowanymi przez AI z materiałów
użytkownika, oraz narzędzie do porównywania modeli i strategii generowania pytań. Praca inżynierska.

## Co jest potrzebne

| Program | Do czego | Sprawdzenie |
|---|---|---|
| [Docker Desktop](https://www.docker.com/products/docker-desktop/) | baza PostgreSQL, Redis, poczta testowa | `docker --version` |
| [Python 3.13](https://www.python.org/downloads/) | backend | `python -V` |
| [uv](https://docs.astral.sh/uv/) (`pip install uv`) | biblioteki Pythona | `python -m uv --version` |
| [Node.js 24](https://nodejs.org/) | frontend | `node -v` |

Wolne muszą być porty: 5173 (frontend), 8000 (backend), 5432 (baza), 6379 (Redis), 8025 i 1025 (poczta),
8080 (Adminer). Internet jest potrzebny przy instalacji. Generowanie pytań wymaga dodatkowo klucza API
albo [LM Studio](https://lmstudio.ai/); reszta aplikacji działa bez nich.

Komendy poniżej są dla PowerShella w Windows. Każdy blok zaczyna się w głównym folderze projektu.

## Pierwsze uruchomienie

Te kroki wykonuje się raz.

1. Włącz Docker Desktop i poczekaj, aż się uruchomi.

2. Utwórz plik z ustawieniami. Jeśli `.env` już istnieje, pomiń ten krok: nadpisanie go usuwa `MASTER_KEY`,
   a bez niego zapisane klucze API i 2FA przestają działać.

   ```powershell
   Copy-Item .env.example .env
   ```

3. Wygeneruj dwa klucze i wpisz je do `.env`: pierwszy jako `SECRET_KEY`, drugi jako `MASTER_KEY`.

   ```powershell
   python -c "import secrets; print(secrets.token_urlsafe(48))"
   python -c "import base64, os; print(base64.b64encode(os.urandom(32)).decode())"
   ```

   Jeśli nie używasz LM Studio, ustaw też puste `EMBED_MODEL=`.

4. Uruchom usługi, zainstaluj biblioteki i utwórz tabele w bazie:

   ```powershell
   docker compose up -d --wait
   cd backend
   python -m uv sync
   python -m uv run alembic upgrade head
   cd ../frontend
   npm install
   ```

## Włączanie serwera

1. Włącz Docker Desktop, potem usługi:

   ```powershell
   docker compose up -d --wait
   ```

2. Backend, w pierwszym oknie terminala (zostaw otwarte):

   ```powershell
   cd backend
   python -m uv run uvicorn app.main:app --reload
   ```

3. Frontend, w drugim oknie terminala (zostaw otwarte):

   ```powershell
   cd frontend
   npm run dev
   ```

4. Otwórz http://localhost:5173. Strona http://localhost:5173/status pokazuje, czy działają backend, baza i Redis.

Po pobraniu nowej wersji kodu zatrzymaj backend i powtórz `python -m uv sync` oraz
`python -m uv run alembic upgrade head` w `backend/` i `npm install` w `frontend/`.

**Pierwsze konto:** zarejestruj się w aplikacji, a link potwierdzający otwórz w poczcie testowej
http://localhost:8025 (wiadomości nie wychodzą do prawdziwych skrzynek).

**Wyłączanie:** `Ctrl+C` w obu oknach, potem `docker compose stop`. Dane zostają. Nie używaj
`docker compose down -v`, bo usuwa bazę.

## Pytania z Claude, ChatGPT itp. (bez klucza API)

1. W edytorze quizu kliknij „Pytania z czatu AI”, wpisz temat (albo wybierz materiał) i „Utwórz prompt”.
2. Skopiuj prompt do czatu, a jego odpowiedź wklej na tej samej stronie albo wczytaj jako plik `.json`.
3. Przejrzyj pytania i przyjmij je do quizu. Kategorie wpisane w prompcie będą tematami w Jeopardy.

Czat może też dodać obrazy, muzykę i wideo: zaznacz je w „Media w pytaniach” i włącz w czacie wyszukiwanie
w internecie. Aplikacja sprawdzi, czy linki działają, ale to, czy pasują do pytania, oceń w recenzji.

Opis formatu, przykład i schemat pliku są na dole tej strony, w sekcji „Format pliku”.

## Gra na telefonach

Telefony muszą być w tej samej sieci co komputer: to samo Wi-Fi albo hotspot laptopa. Internet nie jest potrzebny.

1. Sprawdź adres komputera (`ipconfig`, wiersz „Adres IPv4” właściwej karty sieciowej).
   Przy hotspocie Windows to zwykle `192.168.137.1`.
2. Wpisz go w `.env` (przykład) i uruchom backend ponownie:

   ```
   FRONTEND_URL=http://192.168.137.1:5173
   ```

3. Uruchom frontend dostępny w sieci:

   ```powershell
   cd frontend
   npm run dev -- --host
   ```

4. Gdy zapora Windows zapyta o Node.js, zezwól na dostęp w używanej sieci.
5. Prowadzący też otwiera aplikację pod adresem z `FRONTEND_URL`, nie przez `localhost`: inaczej połączenie
   z grą zostanie odrzucone. Gracze skanują kod QR z lobby i podają nick, bez zakładania konta.

- Hotspot Windows przyjmuje do 8 urządzeń i zwykle nie włącza się bez internetu. Dla większej grupy użyj routera.
- Telefon może odłączyć się od sieci bez internetu: wybierz „pozostań połączony” albo wyłącz dane komórkowe.
- Bez internetu nie działają YouTube, SoundCloud, Spotify, media z linków i modele w chmurze. Pliki wgrane działają.
- To tryb do pracy lokalnej: używaj go tylko w zaufanej sieci. Po grze przywróć `FRONTEND_URL=http://localhost:5173`.

## Gdy coś nie działa

| Objaw | Co zrobić |
|---|---|
| `ECONNREFUSED` w oknie frontendu, błąd serwera na stronie | backend nie działa: sprawdź jego okno i uruchom ponownie |
| `/status` pokazuje, że baza albo Redis nie działa | włącz Docker Desktop i `docker compose up -d --wait` |
| `docker compose` nie łączy się z Dockerem | Docker Desktop jest wyłączony albo jeszcze się uruchamia |
| Port zajęty | wyłącz poprzednią kopię; proces pokaże `Get-NetTCPConnection -LocalPort 8000` |
| Frontend wystartował na 5174 | 5173 jest zajęty przez poprzednią kopię: wyłącz ją, inaczej gra nie połączy się z serwerem |
| Błąd o brakującej tabeli lub kolumnie | `python -m uv run alembic upgrade head` w `backend/` |
| Backend przestał odpowiadać po zmianie plików | `Ctrl+C` i uruchom go ponownie |
| PowerShell blokuje `npm` (execution policy) | użyj `npm.cmd` zamiast `npm` |
| Telefon nie otwiera strony | sprawdź `--host`, zaporę i czy telefon jest w tej samej sieci |
| Strona się otwiera, ale gra się nie łączy | adres w przeglądarce musi być taki sam jak `FRONTEND_URL`; po zmianie `.env` uruchom backend ponownie |

## Adresy

| Co | Adres |
|---|---|
| Aplikacja | http://localhost:5173 |
| Dokumentacja API | http://localhost:8000/docs |
| Poczta testowa (Mailpit) | http://localhost:8025 |
| Podgląd bazy (Adminer) | http://localhost:8080 (system: PostgreSQL, serwer: `db`, dane z `.env`) |

## Komendy dla programisty

| Co | Gdzie | Komenda |
|---|---|---|
| Testy backendu | `backend/` | `python -m uv run pytest` |
| Lint backendu | `backend/` | `python -m uv run ruff check .` i `python -m uv run ruff format .` |
| Testy frontendu | `frontend/` | `npm test` |
| Lint frontendu | `frontend/` | `npm run lint` i `npm run format` |
| Nowa migracja | `backend/` | `python -m uv run alembic revision --autogenerate -m "opis"` |
| Zgodność modeli i migracji | `backend/` | `python -m uv run alembic check` |
| Typy API dla frontendu | `frontend/` | `npm run types:api` i `npm run types` |

## Struktura

```
backend/            FastAPI (Python)
  app/              kod: config, db, auth, quizzes, generation, ai, learn, modes, linktest, game, research, external, common
  migrations/       migracje Alembic
  tests/
frontend/           React + TypeScript + Vite + Tailwind
  src/              pages, components, api, hooks, lib, locales, modes, styles, assets
tools/forgepixel/   źródła fontu pikselowego ForgePixel (python build.py)
research/           analiza wyników badań
```

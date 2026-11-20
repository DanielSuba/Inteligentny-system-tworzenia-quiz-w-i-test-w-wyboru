import json
import sys
from pathlib import Path

from app.main import app

# zapisuje schemat API (OpenAPI) do pliku; z niego frontend generuje typy (npm run types)
if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("openapi.json")
    out.write_text(
        json.dumps(app.openapi(), ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(f"zapisano {out}")

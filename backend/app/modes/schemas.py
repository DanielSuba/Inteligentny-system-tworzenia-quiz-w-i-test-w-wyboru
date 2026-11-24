from pydantic import BaseModel


class IssueOut(BaseModel):
    code: str
    need: int | None = None
    have: int | None = None


# stan trybu dla jednego quizu
class ModeStatus(BaseModel):
    id: str
    ready: bool  # False = tryb "wkrotce"
    possible: bool  # quiz spelnia regule trybu
    disabled: bool  # autor wylaczyl tryb dla tego quizu
    available: bool  # possible i nie disabled
    issues: list[IssueOut]


class ModeOut(BaseModel):
    id: str
    ready: bool
    ownerOnly: bool = False  # tylko autor quizu uruchamia tryb

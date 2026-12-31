from dataclasses import dataclass, field


# stan Jeopardy obok wspolnego GameState (index = biezace pole planszy)
@dataclass
class JeopardyState:
    used: list[int] = field(default_factory=list)  # rozegrane pola
    order: list[str] = field(default_factory=list)  # kolejnosc wybierania (id graczy)
    turnId: str | None = None  # kto teraz wybiera
    mainId: str | None = None  # kto wybral biezace pytanie
    mainSkipped: bool = False
    declared: list[str] = field(default_factory=list)  # "Odpowiadam" (answerMode = optIn)
    passed: list[str] = field(default_factory=list)  # "Nie odpowiadam"
    rules: dict = field(default_factory=dict)  # ustawienia z chwili wyboru pytania
    awards: dict[str, int] = field(default_factory=dict)  # punkty za biezace pytanie
    cancelled: bool = False

    def clearQuestion(self) -> None:
        self.mainId, self.mainSkipped, self.cancelled = None, False, False
        self.declared, self.passed, self.awards = [], [], {}

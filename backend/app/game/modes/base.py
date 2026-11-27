from abc import ABC, abstractmethod

from app.game.schemas import AnswerEvent
from app.game.state import AnswerState, GameState, PlayerState


# tryb gry: zasady odpowiedzi i punktacji (fazami i czasem zarzadza silnik)
class GameMode(ABC):
    id: str

    # poczatek gry (np. przygotowanie planszy w Jeopardy)
    def onStart(self, game: GameState) -> None:  # noqa: B027
        pass

    # koniec fazy pytania: czy potrzebna reczna ocena przez hosta
    def needsGrading(self, game: GameState) -> bool:
        return False

    # odpowiedz gracza na biezace pytanie (poprawnosc liczona od razu, nie trafia do klientow)
    @abstractmethod
    def handleAnswer(self, game: GameState, player: PlayerState, ev: AnswerEvent, ms: int) -> AnswerState: ...

    # punkty za pytanie (przy ujawnieniu), aktualizuje wyniki i serie graczy
    @abstractmethod
    def score(self, game: GameState) -> None: ...

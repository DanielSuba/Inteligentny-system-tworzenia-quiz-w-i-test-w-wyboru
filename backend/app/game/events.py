from pydantic import BaseModel

from app.game.jeopardy.schemas import JeopardyCommand, JeopardyMove, JeopardyView
from app.game.schemas import AnswerEvent, GameView, HostEvent


# wszystkie zdarzenia gry w jednym modelu (trafiaja do OpenAPI i typow TypeScript)
class EventsSchema(BaseModel):
    view: GameView
    answer: AnswerEvent
    host: HostEvent
    jeopardyView: JeopardyView
    jeopardyMove: JeopardyMove
    jeopardyCommand: JeopardyCommand

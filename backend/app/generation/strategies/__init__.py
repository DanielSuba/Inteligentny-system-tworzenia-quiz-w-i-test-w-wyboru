from app.generation.strategies.base import GenRequest, Made, Strategy
from app.generation.strategies.critic import Critic
from app.generation.strategies.shots import FewShot, ZeroShot
from app.generation.strategies.two_step import TwoStep

# rejestr strategii: nazwa z API -> obiekt
STRATEGIES: dict[str, Strategy] = {s.name: s for s in (FewShot(), ZeroShot(), TwoStep(), Critic())}

__all__ = ["STRATEGIES", "GenRequest", "Made", "Strategy"]

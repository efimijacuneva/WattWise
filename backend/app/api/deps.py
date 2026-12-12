from functools import lru_cache
from typing import Annotated

from fastapi import Depends

from app.core.config import get_settings
from app.data.store import DataStore, get_store
from app.services.ai_agent.agent import EnergyAssistant
from app.services.ai_agent.providers import build_provider


@lru_cache
def get_assistant() -> EnergyAssistant:
    return EnergyAssistant(build_provider(get_settings()))


Store = Annotated[DataStore, Depends(get_store)]
Assistant = Annotated[EnergyAssistant, Depends(get_assistant)]

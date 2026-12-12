from fastapi import APIRouter

from app.api.deps import Store
from app.core.config import MARKET_TIMEZONE, get_settings
from app.data.markets import DEFAULT_MARKET
from app.schemas.dashboard import Meta, MetaPlant
from app.services.prices import market_info

router = APIRouter(tags=["meta"])


@router.get("/meta", response_model=Meta, summary="Markets, plants and data coverage")
def meta(store: Store) -> Meta:
    settings = get_settings()
    return Meta(
        timezone=MARKET_TIMEZONE,
        default_market=DEFAULT_MARKET,
        markets=[market_info(store, code) for code in store.available_markets],
        plants=[
            MetaPlant(
                plant_id=info.plant_id,
                capacity_kw=info.capacity_kw,
                first_hour=info.coverage.first.to_pydatetime(),
                last_hour=info.coverage.last.to_pydatetime(),
                complete_days=info.complete_days,
            )
            for info in store.plants.values()
            if info.analysed
        ],
        default_plant=store.default_plant,
        llm_configured=settings.llm_configured,
        llm_model=settings.qwen_model if settings.llm_configured else None,
    )

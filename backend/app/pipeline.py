from app.adapters.arxiv import ArxivAdapter
from app.adapters.base import SourceAdapter
from app.adapters.huggingface import HuggingFaceAdapter
from app.adapters.leaderboards import LeaderboardAdapter
from app.agents.clusterer import run_clusterer
from app.agents.critic import run_critic
from app.agents.extractor import run_extractor
from app.agents.fetcher import run_fetcher
from app.agents.ranker import run_ranker
from app.agents.summarizer import run_summarizer
from app.schemas import PipelineRunResult


def get_adapters() -> list[SourceAdapter]:
    return [ArxivAdapter(), HuggingFaceAdapter(), LeaderboardAdapter()]


def run_pipeline() -> PipelineRunResult:
    adapters = get_adapters()
    new_items, sources_ok, sources_failed = run_fetcher(adapters)
    touched_events = run_clusterer(new_items)
    run_summarizer(touched_events)
    run_critic(touched_events)
    run_extractor(touched_events)
    run_ranker(touched_events)

    return PipelineRunResult(
        events_created=len(touched_events),
        items_ingested=len(new_items),
        sources_ok=sources_ok,
        sources_failed=sources_failed,
    )

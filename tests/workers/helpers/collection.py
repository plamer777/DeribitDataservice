"""Standard-mock builders for worker collection tests."""

from typing import Any
from unittest.mock import Mock, create_autospec

from app.schemas.collection import PriceCollectionReport
from app.workers.tasks.collection.runner import CollectionContainer, PriceCollectionUseCase


def build_container_double(outcome: PriceCollectionReport | Exception) -> Any:
    """Build an autospecced container whose use case returns or raises `outcome`."""
    use_case = create_autospec(PriceCollectionUseCase, instance=True)
    if isinstance(outcome, Exception):
        use_case.collect.side_effect = outcome
    else:
        use_case.collect.return_value = outcome

    container = create_autospec(CollectionContainer, instance=True)
    container.price_collector_service = use_case
    return container


def build_runner_double(outcome: PriceCollectionReport | Exception) -> Mock:
    """Build a runner double whose `run` returns or raises `outcome`."""
    runner = Mock()
    if isinstance(outcome, Exception):
        runner.run.side_effect = outcome
    else:
        runner.run.return_value = outcome
    return runner

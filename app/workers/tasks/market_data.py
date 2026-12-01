import logging

from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(name="market_data.collect_prices")
def collect_prices() -> None:
    """Collect and persist market index prices."""
    logger.info("Market price collection task started")

    # TODO:
    # 1. Fetch BTC_USD and ETH_USD prices.
    # 2. Persist observations in PostgreSQL.
    # 3. Handle collection errors.

    logger.info("Market price collection task finished")
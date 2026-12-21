"""Shared by HTTP submissions, completed recordings and startup recovery in one API worker."""

import asyncio
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor

analyses = ThreadPoolExecutor(max_workers=2, thread_name_prefix="analysis")


async def enqueue[**P](work: Callable[P, None], *args: P.args, **kwargs: P.kwargs) -> None:
    # BackgroundTasks runs after the 202 response. Waiting here uses no AnyIO thread.
    await asyncio.shield(asyncio.wrap_future(analyses.submit(work, *args, **kwargs)))

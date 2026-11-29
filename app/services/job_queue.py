"""Ограниченная очередь тяжёлых синхронных операций и её жизненный цикл."""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Callable
from concurrent.futures import Future as ThreadFuture
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Any, TypeVar

from app.config import settings

logger = logging.getLogger(__name__)
T = TypeVar("T")


class JobCancelled(Exception):
    """Операция отменена до/после исполнения или при остановке очереди."""


class ShutdownInProgress(Exception):
    """Очередь остановлена либо прежняя физическая работа ещё не завершилась."""


class QueueCapacityExceeded(Exception):
    """Очередь достигла максимального числа ожидающих задач."""


@dataclass
class _Job:
    fn: Callable[..., T]
    args: tuple[Any, ...]
    kwargs: dict[str, Any]
    cancel_event: asyncio.Event | None
    future: asyncio.Future[T]
    queued_at: float = field(default_factory=time.monotonic)
    started_at: float | None = None


class HeavyJobQueue:
    """asyncio-очередь с выделенным пулом и ограниченной остановкой ожиданий."""

    def __init__(self, workers: int, max_pending: int | None = None) -> None:
        self._workers = max(1, workers)
        self._max_pending = max(
            1,
            settings.job_queue_max_pending if max_pending is None else max_pending,
        )
        self._queue: asyncio.Queue[_Job[Any] | None] = asyncio.Queue()
        self._executor: ThreadPoolExecutor | None = None
        self._worker_tasks: list[asyncio.Task[None]] = []
        self._active_jobs: dict[int, _Job[Any]] = {}
        self._pending_jobs: dict[int, _Job[Any]] = {}
        self._submitted_futures: set[ThreadFuture[Any]] = set()
        self._started = False
        self._shutting_down = False
        self._stopping = False

    def begin_shutdown(self) -> None:
        """Запретить новые запросы до остановки."""
        self._shutting_down = True

    async def start(self) -> None:
        """Явно запустить чистую очередь, не создавая пул поверх старой работы."""
        if self._stopping:
            raise ShutdownInProgress()
        if self._started:
            if self._shutting_down:
                raise ShutdownInProgress()
            return
        self._submitted_futures = {f for f in self._submitted_futures if not f.done()}
        if self._submitted_futures or any(not task.done() for task in self._worker_tasks):
            raise ShutdownInProgress()
        self._queue = asyncio.Queue()
        self._executor = ThreadPoolExecutor(
            max_workers=self._workers,
            thread_name_prefix="heavy-job",
        )
        self._active_jobs.clear()
        self._pending_jobs.clear()
        self._worker_tasks.clear()
        self._shutting_down = False
        self._started = True
        for index in range(self._workers):
            self._worker_tasks.append(asyncio.create_task(self._worker_loop(index)))
        logger.info("HeavyJobQueue: %d worker(s)", self._workers)

    @staticmethod
    def _cancel_job(job: _Job[Any]) -> None:
        if not job.future.done():
            job.future.set_exception(JobCancelled())

    async def stop(self, *, drain_timeout: float | None = None) -> None:
        """Ограничить drain и отменить ожидания; работающий поток не уничтожается."""
        if self._stopping:
            return
        self._stopping = True
        self._shutting_down = True
        timeout = max(0.0, settings.shutdown_drain_sec if drain_timeout is None else drain_timeout)
        try:
            if self._started and timeout > 0:
                try:
                    # join учитывает также job, уже вынутую worker из пустой очереди.
                    await asyncio.wait_for(self._queue.join(), timeout=timeout)
                except TimeoutError:
                    logger.warning("HeavyJobQueue: drain timeout, pending=%d", self.pending_count)
        finally:
            self._fail_queued_jobs()
            for job in list(self._active_jobs.values()):
                self._cancel_job(job)
            tasks = list(self._worker_tasks)
            for task in tasks:
                task.cancel()
            if tasks:
                done, pending = await asyncio.wait(tasks, timeout=0.1)
                if done:
                    await asyncio.gather(*done, return_exceptions=True)
                self._worker_tasks = list(pending)
            if self._executor is not None:
                self._executor.shutdown(wait=False, cancel_futures=True)
                self._executor = None
            # Физические Future остаются до done: start не должен обходить этот барьер.
            self._submitted_futures = {f for f in self._submitted_futures if not f.done()}
            self._started = False
            self._stopping = False
            logger.info(
                "HeavyJobQueue: ожидания остановлены, remaining_threads=%d",
                len(self._submitted_futures),
            )

    def _fail_queued_jobs(self) -> None:
        while True:
            try:
                job = self._queue.get_nowait()
            except asyncio.QueueEmpty:
                break
            if job is not None:
                self._pending_jobs.pop(id(job), None)
                self._cancel_job(job)
            self._queue.task_done()

    async def _ensure_started(self) -> None:
        if not self._started:
            await self.start()

    async def _worker_loop(self, worker_id: int) -> None:
        while True:
            job = await self._queue.get()
            if job is not None:
                self._pending_jobs.pop(id(job), None)
            try:
                if job is None:
                    break
                if job.future.done():
                    continue
                if job.cancel_event is not None and job.cancel_event.is_set():
                    self._cancel_job(job)
                    continue
                job.started_at = time.monotonic()
                self._active_jobs[worker_id] = job
                submitted = None
                try:
                    if self._executor is None:
                        raise ShutdownInProgress()
                    submitted = self._executor.submit(job.fn, *job.args, **job.kwargs)
                    self._submitted_futures.add(submitted)
                    result = await asyncio.wrap_future(submitted)
                except asyncio.CancelledError:
                    self._cancel_job(job)
                    raise
                except Exception as exc:
                    if not job.future.done():
                        job.future.set_exception(exc)
                    continue
                finally:
                    if submitted is not None and submitted.done():
                        self._submitted_futures.discard(submitted)
                if not job.future.done():
                    if job.cancel_event is not None and job.cancel_event.is_set():
                        self._cancel_job(job)
                    else:
                        job.future.set_result(result)
            finally:
                self._active_jobs.pop(worker_id, None)
                self._queue.task_done()
        logger.debug("HeavyJobQueue worker %d exit", worker_id)

    @property
    def pending_count(self) -> int:
        """Число ожидающих обработчика задач."""
        return sum(not job.future.done() for job in self._pending_jobs.values())

    def health_snapshot(self) -> dict[str, Any]:
        """Обезличенное состояние очереди и возраст заданий по monotonic."""
        now = time.monotonic()
        pending = [job for job in self._pending_jobs.values() if not job.future.done()]
        active = list(self._active_jobs.values())
        self._submitted_futures = {f for f in self._submitted_futures if not f.done()}
        if self._started:
            state = "draining" if self._shutting_down else "running"
        else:
            state = "stopped" if self._shutting_down else "not_started"
        waiting_age = max((now - job.queued_at for job in pending), default=0.0)
        running_age = max(
            (
                now - (job.started_at if job.started_at is not None else job.queued_at)
                for job in active
            ),
            default=0.0,
        )
        return {
            "state": state,
            "accepting": not self._shutting_down,
            "configured_workers": self._workers,
            "max_pending": self._max_pending,
            "live_workers": sum(not task.done() for task in self._worker_tasks),
            "busy_workers": len(active),
            "pending": len(pending),
            "oldest_wait_sec": round(max(0.0, waiting_age), 3),
            "oldest_running_sec": round(max(0.0, running_age), 3),
            "unfinished_threads": len(self._submitted_futures),
            "detached_threads": max(0, len(self._submitted_futures) - len(active)),
        }

    async def run_sync(
        self,
        fn: Callable[..., T],
        /,
        *args: Any,
        cancel_event: asyncio.Event | None = None,
        operation: str = "heavy",
        **kwargs: Any,
    ) -> T:
        """Поставить функцию в очередь и дождаться её результата."""
        if self._shutting_down:
            raise ShutdownInProgress()
        await self._ensure_started()
        if cancel_event is not None and cancel_event.is_set():
            raise JobCancelled()
        if self.pending_count >= self._max_pending:
            logger.warning(
                "HeavyJobQueue capacity reached: pending=%d limit=%d",
                self.pending_count,
                self._max_pending,
            )
            raise QueueCapacityExceeded(
                f"Очередь занята: ожидают {self.pending_count} задач. Попробуйте позже."
            )
        future = asyncio.get_running_loop().create_future()
        job = _Job(fn, args, kwargs, cancel_event, future)
        self._pending_jobs[id(job)] = job
        await self._queue.put(job)
        logger.debug("HeavyJobQueue enqueue: %s (depth≈%d)", operation, self.pending_count)
        try:
            return await future
        except JobCancelled:
            logger.info("HeavyJobQueue cancelled: %s", operation)
            raise


heavy_job_queue = HeavyJobQueue(settings.job_queue_workers)

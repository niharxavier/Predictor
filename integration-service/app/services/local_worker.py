"""Single-worker execution for synthetic checkpoint runs."""
from collections.abc import Callable
from time import sleep

from app.services.checkpoints import Checkpoint, LocalCheckpoints


class RetryableStepError(Exception):
    """The adapter confirms this operation is safe to repeat."""


# At most three attempts per step. Never retry an ambiguous external error.
_BACKOFF = (0.25, 0.5)


def run_local(store: LocalCheckpoints, user_id: str, job_id: str,
              execute: Callable[[Checkpoint], str | None], *, wait=sleep) -> Checkpoint:
    """Run a newly submitted job or explicitly resume it after the old worker exits.

    The caller supplies the synthetic fixture through execute. Only the caller
    receiving created=True from submit should schedule a new worker.
    """
    while True:
        saved = store.load(user_id, job_id)
        if saved is None:
            raise LookupError("Unknown local job")
        step = saved.next_step
        if step is None:
            return saved
        if step == "initialize":
            store.advance(user_id, job_id, step)
            continue
        attempt = store.reserve_attempt(saved, len(_BACKOFF) + 1)
        if attempt is None:
            store.fail(user_id, job_id, step)
            continue
        try:
            output = execute(saved)
        except RetryableStepError:
            if attempt <= len(_BACKOFF):
                wait(_BACKOFF[attempt - 1])
            else:
                store.fail(user_id, job_id, step)
            continue
        except Exception:
            store.fail(user_id, job_id, step)
            raise
        try:
            store.advance(user_id, job_id, step, output_id=output)
        except ValueError:
            store.fail(user_id, job_id, step)
            raise


def submit_local(store: LocalCheckpoints, user_id: str, request_key: str,
                 payload: dict, execute: Callable[[Checkpoint], str | None], *, wait=sleep) -> str:
    """Replay returns the original ID without launching or resuming any work."""
    job_id, created = store.submit(user_id, request_key, payload)
    if created:
        run_local(store, user_id, job_id, execute, wait=wait)
    return job_id

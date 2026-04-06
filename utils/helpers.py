import asyncio
import os
from datetime import datetime

from utils.logger import log_action, log_error

SCREENSHOTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "screenshots")
os.makedirs(SCREENSHOTS_DIR, exist_ok=True)


async def smart_wait(page, selector, timeout=10000, state="visible"):
    try:
        await page.wait_for_selector(selector, timeout=timeout, state=state)
        return True
    except Exception as err:
        log_error(f'smart_wait failed for "{selector}" after {timeout}ms', err)
        return False


async def retry_action(action_fn, max_retries=3, delay_ms=500, description="action"):
    """Retry with backoff. No random delays - fixed backoff for speed."""
    last_error = None
    for attempt in range(1, max_retries + 1):
        try:
            return await action_fn()
        except Exception as err:
            last_error = err
            log_error(f"{description} failed (attempt {attempt}/{max_retries})", err)
            if attempt < max_retries:
                await asyncio.sleep(delay_ms / 1000 * attempt)  # Linear backoff
    raise Exception(f"{description} failed after {max_retries} attempts: {last_error}")


def clear_screenshots():
    deleted = 0
    for filename in os.listdir(SCREENSHOTS_DIR):
        if filename.lower().endswith(".png"):
            try:
                os.remove(os.path.join(SCREENSHOTS_DIR, filename))
                deleted += 1
            except Exception as err:
                log_error(f"Failed to delete screenshot {filename}", err)
    log_action(f"Cleared {deleted} screenshot(s).")


async def take_screenshot(page, name, force=False):
    """Take screenshot. Skipped during execute unless forced."""
    if not force and os.environ.get("IRCTC_DISABLE_SCREENSHOTS", "").strip().lower() in {"1", "true", "yes"}:
        return None

    timestamp = datetime.now().strftime("%Y-%m-%dT%H-%M-%S-%f")[:-3]
    file_path = os.path.join(SCREENSHOTS_DIR, f"{timestamp}-{name}.png")
    try:
        await page.screenshot(path=file_path, full_page=True)
        log_action(f"Screenshot: {file_path}")
        return file_path
    except Exception as err:
        log_error("Screenshot failed", err)
        return None


async def race_with_human_done(coro, human_done_event, description=""):
    """
    Run coro concurrently with human_done_event.wait().
    Returns True if human signaled done, False if coro completed naturally.
    """
    if human_done_event is None:
        await coro
        return False

    coro_task = asyncio.create_task(coro)
    human_task = asyncio.create_task(human_done_event.wait())

    done, pending = await asyncio.wait(
        [coro_task, human_task], return_when=asyncio.FIRST_COMPLETED
    )

    for t in pending:
        t.cancel()
        try:
            await t
        except (asyncio.CancelledError, Exception):
            pass

    human_done_event.clear()

    if human_task in done:
        if description:
            log_action(f"Human signaled done: {description}")
        return True
    return False

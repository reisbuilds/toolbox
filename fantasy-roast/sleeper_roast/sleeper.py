"""Read-only client for the public Sleeper API.

Docs: https://docs.sleeper.com/ — no auth, ~1000 calls/min soft limit.
The `/players/nfl` payload is ~5MB, so it is cached on disk and refreshed daily.
"""

from __future__ import annotations

import json
import logging
import time
from pathlib import Path
from typing import Any

import requests

log = logging.getLogger(__name__)

BASE_URL = "https://api.sleeper.app/v1"
PLAYERS_CACHE_TTL_SECONDS = 24 * 60 * 60
RETRY_STATUS = {408, 429, 500, 502, 503, 504}


class SleeperError(RuntimeError):
    """Raised when the Sleeper API cannot be reached or returns an error."""


class SleeperClient:
    def __init__(
        self,
        cache_dir: Path | str | None = None,
        timeout: float = 30.0,
        max_retries: int = 4,
        session: requests.Session | None = None,
    ) -> None:
        self.cache_dir = Path(cache_dir) if cache_dir else Path.home() / ".cache" / "sleeper-roast"
        self.timeout = timeout
        self.max_retries = max_retries
        self.session = session or requests.Session()
        self.session.headers.setdefault("User-Agent", "sleeper-roast/1.0")

    # ---------------------------------------------------------------- HTTP

    def _get(self, path: str) -> Any:
        url = f"{BASE_URL}{path}"
        delay = 1.0
        last_error: Exception | None = None

        for attempt in range(self.max_retries + 1):
            try:
                response = self.session.get(url, timeout=self.timeout)
                if response.status_code == 404:
                    raise SleeperError(f"Not found: {url}")
                if response.status_code in RETRY_STATUS:
                    last_error = SleeperError(f"HTTP {response.status_code} from {url}")
                    raise last_error
                response.raise_for_status()
                return response.json()
            except SleeperError as exc:
                if "Not found" in str(exc):
                    raise
                last_error = exc
            except (requests.RequestException, ValueError) as exc:
                last_error = exc

            if attempt < self.max_retries:
                log.warning("Sleeper request failed (%s), retrying in %.0fs", last_error, delay)
                time.sleep(delay)
                delay *= 2

        raise SleeperError(f"Giving up on {url}: {last_error}")

    # ------------------------------------------------------------ endpoints

    def state(self) -> dict[str, Any]:
        return self._get("/state/nfl")

    def league(self, league_id: str) -> dict[str, Any]:
        return self._get(f"/league/{league_id}")

    def users(self, league_id: str) -> list[dict[str, Any]]:
        return self._get(f"/league/{league_id}/users")

    def rosters(self, league_id: str) -> list[dict[str, Any]]:
        return self._get(f"/league/{league_id}/rosters")

    def matchups(self, league_id: str, week: int) -> list[dict[str, Any]]:
        return self._get(f"/league/{league_id}/matchups/{week}") or []

    def transactions(self, league_id: str, week: int) -> list[dict[str, Any]]:
        return self._get(f"/league/{league_id}/transactions/{week}") or []

    def winners_bracket(self, league_id: str) -> list[dict[str, Any]]:
        return self._get(f"/league/{league_id}/winners_bracket") or []

    def players(self) -> dict[str, dict[str, Any]]:
        """Full NFL player map, cached on disk for a day."""
        cache_path = self.cache_dir / "players_nfl.json"
        if cache_path.exists():
            age = time.time() - cache_path.stat().st_mtime
            if age < PLAYERS_CACHE_TTL_SECONDS:
                try:
                    return json.loads(cache_path.read_text())
                except (OSError, json.JSONDecodeError):
                    log.warning("Player cache unreadable, refetching")

        log.info("Fetching the NFL player map (~5MB, cached for 24h)")
        data = self._get("/players/nfl")
        try:
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            cache_path.write_text(json.dumps(data))
        except OSError as exc:
            log.warning("Could not write player cache: %s", exc)
        return data


def resolve_week(client: SleeperClient, league_id: str) -> int:
    """The most recently completed scoring week.

    Sleeper rolls `state.week` forward on Tuesday morning, so the current week
    may have no scores yet. If every roster is on zero, step back one week.
    """
    state = client.state()
    week = int(state.get("week") or state.get("display_week") or 1)

    for candidate in (week, week - 1):
        if candidate < 1:
            break
        matchups = client.matchups(league_id, candidate)
        if any(float(m.get("points") or 0.0) > 0 for m in matchups):
            return candidate

    return max(1, week - 1)

from __future__ import annotations

import json
import mimetypes
import os
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


class FalAPIError(RuntimeError):
    """Raised when the fal API returns an error."""


class FalAPI:
    MODELS_BASE = "https://api.fal.ai/v1/models"
    QUEUE_BASE = "https://queue.fal.run"
    RUN_BASE = "https://fal.run"
    OPENAPI_BASE = "https://fal.ai/api/openapi/queue/openapi.json"
    STORAGE_TOKEN_URL = "https://rest.alpha.fal.ai/storage/auth/token?storage_type=fal-cdn-v3"
    DOCS_URL = "https://fal.ai/docs/llms.txt"

    def __init__(self, api_key: str | None = None, timeout: int = 60) -> None:
        self.api_key = api_key or os.environ.get("FAL_KEY") or load_fal_key()
        self.timeout = timeout
        if not self.api_key:
            raise FalAPIError("FAL_KEY is required. Set it in the environment before using the operator.")

    def search_models(
        self,
        *,
        query: str | None = None,
        category: str | None = None,
        limit: int = 10,
        include_pricing: bool = True,
    ) -> list[dict[str, Any]]:
        params: dict[str, Any] = {"limit": limit}
        if query:
            params["q"] = query
        if category:
            params["category"] = category
        if include_pricing:
            params["include_pricing"] = "true"
        payload = self._request_json("GET", f"{self.MODELS_BASE}?{urlencode(params)}")
        return self._extract_items(payload)

    def get_model_schema(self, model_id: str) -> dict[str, Any]:
        params = urlencode({"endpoint_id": model_id})
        return self._request_json("GET", f"{self.OPENAPI_BASE}?{params}")

    def get_pricing(self, model_ids: list[str]) -> list[dict[str, Any]]:
        params = urlencode({"endpoint_id": ",".join(model_ids)})
        payload = self._request_json("GET", f"{self.MODELS_BASE}/pricing?{params}")
        return self._extract_items(payload)

    def run_sync(self, model_id: str, arguments: dict[str, Any]) -> dict[str, Any]:
        return self._request_json("POST", f"{self.RUN_BASE}/{model_id}", payload=arguments)

    def submit_job(self, model_id: str, arguments: dict[str, Any]) -> dict[str, Any]:
        return self._request_json("POST", f"{self.QUEUE_BASE}/{model_id}", payload=arguments)

    def check_job(self, model_id: str, request_id: str, *, logs: bool = False) -> dict[str, Any]:
        suffix = "?logs=1" if logs else ""
        return self._request_json(
            "GET", f"{self.QUEUE_BASE}/{model_id}/requests/{request_id}/status{suffix}"
        )

    def get_job_result(self, model_id: str, request_id: str) -> dict[str, Any]:
        return self._request_json("GET", f"{self.QUEUE_BASE}/{model_id}/requests/{request_id}")

    def cancel_job(self, model_id: str, request_id: str) -> dict[str, Any]:
        return self._request_json("PUT", f"{self.QUEUE_BASE}/{model_id}/requests/{request_id}/cancel")

    def search_docs(self, query: str, *, limit: int = 10) -> list[dict[str, Any]]:
        """Search fal documentation by keyword matching against the docs index."""
        text = self._fetch_text(self.DOCS_URL)
        query_lower = query.lower()
        query_terms = query_lower.split()
        results: list[dict[str, Any]] = []
        for line in text.splitlines():
            line = line.strip()
            if not line.startswith("- ["):
                continue
            bracket_end = line.find("](")
            if bracket_end == -1:
                continue
            title = line[3:bracket_end]
            paren_end = line.find(")", bracket_end + 2)
            if paren_end == -1:
                continue
            url = line[bracket_end + 2:paren_end]
            title_lower = title.lower()
            url_lower = url.lower()
            if any(term in title_lower or term in url_lower for term in query_terms):
                results.append({"title": title, "url": url})
                if len(results) >= limit:
                    break
        return results

    def _fetch_text(self, url: str) -> str:
        request = Request(url, headers=self._headers(), method="GET")
        try:
            with urlopen(request, timeout=self.timeout) as response:
                return response.read().decode("utf-8")
        except (HTTPError, URLError) as exc:
            raise FalAPIError(f"Failed to fetch {url}: {exc}") from exc

    def upload_file(self, path: str | Path) -> dict[str, Any]:
        file_path = Path(path)
        if not file_path.is_file():
            raise FalAPIError(f"File not found: {file_path}")

        token_response = self._request_json("POST", self.STORAGE_TOKEN_URL, payload={})
        token = token_response.get("token")
        token_type = token_response.get("token_type", "Bearer")
        base_url = token_response.get("base_url")
        if not token or not base_url:
            raise FalAPIError("Failed to obtain a fal storage upload token.")

        content_type, _ = mimetypes.guess_type(file_path.name)
        headers = {
            "Authorization": f"{token_type} {token}",
            "Content-Type": content_type or "application/octet-stream",
            "X-Fal-File-Name": file_path.name,
        }
        with file_path.open("rb") as handle:
            request = Request(
                f"{base_url}/files/upload",
                data=handle.read(),
                headers=headers,
                method="POST",
            )
        payload = self._send(request)
        return {
            "path": str(file_path),
            "url": payload.get("access_url") or payload.get("url"),
            "content_type": content_type or "application/octet-stream",
            "raw": payload,
        }

    def _request_json(self, method: str, url: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        body = None
        headers = self._headers()
        if payload is not None:
            body = json.dumps(payload).encode("utf-8")
            headers["Content-Type"] = "application/json"
        request = Request(url, data=body, headers=headers, method=method)
        return self._send(request)

    def _send(self, request: Request) -> dict[str, Any]:
        try:
            with urlopen(request, timeout=self.timeout) as response:
                raw = response.read().decode("utf-8")
        except HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise FalAPIError(f"fal API error ({exc.code}): {detail}") from exc
        except URLError as exc:
            raise FalAPIError(f"fal API request failed: {exc.reason}") from exc

        try:
            payload = json.loads(raw) if raw else {}
        except json.JSONDecodeError as exc:
            raise FalAPIError(f"Expected JSON response from fal API, got: {raw[:200]}") from exc

        if isinstance(payload, dict) and payload.get("error"):
            error = payload["error"]
            if isinstance(error, dict):
                message = error.get("message") or error.get("detail") or json.dumps(error)
            else:
                message = str(error)
            raise FalAPIError(message)
        return payload

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Key {self.api_key}"}

    @staticmethod
    def _extract_items(payload: dict[str, Any] | list[Any]) -> list[dict[str, Any]]:
        if isinstance(payload, list):
            return [item for item in payload if isinstance(item, dict)]
        if not isinstance(payload, dict):
            return []
        for key in ("data", "models", "prices", "items", "results"):
            value = payload.get(key)
            if isinstance(value, list):
                return [item for item in value if isinstance(item, dict)]
        return [payload]


def load_fal_key() -> str | None:
    env_candidates = [
        Path.cwd() / ".env",
        Path.cwd() / ".env.local",
        Path(__file__).resolve().parents[1] / ".env",
        Path(__file__).resolve().parents[1] / ".env.local",
    ]
    seen: set[Path] = set()
    for candidate in env_candidates:
        if candidate in seen or not candidate.is_file():
            continue
        seen.add(candidate)
        value = _read_key_from_env_file(candidate, "FAL_KEY")
        if value:
            return value
    return None


def _read_key_from_env_file(path: Path, key: str) -> str | None:
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        current_key, raw_value = line.split("=", 1)
        if current_key.strip() != key:
            continue
        value = raw_value.strip().strip("'").strip('"')
        if value:
            return value
    return None

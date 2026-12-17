"""The app's only way to Eligo's data: HTTP calls to the Part 8 API (src/eligo/api.py) with httpx.

The API address comes from the environment variable ELIGO_API_URL (default http://localhost:8000), so the same app
runs on a laptop and in the deployed container. Nothing here reads a data file or imports eligo, so the app
container needs no data and no matching code.
"""

import os

import httpx

DEFAULT_API_URL = "http://localhost:8000"
TIMEOUT_S = 120   # starting value: an agent answer in live mode can take several seconds; not measured for the app

# Tests set this to a function returning an httpx.Client (for example FastAPI's TestClient), so the app can run
# against the API without a server. Left as None, a normal httpx.Client is made.
HTTP_FACTORY = None


class ApiError(Exception):
    """A request the API refused or could not answer. code is the API's error code where it gave one."""

    def __init__(self, status, code, message):
        self.status, self.code, self.message = status, code, message
        super().__init__(f"{status} {code}: {message}")


def api_url():
    return os.environ.get("ELIGO_API_URL") or DEFAULT_API_URL


def _message(body):
    """The API's error as (code, message). FastAPI's own 422 gives a list of field errors."""
    detail = body.get("detail") if isinstance(body, dict) else None
    if isinstance(detail, dict):
        return detail.get("code", "error"), detail.get("message", str(detail))
    if isinstance(detail, list):
        parts = [f"{'.'.join(str(x) for x in d.get('loc', [])[1:])}: {d.get('msg', '')}" for d in detail]
        return "invalid_request", "; ".join(parts)
    return "error", str(detail or body)


class EligoClient:
    def __init__(self, base_url=None, http=None):
        self.base_url = base_url or api_url()
        if http is None:
            http = HTTP_FACTORY() if HTTP_FACTORY else httpx.Client(base_url=self.base_url, timeout=TIMEOUT_S)
        self.http = http

    def _send(self, method, path, params=None, json=None, keep_body_on_error=False):
        params = {k: v for k, v in (params or {}).items() if v is not None}
        try:
            r = self.http.request(method, path, params=params, json=json)
        except httpx.HTTPError as e:
            raise ApiError(0, "api_unreachable", f"cannot reach the Eligo API at {self.base_url}: {e}") from e
        try:
            body = r.json()
        except ValueError:
            body = {"detail": r.text}
        if r.is_success:
            return body
        if keep_body_on_error and isinstance(body, dict) and "declined" in body:
            return {**body, "http_status": r.status_code}
        code, message = _message(body)
        raise ApiError(r.status_code, code, message)

    # ---------- reference data
    def health(self):
        return self._send("GET", "/health")

    def conditions(self):
        return self._send("GET", "/conditions")["conditions"]

    def patients(self):
        return self._send("GET", "/patients")["patients"]

    def questions(self):
        return self._send("GET", "/questions")

    # ---------- screening and the agent
    def screen(self, patient_id=None, patient=None, nct_id=None):
        body = {"patient_id": patient_id, "patient": patient, "nct_id": nct_id}
        return self._send("POST", "/screen", json={k: v for k, v in body.items() if v is not None})

    def why(self, screen_id, question, nct_id=None):
        """The agent's answer. A declined answer comes back as a body (with http_status), not as an error."""
        return self._send("GET", f"/screen/{screen_id}/why", params={"question": question, "nct_id": nct_id},
                          keep_body_on_error=True)

    # ---------- trials
    def trials(self):
        return self._send("GET", "/trials")["trials"]

    def trial(self, nct_id):
        return self._send("GET", f"/trials/{nct_id}")

    def criteria(self, nct_id, include_non_criteria=False):
        return self._send("GET", f"/trials/{nct_id}/criteria",
                          params={"include_non_criteria": str(include_non_criteria).lower()})

    def trial_patients(self, nct_id, rollup=None):
        return self._send("GET", f"/trials/{nct_id}/patients", params={"rollup": rollup})

    def extract(self, nct_id):
        """POST /trials/{nct_id}/extract: rules for a trial not extracted yet, held for review (never matched)."""
        return self._send("POST", f"/trials/{nct_id}/extract")

    def held_extraction(self, nct_id):
        """GET /trials/{nct_id}/extract: an earlier held extraction for this trial."""
        return self._send("GET", f"/trials/{nct_id}/extract")

    # ---------- evidence and decisions
    def evidence(self):
        return self._send("GET", "/evidence")

    def decide(self, nct_id, decision, reviewer, note="", patient_id=None, screen_id=None):
        body = {"patient_id": patient_id, "screen_id": screen_id, "nct_id": nct_id, "decision": decision,
                "reviewer": reviewer, "note": note}
        return self._send("POST", "/decisions", json={k: v for k, v in body.items() if v is not None})

    def decisions(self, nct_id=None, patient_id=None):
        return self._send("GET", "/decisions", params={"nct_id": nct_id, "patient_id": patient_id})["decisions"]

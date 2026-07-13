from typing import Any

import pytest

from zhenhai_lexiang_mcp.client import LexiangClient, LexiangError
from zhenhai_lexiang_mcp.settings import LexiangSettings


class Response:
    def __init__(self, status: int, body: dict[str, Any]):
        self.status_code = status
        self._body = body
        self.text = str(body)
        self.content = b""

    def json(self) -> dict[str, Any]:
        return self._body


class Session:
    def __init__(self, request_responses: list[Response]):
        self.posts = 0
        self.request_responses = request_responses
        self.requests: list[dict[str, Any]] = []

    def post(self, *_: Any, **__: Any) -> Response:
        self.posts += 1
        return Response(200, {"access_token": f"token-{self.posts}", "expires_in": 3600})

    def request(self, *_: Any, **kwargs: Any) -> Response:
        self.requests.append(kwargs)
        return self.request_responses.pop(0)


def settings() -> LexiangSettings:
    return LexiangSettings(app_key="key", app_secret="secret", team_id="team", staff_id="staff")


def test_ai_search_uses_staff_header_and_reports_invalid_staff_safely() -> None:
    session = Session([Response(400, {"message": "StaffID 不存在"})])
    client = LexiangClient(settings(), session)
    with pytest.raises(LexiangError, match="StaffID 不存在") as error:
        client.ai_search(query="test", targets=[{"type": "team", "id": "team"}], top_n=1)
    assert session.requests[0]["headers"]["x-staff-id"] == "staff"
    assert "secret" not in str(error.value)


def test_token_is_refreshed_once_after_401() -> None:
    session = Session([Response(401, {"message": "expired"}), Response(200, {"data": {"id": "entry", "attributes": {}}})])
    client = LexiangClient(settings(), session)
    assert client.get_entry("entry")["data"]["id"] == "entry"
    assert session.posts == 2

"""API 인증 테스트."""

import pytest
from unittest.mock import patch


@pytest.mark.anyio
async def test_no_auth_required_when_api_key_empty(client):
    """API_KEY 미설정 시 인증 없이 접근 가능 (개발 모드)."""
    response = await client.get("/health")
    assert response.status_code == 200


@pytest.mark.anyio
async def test_auth_rejects_missing_token(client):
    """API_KEY 설정 시 토큰 없으면 401."""
    with patch("app.auth.settings") as mock_settings:
        mock_settings.API_KEY = "test-secret-key"
        response = await client.get("/companies")
        assert response.status_code == 401


@pytest.mark.anyio
async def test_auth_rejects_wrong_token(client):
    """API_KEY 설정 시 잘못된 토큰이면 401."""
    with patch("app.auth.settings") as mock_settings:
        mock_settings.API_KEY = "test-secret-key"
        response = await client.get(
            "/companies",
            headers={"Authorization": "Bearer wrong-key"},
        )
        assert response.status_code == 401


@pytest.mark.anyio
async def test_auth_accepts_correct_token(client):
    """API_KEY 설정 시 올바른 토큰이면 통과."""
    with patch("app.auth.settings") as mock_settings:
        mock_settings.API_KEY = "test-secret-key"
        response = await client.get(
            "/companies",
            headers={"Authorization": "Bearer test-secret-key"},
        )
        assert response.status_code == 200

import socket
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.web.launcher import MCPProcessSupervisor


def test_port_availability():
    supervisor = MCPProcessSupervisor()
    # Check random high unused port
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        unused_port = s.getsockname()[1]

    assert supervisor.is_port_available("127.0.0.1", unused_port) is True

    # When port is occupied
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", unused_port))
        s.listen(1)
        assert supervisor.is_port_available("127.0.0.1", unused_port) is False


@pytest.mark.asyncio
async def test_supervisor_healthcheck():
    supervisor = MCPProcessSupervisor()

    with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
        mock_get.return_value.status_code = 200
        is_healthy = await supervisor.check_health()
        assert is_healthy is True
        mock_get.assert_called_with(supervisor.health_url)

    with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
        mock_get.side_effect = Exception("Connection refused")
        is_healthy = await supervisor.check_health()
        assert is_healthy is False


def test_supervisor_uses_settings_defaults():
    supervisor = MCPProcessSupervisor()
    assert supervisor.host == "127.0.0.1"
    assert supervisor.port == 8001
    assert supervisor.url == "http://127.0.0.1:8001/mcp"
    assert supervisor.health_url == "http://127.0.0.1:8001/health"


def test_mcp_server_health_endpoint():
    from starlette.testclient import TestClient

    from src.server.mcp_server import mcp

    app = mcp.http_app(transport="streamable-http")
    with TestClient(app) as client:
        resp = client.get("/health")
        assert resp.status_code == 200
        assert resp.json() == {"status": "ok"}


@pytest.mark.asyncio
async def test_supervisor_spawn_and_terminate():
    supervisor = MCPProcessSupervisor()

    mock_process = MagicMock()
    mock_process.pid = 99999
    mock_process.poll.return_value = None

    with (
        patch.object(supervisor, "is_port_available", return_value=True),
        patch("subprocess.Popen", return_value=mock_process) as mock_popen,
        patch.object(supervisor, "check_health", new_callable=AsyncMock) as mock_health,
    ):
        mock_health.side_effect = [False, True]

        await supervisor.ensure_started()

        assert supervisor.child_process is not None
        assert supervisor.pid == 99999
        mock_popen.assert_called_once()
        _, kwargs = mock_popen.call_args
        assert kwargs["env"]["FASTMCP_PORT"] == str(supervisor.port)
        assert kwargs["env"]["FASTMCP_HOST"] == str(supervisor.host)

    # Now terminate
    with patch("os.kill"):
        supervisor.stop()
        mock_process.terminate.assert_called_once()
        assert supervisor.child_process is None
        assert supervisor.pid is None

"""Real loopback HTTP regression for proxy error classification and retries."""
import asyncio

import pytest

from services.ship_proxy import ShipProxy, ShipProxyError


@pytest.mark.parametrize("modes, expected_status", [
    (["stall", "stall"], 504),
    (["disconnect", "disconnect"], 502),
    (["stall", "ok"], None),
    (["unavailable", "unavailable"], 503),
])
def test_real_transport_retry(modes, expected_status, monkeypatch):
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    monkeypatch.setenv("no_proxy", "127.0.0.1")

    async def exercise():
        calls = []
        handlers = []

        async def handle(reader, writer):
            handlers.append(asyncio.current_task())
            try:
                await reader.readuntil(b"\r\n\r\n")
                mode = modes[len(calls)]
                calls.append(mode)
                if mode == "stall":
                    await reader.read()  # no HTTP response until client times out
                elif mode == "ok":
                    writer.write(b"HTTP/1.1 200 OK\r\nContent-Length: 17\r\nConnection: close\r\n\r\n{\"data\":{\"rt\":1}}")
                    await writer.drain()
                elif mode == "unavailable":
                    writer.write(b"HTTP/1.1 503 Service Unavailable\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
                    await writer.drain()
                # disconnect: close before any response headers
            finally:
                writer.close()
                await writer.wait_closed()

        server = await asyncio.start_server(handle, "127.0.0.1", 0)
        port = server.sockets[0].getsockname()[1]
        proxy = ShipProxy(base_url=f"http://127.0.0.1:{port}", timeout=0.3,
                          max_retries=2, retry_delay=0)
        try:
            if expected_status is None:
                assert await proxy._request("GET", "test") == {"rt": 1}
            else:
                with pytest.raises(ShipProxyError) as exc:
                    await proxy._request("GET", "test")
                assert exc.value.status_code == expected_status
            assert calls == modes
        finally:
            server.close()
            await server.wait_closed()
            for task in handlers:
                if not task.done():
                    task.cancel()
            await asyncio.gather(*handlers, return_exceptions=True)

    asyncio.run(exercise())

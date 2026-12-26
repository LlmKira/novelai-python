import asyncio
import io
import json
import zipfile
from unittest import mock

import pytest
from curl_cffi.requests import AsyncSession

from novelai_python import GenerateImageInfer, _retry
from novelai_python.sdk.schema import close_stream


def _response(status: int, content: bytes, content_type: str):
    response = mock.Mock()
    response.status_code = status
    response.headers = {"Content-Type": content_type}
    response.content = content
    response.json = lambda: json.loads(content)
    return response


@pytest.mark.asyncio
async def test_retry_after_500_reuses_the_callers_open_session(monkeypatch):
    async def no_wait(_):
        return None

    monkeypatch.setattr(_retry.asyncio, "sleep", no_wait)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("image_0.webp", b"RIFF....WEBP")
    session = AsyncSession()
    post = mock.AsyncMock(
        side_effect=[
            _response(500, b'{"statusCode": 500, "message": "Error generating image"}', "application/json"),
            _response(200, buf.getvalue(), "binary/octet-stream"),
        ]
    )
    monkeypatch.setattr(session, "post", post)
    resp = await GenerateImageInfer.build_generate("1girl").request(session)
    assert post.await_count == 2
    assert resp.files == [("image_0.webp", b"RIFF....WEBP")]
    assert not session._closed  # the caller owns it
    await session.close()


@pytest.mark.asyncio
async def test_partial_stream_can_close_while_the_server_waits():
    """A real curl-cffi response must release the only slot in the caller's pool."""
    disconnected = asyncio.Event()

    async def handle(reader, writer):
        try:
            request = await reader.readuntil(b"\r\n\r\n")
            writer.write(b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\nConnection: close\r\n\r\n")
            if request.startswith(b"GET /partial "):
                writer.write(b"a")
                await writer.drain()
                try:
                    await reader.read()
                except ConnectionResetError:
                    pass
                disconnected.set()
            else:
                writer.write(b"ok")
                await writer.drain()
        finally:
            writer.close()

    async with await asyncio.start_server(handle, "127.0.0.1", 0) as server:
        base = f"http://127.0.0.1:{server.sockets[0].getsockname()[1]}"
        async with AsyncSession(max_clients=1, trust_env=False) as session, asyncio.timeout(5):
            response = await session.get(f"{base}/partial", stream=True)
            await close_stream(response)
            await disconnected.wait()
            assert (await session.get(f"{base}/next")).content == b"ok"

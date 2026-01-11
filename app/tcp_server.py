import asyncio
import json
import logging
from typing import Optional

from app.config import settings

logger = logging.getLogger("app.tcp")


class TcpHub:
    """
    精简 TCP 服务：
      - 监听 UAV_BIND_HOST:UAV_PORT
      - 维护单个连接（机载电脑客户端），负责转发原始字节
      - 收到消息尝试 JSON 解析，若含 lat/lng/alt 则记录无人机位置
    """

    def __init__(self) -> None:
        self._server: Optional[asyncio.AbstractServer] = None
        self._client_writer: Optional[asyncio.StreamWriter] = None
        self._last_position: Optional[dict] = None
        self._stopping = asyncio.Event()

    async def start(self) -> None:
        self._stopping.clear()
        self._server = await asyncio.start_server(self._handle_client, settings.uav_bind_host, settings.uav_port)
        addr = ", ".join(str(sock.getsockname()) for sock in self._server.sockets or [])
        logger.info("TCP hub listening on %s", addr)

    async def stop(self) -> None:
        self._stopping.set()
        if self._client_writer:
            try:
                self._client_writer.close()
                await self._client_writer.wait_closed()
            except Exception:
                pass
            self._client_writer = None
        if self._server:
            self._server.close()
            await self._server.wait_closed()
            self._server = None

    async def _handle_client(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        peer = writer.get_extra_info("peername")
        self._client_writer = writer
        logger.info("TCP client connected: %s", peer)
        try:
            while not self._stopping.is_set():
                data = await reader.read(4096)
                if not data:
                    break
                logger.info("Recv from %s (HEX): %s", peer, data.hex())
                self._try_parse_json(data)
        except Exception as exc:
            logger.warning("TCP client error %s: %s", peer, exc)
        finally:
            logger.info("TCP client disconnected: %s", peer)
            self._client_writer = None
            try:
                writer.close()
                await writer.wait_closed()
            except Exception:
                pass

    def _try_parse_json(self, data: bytes) -> None:
        """尝试将机载端消息按 JSON 解析，提取 lat/lng/alt。"""
        try:
            text = data.decode("utf-8", errors="ignore").strip()
            if not text:
                return
            for line in text.splitlines():
                line = line.strip()
                if not line:
                    continue
                obj = json.loads(line)
                if isinstance(obj, dict) and "lat" in obj and "lng" in obj:
                    alt = obj.get("alt", 0.0)
                    try:
                        lat = float(obj["lat"])
                        lng = float(obj["lng"])
                        alt = float(alt)
                    except Exception:
                        continue
                    if lat == 0 and lng == 0:
                        self._last_position = None
                        logger.info("Ignored zero UAV position update (likely indoor/disconnected)")
                        continue
                    self._last_position = {"lat": lat, "lng": lng, "alt": alt}
                    logger.info("UAV position updated from client JSON: lat=%.6f lng=%.6f alt=%.1f", lat, lng, alt)
        except Exception as exc:
            logger.warning("等待小程序返回终点信息（JSON 解析失败: %s）", exc)

    async def send_raw(self, data: bytes) -> None:
        """发送原始字节到机载客户端（如果已连接）。"""
        if not self._client_writer:
            logger.warning("No TCP client connected; send_raw skipped")
            return
        try:
            self._client_writer.write(data)
            await self._client_writer.drain()
            logger.info("Sent %d bytes to client", len(data))
        except Exception as exc:
            logger.error("send_raw failed: %s", exc)

    def get_last_position(self) -> Optional[dict]:
        """返回最近一次从机载端解析的坐标；若没有则返回 None。"""
        return self._last_position


tcp_hub = TcpHub()

# Logistics Drone Routing Backend

FastAPI 服务，用于接收小程序上传的起点/终点坐标，并调用腾讯地图规划尽量沿主干道且距离尽量短的路线。

## 本地运行
1. 配置环境变量（可复制 `.env.example`）：  
   - `TENCENT_MAP_KEY`：腾讯位置服务 WebService 密钥。  
   - `HOST` / `PORT`：可选，默认 `0.0.0.0:8001`。
2. 安装依赖：`pip install -r requirements.txt`
3. 启动：`uvicorn app.main:app --host 0.0.0.0 --port 8001`

部署到公网域名 `http://11659oqht7404.vicp.fun` 时，将 `--port` 改为你的服务端口或在进程管理器中配置。

## API
- `GET /health` 健康检查。
- `POST /route` 规划路线  
  Body:
  ```json
  {
    "start": { "lat": 31.2304, "lng": 121.4737 },
    "end":   { "lat": 31.2400, "lng": 121.4800 },
    "preference": "main_roads"
  }
  ```
  `preference` 可选：`main_roads`（默认，倾向主干道/少转弯）、`shortest`（纯距离最短）。

  示例返回：
  ```json
  {
    "strategy": "main_roads",
    "distance_m": 2530,
    "duration_s": 820,
    "polyline": [{ "lat": 31.23, "lng": 121.47 }, ...],
    "steps": [
      { "instruction": "沿南京东路向东", "road_name": "南京东路", "distance_m": 320, "duration_s": 120 }
    ],
    "source_policy": 0
  }
  ```

## 路线偏好策略
- `main_roads`：先取腾讯“最快”策略，再以“最短”兜底；对候选路线按“距离 + 转弯惩罚”评分，倾向主干道、少转弯。
- `shortest`：直接选择距离最短的路线。

> 说明：腾讯路线返回的 polyline 是增量编码，服务端已解码为经纬度序列，前端可以直接绘制。若未来需要避让特定高楼，可在前端提供需绕行区域，在评分时增加惩罚即可。

# QQ Bot WebAPI

基于 FastAPI 的 QQ 机器人 Webhook 服务，使用官方 SDK `qq-botpy`。

## 项目结构

```
endfield-tool-bot/
├── app/
│   ├── __init__.py
│   ├── main.py              # FastAPI 入口
│   ├── config.py            # 配置管理
│   ├── api/
│   │   ├── __init__.py
│   │   ├── routes.py        # 路由定义
│   │   └── deps.py          # 依赖注入
│   ├── core/
│   │   ├── __init__.py
│   │   ├── security.py      # 签名验证
│   │   └── exceptions.py    # 异常处理
│   ├── handlers/
│   │   ├── __init__.py
│   │   ├── event_handler.py # 事件处理器
│   │   └── message_handler.py
│   ├── models/
│   │   ├── __init__.py
│   │   ├── events.py        # 事件模型
│   │   └── responses.py     # 响应模型
│   ├── services/
│   │   ├── __init__.py
│   │   └── qqbot_service.py # QQ Bot API 服务
│   └── utils/
│       ├── __init__.py
│       └── logger.py        # 日志工具
├── tests/
│   ├── __init__.py
│   └── test_main.py
├── .env.example
├── requirements.txt
├── Dockerfile
├── docker-compose.yml
└── README.md
```

## 快速开始

### 1. 环境准备

```bash
# 创建虚拟环境
python -m venv .venv
source .venv/bin/activate  # macOS/Linux

# 安装依赖
pip install -r requirements.txt
```

### 2. 配置

复制配置文件并填写机器人信息：

```bash
cp .env.example .env
```

编辑 `.env` 文件：

```env
# QQ Bot 配置
QQBOT_APP_ID=your_app_id
QQBOT_APP_SECRET=your_app_secret

# 服务配置
SERVER_HOST=0.0.0.0
SERVER_PORT=8002
DEBUG=false
```

### 3. 运行

```bash
# 开发模式
python -m app.main

# 或使用 uvicorn
uvicorn app.main:app --host 0.0.0.0 --port 8002 --reload
```

### 4. 验证

访问 http://localhost:8002/api/health 检查服务状态。

## Docker 部署

### 构建镜像

```bash
docker build -t qqbot-webapi:latest .
```

### 使用 docker-compose

```bash
# 启动服务
docker-compose up -d

# 查看日志
docker-compose logs -f

# 停止服务
docker-compose down
```

## Webhook 配置

在 QQ 开放平台的「回调配置」中填写：

```
https://your-domain.com/qqbot/webhook/callback
```

### 回调事件

项目支持以下事件类型：

| 事件类型 | 说明 |
|---------|------|
| `AT_MESSAGE_CREATE` | 频道 @ 消息 |
| `GROUP_AT_MESSAGE_CREATE` | 群聊 @ 消息 |
| `C2C_MESSAGE_CREATE` | 单聊消息 |
| `READY` | 连接就绪 |

## API 接口

### 健康检查

```
GET /api/health
```

### Webhook 回调

```
POST /qqbot/webhook/callback
```

### 发送消息

```
POST /api/message/guild?channel_id=xxx&content=xxx
POST /api/message/group?group_openid=xxx&content=xxx
POST /api/message/c2c?openid=xxx&content=xxx
```

## 自定义事件处理

在 `app/handlers/event_handler.py` 中注册自定义处理器：

```python
@event_handler.register("AT_MESSAGE_CREATE")
async def handle_at_message(event: GuildMessageEvent):
    # 处理 @ 消息
    content = event.content
    # ... 业务逻辑
```

## 开发说明

### 代码规范

- 使用 Python 3.11+
- 遵循 PEP 8 代码风格
- 使用 pydantic 进行数据验证
- 使用类型注解

### 测试

```bash
pytest tests/
```

## 许可证

MIT License

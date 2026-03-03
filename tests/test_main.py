# -*- coding: utf-8 -*-
"""
API 路由测试
"""
import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def client():
    """创建测试客户端"""
    return TestClient(app)


class TestHealthCheck:
    """健康检查接口测试"""

    def test_health_check(self, client):
        """测试健康检查接口"""
        response = client.get("/api/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert "version" in data
        assert "timestamp" in data


class TestRootEndpoint:
    """根路径接口测试"""

    def test_root(self, client):
        """测试根路径"""
        response = client.get("/api/")
        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "QQ Bot WebAPI"
        assert data["status"] == "running"


class TestWebhookCallback:
    """Webhook 回调接口测试"""

    def test_callback_without_signature(self, client):
        """测试无签名的回调请求"""
        response = client.post(
            "/qqbot/webhook/callback",
            json={"t": "AT_MESSAGE_CREATE", "d": {}},
        )
        # 应该返回 401 未授权
        assert response.status_code == 401

    def test_callback_with_invalid_signature(self, client):
        """测试无效签名的回调请求"""
        response = client.post(
            "/qqbot/webhook/callback",
            json={"t": "AT_MESSAGE_CREATE", "d": {}},
            headers={
                "X-Signature": "invalid_signature",
                "X-Timestamp": "1234567890",
            },
        )
        # 应该返回 401 未授权
        assert response.status_code == 401

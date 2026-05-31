# JWT 鉴权扩展方案

## 概述

本文档说明如何将 API Key 鉴权中间件（stub）扩展为真实的 JWT 验证机制。

## JWT 验证流程

1. **JWT 解析**：从请求头 `Authorization: Bearer <token>` 提取 JWT
2. **签名校验**：使用密钥验证 JWT 签名是否有效
3. **过期检查**：验证 Token 是否已过期（exp claim）
4. **提取 Claims**：从 Token 中提取用户信息（如 doctor_id, department 等）

## 配置项

在 `.env` 文件中添加：

```bash
# JWT Configuration
JWT_SECRET_KEY=your_256_bit_secret_key_here
JWT_ALGORITHM=HS256
JWT_EXPIRATION_HOURS=24
```

## 依赖

需要添加 `python-jose` 到 `requirements.txt`：

```bash
pip install python-jose[cryptography]
```

## 实现步骤

### 1. 修改 auth.py

将 `_verify_api_key` 方法替换为 JWT 验证逻辑：

```python
from jose import jwt, JWTError

def _verify_token(self, token: str) -> bool:
    """Verify JWT token"""
    try:
        secret = os.getenv("JWT_SECRET_KEY")
        algorithm = os.getenv("JWT_ALGORITHM", "HS256")

        payload = jwt.decode(token, secret, algorithms=[algorithm])

        # Check expiration
        exp = payload.get("exp")
        if exp and datetime.utcnow().timestamp() > exp:
            return False

        # Extract claims for logging/auditing
        self.current_user = payload.get("sub")
        return True

    except JWTError:
        return False
```

### 2. 注意事项

- **不要硬编码 Secret**：始终从环境变量读取
- **Algorithm 选择**：使用 HS256（HMAC + SHA-256），不要使用 none 算法
- **时效控制**：设置合理的 Token 过期时间（如 24 小时）
- **敏感信息**：不要在 Token 中存储密码等敏感信息
- **日志记录**：记录 Token 验证失败的原因（审计用）

### 3. 安全建议

1. Token 过期时间不宜过长（建议 24 小时内）
2. 敏感操作可要求二次验证
3. 记录所有鉴权失败尝试（防暴力破解）
4. 生产环境建议使用 RS256（非对称密钥）

## 测试

```bash
# 生成测试 Token
python -c "
from jose import jwt
import time
payload = {'sub': 'doctor_001', 'exp': int(time.time()) + 3600}
token = jwt.encode(payload, 'secret', algorithm='HS256')
print(token)
"
```
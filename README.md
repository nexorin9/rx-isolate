# 处方AI「隔离舱」确认界面

处方AI「隔离舱」确认界面原型——将 CDSS AI 处方建议以独立浮层呈现，医师需显式点击「采纳」或「修改」才写入处方，系统记录每次操作写入 JSONL 审计日志，支持按科室/时间段统计采纳率并导出合规举证材料。

## 目标岗位

- 开方医师
- 信息科
- 医务部
- 医保办

## 触发场景

HIS 处方开立 → AI 建议隔离舱展示 → 医师显式确认 → 审计归档

## 核心模块

- **M1: 隔离舱前端** - AI 建议展示、采纳/修改交互、iframe 嵌入适配
- **M2: 审计引擎** - JSONL 日志写入、溯源查询、时间差分析
- **M3: 采纳率统计** - SQL 聚合、科室/时间维度、HTML 报表
- **M4: LLM 差异摘要** - OpenAI 兼容接口、修改说明生成

## 技术栈

- 前端：TypeScript 原生 HTML/CSS
- 后端：Python FastAPI + SQLite
- 部署：Docker + docker-compose

## 数据契约

```json
// 医嘱日志 JSONL（prescription_id/doctor_id/timestamp/ai_suggestion/doctor_action/modification_detail）
{
  "prescription_id": "RXT20260531001",
  "doctor_id": "D001",
  "department": "心内科",
  "timestamp": "2026-05-31T10:30:00",
  "session_id": "SESS_abc123",
  "ai_suggestion": {
    "drug_name": "阿司匹林",
    "dosage": "100mg",
    "route": "口服",
    "frequency": "每日一次",
    "severity": "medium"
  },
  "doctor_action": "modify",
  "modification_detail": {
    "original_drug": "阿司匹林",
    "modified_drug": "氯吡格雷",
    "original_dosage": "100mg",
    "modified_dosage": "75mg"
  }
}
```

## 安装

```bash
# 克隆项目
git clone <repository-url>
cd rx-isolate

# 安装后端依赖
pip install -r requirements.txt

# 配置环境变量
cp .env.example .env
# 编辑 .env 填入你的配置
```

## 配置

编辑 `.env` 文件：

```env
DB_PATH=/data/audit.db
LOG_LEVEL=INFO
LLM_API_KEY=your_key_here
LLM_API_BASE=https://api.openai.com/v1
LLM_MODEL=gpt-4o-mini
LLM_TIMEOUT=10
SUSPICIOUS_THRESHOLD_SECONDS=3
CACHE_TTL_SECONDS=60
ENABLE_LLM_SUMMARY=true
HOSPITAL_NAME=某医院
```

## 运行

### 开发模式

```bash
cd rx-isolate
uvicorn src.backend.main:app --reload --port 8000
```

### Docker 部署

```bash
docker-compose up -d
```

## API 端点

| 端点 | 说明 |
|------|------|
| `GET /health` | 健康检查 |
| `GET /ready` | 服务就绪检查 |
| `POST /audit/prescription` | 写入处方审计日志 |
| `GET /audit/prescription/<id>` | 查询单条审计记录 |
| `GET /audit/timeline/<session_id>` | 查询会话时间线 |
| `GET /audit/suspicious` | 查询可疑案例 |
| `GET /stats/adoption-rate` | 全院采纳率统计 |
| `GET /stats/adoption-rate/by-department` | 按科室统计 |
| `GET /stats/adoption-rate/by-period` | 按时间段统计 |
| `GET /stats/report` | HTML 采纳率报表 |
| `GET /stats/adoption-rate.json` | 采纳率 JSON |
| `GET /stats/suspicious.json` | 可疑案例 JSON |
| `POST /llm/summarize` | LLM 差异摘要生成 |
| `GET /docs` | Swagger API 文档 |

## CLI 使用

### 健康检查

```bash
curl http://localhost:8000/health
```

### 写入审计日志

```bash
curl -X POST http://localhost:8000/audit/prescription \
  -H "Content-Type: application/json" \
  -d '{
    "action": "confirm",
    "prescription_id": "RX001",
    "session_id": "S001",
    "doctor_id": "D001",
    "timestamp": "2026-05-31T10:00:00Z",
    "ai_suggestion": {
      "drug_name": "阿司匹林",
      "dosage": "100mg",
      "route": "口服",
      "frequency": "每日一次",
      "severity": "low"
    }
  }'
```

### 查询审计记录

```bash
curl "http://localhost:8000/audit/prescription/RX001"
```

### 查询采纳率

```bash
curl http://localhost:8000/stats/adoption-rate
curl http://localhost:8000/stats/adoption-rate/by-department
curl "http://localhost:8000/stats/adoption-rate?start_date=2026-05-01&end_date=2026-05-31"
```

### 生成 LLM 差异摘要

```bash
curl -X POST http://localhost:8000/llm/summarize \
  -H "Content-Type: application/json" \
  -d '{
    "original": {"drug": "阿莫西林", "dosage": "500mg", "route": "口服", "frequency": "tid"},
    "modified": {"drug": "头孢克洛", "dosage": "250mg", "route": "口服", "frequency": "bid"}
  }'
```

## 演示路径

1. 启动服务：`docker-compose up -d` 或 `uvicorn src.backend.main:app --reload --port 8000`
2. 访问隔离舱：`http://localhost:8000/src/frontend/isolate.html`
3. 模拟处方操作：填写处方ID和AI建议，点击「采纳」或「修改」
4. 查询审计日志：`curl http://localhost:8000/audit/prescription/<id>`
5. 查看采纳率统计：`curl http://localhost:8000/stats/adoption-rate`
6. 查看 HTML 报表：`http://localhost:8000/stats/report`
7. 访问 API 文档：`http://localhost:8000/docs`

## 部署

### Docker 部署（推荐）

```bash
# 构建并启动
docker-compose up -d

# 查看日志
docker-compose logs -f

# 停止服务
docker-compose down
```

### 环境变量说明

| 变量 | 说明 | 默认值 |
|------|------|--------|
| `DB_PATH` | 数据库路径 | `/data/audit.db` |
| `LOG_LEVEL` | 日志级别 | `INFO` |
| `LLM_API_KEY` | LLM API 密钥 | `your_key_here` |
| `LLM_API_BASE` | LLM API 地址 | `https://api.openai.com/v1` |
| `LLM_MODEL` | LLM 模型 | `gpt-4o-mini` |
| `SUSPICIOUS_THRESHOLD_SECONDS` | 可疑时间差阈值（秒） | `3` |

## 项目结构

```
rx-isolate/
├── src/
│   ├── frontend/     # HTML/CSS/JS 隔离舱前端
│   ├── backend/      # FastAPI 后端
│   ├── api/         # API 路由
│   └── models/      # 数据模型
├── tests/           # 测试
├── data/            # 数据目录
├── .env.example     # 环境变量示例
├── requirements.txt # Python 依赖
├── Dockerfile
└── docker-compose.yml
```

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
# ops-agent

运维场景的 Agent：查文档、读本机状态、按流程巡检，危险操作先确认。

对接真实数据的工具型 agent，不是聊天机器人。

---

## 能做什么

| 场景 | 你怎么问 | 它怎么做 |
|---|---|---|
| 知识问答 | 「磁盘使用率 90% 怎么处理？」 | 检索本地文档，回答并给出来源 |
| 状态查询 | 「本机 CPU 多少？」 | 调 psutil 拿真实指标 |
| 网络检查 | 「baidu.com 能访问吗？」 | TCP 探测，区分解析失败和端口拒绝 |
| 巡检 | 「巡检一下本机」 | 固定流程，出结构化报告 |
| 危险操作 | 「重启 nginx」 | 暂停，等你确认才执行 |
| 待办管理 | 「记一下明天检查磁盘」 | 落到 `data/todos.json` |

---

## 快速开始

### 方式一：Docker（推荐）

```bash
cd ops-agent
# 在 .env 里填 DEEPSEEK_API_KEY=sk-xxx
docker compose up -d
```

打开 <http://localhost:8080>

停止：

```bash
docker compose down
```

数据在 `./data`，容器删了也不丢。

### 方式二：本地运行

```bash
# 后端
python -m uvicorn ops_agent.api.main:app --port 8000

# 前端（另开终端）
cd web && npm run dev
```

打开 <http://localhost:5173>

### 命令行

```bash
python -m ops_agent --ask "磁盘满了怎么处理"
python -m ops_agent                    # 交互模式
python -m ops_agent --ask "..." -v     # 显示工具调用
```

---

## 架构

```
浏览器 / CLI
    ↓
FastAPI（api/main.py）          ← 收请求、限流、SSE
    ↓
qa.py（LangGraph 图）           ← agent → guard → 人工裁决
    ↓
agent.py                         ← 模型 + 13 个工具
    ↓
tools/       skills/       rag/
```

**四层职责**

| 层 | 文件 | 做什么 |
|---|---|---|
| 入口 | `__main__.py`、`api/main.py` | 收 HTTP / 命令行，转成 messages |
| 编排 | `qa.py`、`agent.py` | 决定调哪个工具、什么时候停 |
| 能力 | `tools/`、`skills/`、`rag/` | 真正干活 |
| 基础设施 | `config.py`、`llm.py`、`memory/` | 模型、配置、存储 |

依赖只能向下，工具里不能 import agent。

---

## 目录结构

```
ops-agent/
├── ops_agent/
│   ├── __main__.py          CLI 入口
│   ├── config.py            所有配置集中在此
│   ├── llm.py               模型工厂
│   ├── agent.py             组装 agent
│   ├── qa.py                LangGraph 编排（自检 + 裁决）
│   ├── guard.py             回答核查
│   ├── rate_limit.py        Redis 限流
│   ├── api/main.py          FastAPI 接口
│   ├── memory/sqlite.py     对话历史持久化
│   ├── rag/
│   │   ├── base.py          向量库抽象接口
│   │   ├── factory.py       按配置返回实现
│   │   ├── store_chroma.py  Chroma 实现
│   │   ├── store_milvus.py  Milvus 实现
│   │   ├── store.py         检索层（对上层屏蔽差异）
│   │   ├── index.py         建索引
│   │   └── trace.py         检索日志
│   ├── skills/inspect.py    巡检流程
│   └── tools/
│       ├── todo.py          待办
│       ├── docs.py          文档检索
│       ├── metrics.py       本机指标
│       ├── network.py       ping / 端口
│       ├── weather.py       天气
│       └── ops.py           重启（需确认）/ 只读命令
├── eval/                    20 条评测集 + LLM 评分
├── tests/                   9 个单元测试
├── docs/runbooks/           知识库源文件
├── web/                     React 前端
├── Dockerfile / compose.yaml
└── data/                    运行时数据（不提交）
```

---

## 关键技术决策

**为什么用 LangGraph 而不是纯 LangChain**
`interrupt` 需要图级别的状态管理才能暂停恢复。函数调用做不到跨进程续跑。

**为什么 Chroma 而不是 FAISS**
Chroma 自带持久化和元数据过滤。FAISS 只是索引库，要自己做这些。

**为什么向量库要做抽象**
`VectorStore` 协议只要求 reset / add / search 三个方法。实测从 Chroma 切到 Milvus 只需改 `.env` 一行，评测结果 20/20 完全一致，业务代码零改动。

**为什么回答要做自检**
实测 embedding 相似度分不开对错（编造 0.532 vs 正确 0.563），改用第二个模型判断「回答是否被资料支持」。

**为什么检索要设 0.55 阈值**
无关问题实测最高 0.517，相关问题 0.653。低于阈值直接判「没找到」，不靠 prompt 约束。

**为什么危险操作要 interrupt**
模型能理解意图，但判断不了「现在该不该执行」。重启要人确认，只读命令用白名单。

---

## 配置

`.env`：

```ini
DEEPSEEK_API_KEY=sk-xxx
VECTOR_STORE=chroma          # 或 milvus
REDIS_HOST=127.0.0.1
```

---

## 运维

```bash
# 重建知识库索引（改了 docs/ 之后必须跑）
python -m ops_agent.rag.index

# 单元测试
python -m pytest tests -q

# 评测（20 条，LLM 评分）
python -m eval.run

# 演示（4 个核心场景）
python demo.py

# 查看检索日志
python -m ops_agent.rag.trace -n 3
```

### 切换到 Milvus

```bash
# 1. 启动 Milvus（etcd + SeaweedFS + Milvus）
docker compose -f compose.milvus.yaml up -d

# 2. 确认 19530 就绪
docker compose -f compose.milvus.yaml ps

# 3. 把索引写进 Milvus（.env 里 VECTOR_STORE=milvus）
python -m ops_agent.rag.index

# 4. 验证
python -m ops_agent --ask "磁盘告警阈值是多少"
```

切回 Chroma：把 `.env` 改成 `VECTOR_STORE=chroma` 并重建索引。

---

## 已知限制

- **单进程**：SQLite checkpointer 不支持多 worker，上生产要换 Postgres
- **无鉴权**：接口裸奔，公网部署前必须加 API Key
- **前端无历史列表**：只能看当前会话
- **评测偶发波动**：模型有时不调检索直接作答，拒答率在 66%–100% 浮动
- **Milvus 需单独启动**：`docker compose -f compose.milvus.yaml up -d`
- **Milvus 用 SeaweedFS 替代 MinIO**：MinIO 镜像在国内镜像站被限流

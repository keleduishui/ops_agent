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




## 配置

`.env`：

```ini
DEEPSEEK_API_KEY=sk-xxx
VECTOR_STORE=chroma          # 或 milvus
REDIS_HOST=127.0.0.1
```



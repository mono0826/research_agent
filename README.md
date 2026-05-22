# 论文精读与综述生成系统

基于 **CrewAI** 的多智能体文献研究系统：输入研究方向后，自动检索 arXiv / Semantic Scholar 论文，计算与方向的相关度，在前端以**知识图谱**展示关联，并由多智能体协作生成文献综述。

## 架构

```mermaid
flowchart LR
  User[用户输入研究方向] --> API[FastAPI]
  API --> Search[论文检索]
  Search --> QF[千帆 web_search]
  QF --> Rel[语义向量相关度]
  Rel --> Graph[知识图谱构建]
  API --> Crew[CrewAI 多智能体]
  Crew --> Scout[文献检索专家]
  Crew --> Analyst[论文精读分析师]
  Crew --> Writer[综述撰写专家]
  Graph --> FE[React + ECharts 图谱]
  Crew --> FE
```

### CrewAI 智能体

| 智能体 | 职责 |
|--------|------|
| 文献检索专家 | 调用 `paper_search` 工具检索论文并整理列表 |
| 论文精读分析师 | 对高相关论文做结构化精读 |
| 综述撰写专家 | 输出 Markdown 格式中文文献综述 |

### 相关度与图谱

- **相关度**：基于 Embedding 语义向量相似度（标题+摘要，标题加权），支持中英文研究方向；无 API 时自动回退 BM25
- **图谱节点**：研究方向（中心）、论文、关键词
- **图谱边**：方向—论文（粗细 = 相关度）、论文—关键词、高相关论文之间的主题相近边

## 环境要求

- Python 3.10 – 3.13
- [uv](https://docs.astral.sh/uv/)（Python 依赖与虚拟环境管理）
- Node.js 18+
- OpenAI 兼容 API Key（用于 CrewAI 综述；不配置时仍可使用检索与图谱，综述为模板版）

### 安装 uv（Windows）

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

安装后重启终端，执行 `uv --version` 确认可用。

## 快速开始

### 1. 后端（uv）

```powershell
cd backend
copy .env.example .env
# 编辑 .env，设置 OPENAI_API_KEY、OPENAI_API_BASE（可选）、OPENAI_MODEL_NAME

# 创建 .venv 并安装依赖（依据 pyproject.toml / uv.lock）
uv sync

# 在虚拟环境中启动服务
uv run uvicorn app.main:app --reload --port 8000
```

常用 uv 命令：

| 命令 | 说明 |
|------|------|
| `uv sync` | 按锁文件安装依赖，创建/更新 `.venv` |
| `uv add <包名>` | 添加依赖并更新锁文件 |
| `uv run <命令>` | 在项目虚拟环境中执行命令 |
| `uv lock` | 仅更新 `uv.lock`，不安装 |

或使用脚本（内部已调用 `uv sync` + `uv run`）：

```powershell
.\scripts\start-backend.ps1
```

### 2. 前端

```powershell
cd frontend
npm install
npm run dev
```

浏览器打开 http://localhost:5173

### 3. API 示例

```bash
curl -X POST http://127.0.0.1:8000/api/research \
  -H "Content-Type: application/json" \
  -d "{\"direction\": \"retrieval augmented generation for domain QA\"}"
```

## 项目结构

```
research_agent/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI 入口
│   │   ├── crew/                # CrewAI 智能体与任务
│   │   ├── services/            # 检索、相关度、图谱
│   │   └── tools/               # paper_search 工具
│   ├── pyproject.toml       # 项目依赖（uv 主配置）
│   ├── uv.lock              # 锁文件（uv sync 生成）
│   └── requirements.txt     # pip 回退用，与 pyproject 同步
├── frontend/
│   └── src/
│       ├── App.tsx
│       └── components/
│           ├── RelevanceGraph.tsx   # ECharts 力导向图谱
│           └── PaperList.tsx
└── scripts/
```

## 配置说明

| 变量 | 说明 |
|------|------|
| `QIANFAN_API_KEY` | **必填（推荐）** 千帆 API Key，用于 [AI 搜索](https://qianfan.baidubce.com/v2/ai_search/web_search) |
| `QIANFAN_SEARCH_URL` | 搜索接口地址，默认千帆 `web_search` |
| `QIANFAN_SEARCH_EDITION` | `standard`（完整）或 `lite`（低延迟） |
| `QIANFAN_SEARCH_RECENCY` | 时间筛选：`week` / `month` / `semiyear` / `year`，留空不限制 |
| `PAPER_SEARCH_PROVIDER` | `qianfan` / `arxiv` / `hybrid` |
| `OPENAI_API_KEY` | LLM API 密钥（CrewAI 综述） |
| `OPENAI_API_BASE` | 兼容 OpenAI 的 Base URL |
| `OPENAI_MODEL_NAME` | 模型名，默认 `gpt-4o-mini` |
| `EMBEDDING_MODEL_NAME` | 相关度向量模型，DashScope 推荐 `text-embedding-v3` |
| `RELEVANCE_METHOD` | `embedding`（默认）/ `bm25` / `auto` |
| `MAX_PAPERS` | 单次检索论文上限，默认 15 |

## 说明

- **论文检索**仅来自 **IEEE**（`ieeexplore.ieee.org`）、**arXiv**（`arxiv.org`）、**知网**（`cnki.net` 等），通过千帆 `web_search` 分平台站点过滤检索；arXiv 结果不足时用 arXiv 官方 API 补足。
- 未配置 `QIANFAN_API_KEY` 时：自动回退为 arXiv 检索。
- 未配置 `OPENAI_API_KEY` 时：图谱与相关度仍可用；综述为模板版。
- 千帆 `content` 长度上限 72 字符（汉字计 2），系统会自动截断研究方向描述。
- 首次 CrewAI 综述生成可能需 1–3 分钟，视模型与论文数量而定。

## 界面显示
![alt text](assert/image.png)
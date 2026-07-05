<p align="center">
  <img src="https://img.shields.io/badge/Vue-3.5-4fc08d?logo=vue.js" alt="Vue 3.5">
  <img src="https://img.shields.io/badge/TypeScript-5.8-3178c6?logo=typescript" alt="TypeScript">
  <img src="https://img.shields.io/badge/Flask-3.0-000000?logo=flask" alt="Flask 3.0">
  <img src="https://img.shields.io/badge/PostgreSQL-16-336791?logo=postgresql" alt="PostgreSQL">
  <img src="https://img.shields.io/badge/Docker-✓-2496ed?logo=docker" alt="Docker">
  <img src="https://img.shields.io/badge/license-MIT-green" alt="MIT">
</p>

<h1 align="center">📊 Finance Tracker</h1>
<p align="center"><strong>个人全栈记账系统</strong> — CSV 导入 → 自动分类 → 智能分析 → 预测</p>

---

## ✨ 特性

- **📥 智能账单导入** — 拖拽上传微信/支付宝/银行 CSV，自动识别来源、关键词匹配分类、跨源去重
- **🤖 LLM 兜底分类** — 关键词匹配不了的交易，由 DeepSeek 自动推断分类（可选）
- **📈 消费分析仪表盘** — 月度趋势、分类占比、同比变化、商户排行、预算执行一览
- **🔮 消费预测** — 基于 Prophet 时间序列模型预测未来 6 个月支出（Prophet 不可用时自动回退线性趋势）
- **💰 预算管理** — 按月设置分类预算，进度条可视化，超预算警告
- **🏷️ 标签系统** — 自定义标签，批量打标/追加，灵活筛选
- **🔄 定时收支** — 周期性账单（房租、工资等）自动提醒和回填
- **🏦 多账户管理** — 微信/支付宝/银行卡多账户，资产净值追踪
- **📎 批量操作** — 批量改分类、批量打标签、批量删除
- **📤 数据导出** — 交易流水导出 CSV
- **🐳 Docker 一键部署** — 提供完整的 Docker Compose，适合 NAS / VPS 私有部署

---

## 🖥️ 界面预览

```
┌──────────────────────────────────────────────────┐
│  ╔═══════════════════════╗ ╔════════╗ ╔════════╗ │
│  ║ 本月支出  -¥8,420     ║ ║ 结余    ║ ║ 收入    ║ │
│  ║ 日均 ¥280  ↓12% 同比  ║ ║ -¥5,920 ║ ║ +¥2,500 ║ │
│  ╚═══════════════════════╝ ╚════════╝ ╚════════╝ │
│                                                   │
│  ┌──────────────┐  ┌──────────────┐              │
│  │ 月度消费趋势   │  │ 分类占比      │              │
│  │  📈 ECharts  │  │  🍔 餐饮 35%  │              │
│  │              │  │  🚗 交通 15%  │              │
│  └──────────────┘  └──────────────┘              │
│                                                   │
│  🔮 未来6个月预测   📊 商户消费TOP15               │
│  📋 预算进度条      💳 最近交易                     │
└──────────────────────────────────────────────────┘
```

| 仪表盘 | 交易流水 | 预算管理 | 设置 |
|--------|---------|---------|------|
| Bento 卡片网格布局 | 筛选/搜索/批量操作 | 分类进度条 | 账户/分类/数据管理 |
| 月度趋势 + 分类饼图 | 标签列 + 标签筛选 | 超预算红色预警 | 导入导出工具 |
| Prophet 预测 + 同比 | 手动录入 + 编辑 | 一键复制上月预算 | 自动分类/去重扫描 |

---

## 🏗️ 技术栈

| 层 | 技术 |
|---|------|
| **前端** | Vue 3 (Composition API) · TypeScript · Element Plus · ECharts 6 · Pinia · Vite |
| **后端** | Flask 3.0 · Gunicorn · psycopg2 |
| **数据库** | PostgreSQL 16 (共用实例，独立 `finance` 库) |
| **AI/ML** | Prophet (时间序列预测) · DeepSeek API (LLM 分类兜底，可选) |
| **部署** | Docker Compose · Nginx 反向代理 |
| **设计** | 浅色主题 · CSS 自定义属性 · Bento Grid 布局 · JetBrains Mono 等宽数字 |

---

## 🚀 快速开始

### 前置条件

- **Node.js** ≥ 18
- **Python** ≥ 3.12
- **PostgreSQL** 实例（本地或远程）

### 1. 克隆仓库

```bash
git clone https://github.com/YOUR_USERNAME/finance-tracker.git
cd finance-tracker
```

### 2. 后端配置

```bash
cd server
python -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt

# 编辑 config.py 或设置环境变量：
export PG_HOST=localhost
export PG_PORT=5432
export PG_DATABASE=finance
export PG_USER=postgres
export PG_PASSWORD=your_password
export SECRET_KEY=any-random-string

# 可选：LLM 自动分类兜底
export LLM_API_KEY=sk-xxxxx     # DeepSeek API Key
export LLM_MODEL=deepseek-v4-flash
```

### 3. 初始化数据库

后端启动时会自动建表（`CREATE TABLE IF NOT EXISTS`），首次启动自动写入 16 个预设分类（含关键词）。

### 4. 启动开发环境

```bash
# 后端（端口 5000）
cd server && python app.py

# 前端（端口 5190，自动代理 /api → :5000）
npm install
npm run dev
```

打开 `http://localhost:5190` 即可使用。

### 5. 导入第一笔账单

1. 打开微信/支付宝 → 账单 → 导出 CSV
2. 在 Finance Tracker 点击「导入账单」
3. 拖拽 CSV 文件 → 预览 → 确认导入
4. 系统自动分类 + 去重

---

## 🐳 Docker 部署（推荐用于 NAS/VPS）

```bash
# 1. 构建前端
npm install && npm run build

# 2. 配置环境变量
cp .env.example .env
# 编辑 .env 填入实际密码

# 3. 启动
docker compose up -d

# 服务：
#   - finance-api   :5001  (Flask behind Gunicorn)
#   - finance-nginx :18191 (Vue SPA + API 代理)
```

健康检查：`curl http://localhost:5001/api/health`

> **注意**：Docker Compose 默认加入名为 `trading-xx_default` 的外部网络以共用 PostgreSQL。
> 如果你的 PG 在其他网络，请修改 `docker-compose.yml` 中的 `networks` 配置。

---

## 📡 API 端点

### 交易 CRUD

| 方法 | 端点 | 说明 |
|------|------|------|
| GET | `/api/finance/transactions` | 交易列表（筛选/分页/搜索） |
| POST | `/api/finance/transactions` | 手动录入 |
| PUT | `/api/finance/transactions/<id>` | 编辑交易 |
| DELETE | `/api/finance/transactions/<id>` | 删除 |
| POST | `/api/finance/transactions/batch` | 批量改分类 |
| POST | `/api/finance/transactions/batch-delete` | 批量删除 |
| POST | `/api/finance/transactions/batch-tags` | 批量打标签 |

### 导入管线

| 方法 | 端点 | 说明 |
|------|------|------|
| POST | `/api/finance/import/parse` | 上传 CSV 解析 |
| POST | `/api/finance/import/confirm` | 确认导入 |
| GET | `/api/finance/import/logs` | 导入历史 |
| POST | `/api/finance/import/dedup-scan` | 全量去重扫描 |

### 分析

| 方法 | 端点 | 说明 |
|------|------|------|
| GET | `/api/finance/analysis/summary` | 月度汇总 |
| GET | `/api/finance/analysis/monthly` | 12 个月趋势 |
| GET | `/api/finance/analysis/by-category` | 分类占比 |
| GET | `/api/finance/analysis/recent` | 最近交易 |
| GET | `/api/finance/analysis/prediction` | 消费预测 |
| POST | `/api/finance/analysis/prediction/refresh` | 重新生成预测 |
| GET | `/api/finance/analysis/yoy` | 同比分析 |
| GET | `/api/finance/analysis/merchants` | 商户排行 |

### 分类 / 预算 / 标签 / 定时收支

| 方法 | 端点 | 说明 |
|------|------|------|
| GET/POST/PUT/DELETE | `/api/finance/categories` | 分类 CRUD |
| POST | `/api/finance/categories/auto` | 全量重新自动分类 |
| GET/POST/DELETE | `/api/finance/budgets` | 预算 CRUD |
| POST | `/api/finance/budgets/copy` | 复制上月预算 |
| GET/POST/DELETE | `/api/finance/tags` | 标签 CRUD |
| GET/POST/PUT/DELETE | `/api/finance/recurring` | 定时收支 CRUD |

统一响应信封：`{ ok: boolean, data?: T, error?: string }`

---

## 📁 项目结构

```
finance-tracker/
├── src/                        # Vue 3 前端
│   ├── api/financeApi.ts       # API 层（类型安全封装）
│   ├── components/finance/     # 图表组件（ECharts）
│   ├── components/layout/      # 布局组件（侧边栏）
│   ├── components/ui/          # 通用 UI（MonthNavigator 等）
│   ├── stores/                 # Pinia 状态管理
│   ├── types/finance.ts        # TypeScript 类型定义
│   ├── styles/global.css       # 全局样式 + CSS 自定义属性
│   ├── views/                  # 7 个页面视图
│   │   ├── DashboardView.vue   # 仪表盘
│   │   ├── ImportView.vue      # 导入账单
│   │   ├── TransactionsView.vue# 交易流水
│   │   ├── BudgetView.vue      # 预算管理
│   │   ├── RecurringView.vue   # 定时收支
│   │   ├── AssetsView.vue      # 资产净值
│   │   └── SettingsView.vue    # 设置
│   └── router/index.ts         # Vue Router（懒加载）
├── server/                     # Flask 后端
│   ├── app.py                  # Flask 应用入口
│   ├── db.py                   # PostgreSQL 连接 + 表初始化 + 预设分类
│   ├── config.py               # 配置（环境变量读取）
│   ├── helpers.py              # ok()/err() 统一响应
│   ├── api/
│   │   ├── finance_bp.py       # 交易/分类/预算/标签/账户 CRUD
│   │   ├── finance_import.py   # CSV 导入管线
│   │   └── finance_analysis.py # 分析/预测/汇总
│   └── finance/
│       ├── categorizer.py      # 关键词匹配 + LLM 兜底分类
│       ├── dedup.py            # 跨源去重（金额+日期+商户模糊匹配）
│       ├── keywords_data.py    # 分类关键词词库
│       ├── predictor.py        # Prophet 预测 / 线性趋势回退
│       └── parsers/            # 微信/支付宝/银行 CSV 解析器
├── nginx.conf                  # Nginx 配置（SPA + API 代理）
├── Dockerfile                  # 后端容器镜像
├── docker-compose.yml          # 完整部署编排
├── scripts/deploy.py           # NAS 部署脚本（需配置环境变量）
└── .env.example                # 环境变量模板
```

---

## 🔧 配置参考

| 环境变量 | 说明 | 默认值 |
|----------|------|--------|
| `PG_HOST` | PostgreSQL 主机 | `timescaledb` |
| `PG_PORT` | PostgreSQL 端口 | `5432` |
| `PG_DATABASE` | 数据库名 | `finance` |
| `PG_USER` | 数据库用户 | `trading` |
| `PG_PASSWORD` | 数据库密码 | — |
| `SECRET_KEY` | Flask session 密钥 | — |
| `LLM_API_KEY` | DeepSeek API Key（可选） | — |
| `LLM_MODEL` | LLM 模型名 | `deepseek-v4-flash` |
| `CORS_ORIGINS` | 允许的跨域来源 | `http://localhost:5190` |
| `CSRF_STRICT` | CSRF 严格模式 | `0` |
| `FINANCE_PORT` | Flask 监听端口 | `5000` |

---

## 🎯 设计理念

- **数据自有** — 所有数据存储在自己的 PostgreSQL 中，无需第三方服务
- **隐私优先** — 无用户系统，无遥测，无外部数据上传
- **渐进增强** — LLM 分类和 Prophet 预测都是可选的，核心功能不依赖外部 API
- **Bento 美学** — 非对称网格布局，干净的白色卡片风格，等宽数字排版
- **极简部署** — 一个 `docker compose up` 即可启动全部服务

---

## 🤝 贡献

欢迎提交 Issue 和 PR。

### 本地开发

```bash
# 前端类型检查
npm run build     # vue-tsc -b && vite build

# Python 代码风格
pip install ruff
ruff check server/

# 提交前检查
npm run build && ruff check server/ && echo "✅ Ready to commit"
```

---

## 📄 License

MIT © 2026

---

<p align="center">
  <sub>Built with ❤️ for personal finance clarity</sub>
</p>

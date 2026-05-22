# AILTK · 高校师生人工智能素养一体化测评工具包

> **AI Literacy Toolkit for Higher Education**
> 面向高校教师与学生的 AI 素养在线测评网页应用，基于 AILS 五维理论框架。

## 项目简介

本工具包将《高校师生 AILS 线上测评工具包》研究成果落地为一个**匿名、免注册、即刻出报告**的网页应用。覆盖：

- **教师版（AILS-CT）**：31 题 · 5 维度（AIA 态度 / AIK 知识 / AIC 能力 / AIE 伦理 / **AIP 培育**）
- **学生版（AILS-CS）**：31 题 · 4 维度（AIA 态度 / AIK 知识 / AIC 能力 / AIE 伦理）
- 五点 Likert 自评 → 维度均分 → 标准分 → 四级水平（L1 基础感知 / L2 发展应用 / L3 熟练整合 / L4 创新引领）
- 共核指数 CCI（师生可横向比较）、学生 SFI、教师 TFI
- 雷达图、维度分布条、个性化学习路径、PDF 报告导出

## 产品设计硬约束（来自 PRD）

1. **主量表固定施测**，不做 item 级自适应
2. **评分由规则引擎完成**，大模型只做叙述改写，不改分
3. **已发布量表版本不可改**，只能复制出新版本
4. **报告仅作为发展性反馈**，不作为奖惩/聘任/录用等唯一决策依据

## 技术栈

| 层 | 选型 |
|---|---|
| 前端 | Next.js 14（App Router）+ TypeScript + Tailwind CSS（紫灰配色） |
| 图表 | ECharts |
| PDF 导出 | html2canvas + jsPDF（前端直接生成） |
| 后端 | FastAPI + SQLAlchemy 2.0 + Pydantic v2 |
| 数据库 | SQLite（首期）→ PostgreSQL（可无缝切换） |
| 大模型 | 可选开关：OpenAI 兼容接口（DeepSeek / 通义千问 / 本地 vLLM 等） |

## 目录结构

```
Cursor_AILTK_workspace/
├── backend/                # FastAPI 后端
│   ├── app/
│   │   ├── main.py            # 入口 + 启动时自动建表与种子
│   │   ├── config.py          # 层级阈值、LLM 开关等
│   │   ├── database.py
│   │   ├── models.py          # ORM：量表版本、维度、题项、会话、答题、分数、报告
│   │   ├── schemas.py         # Pydantic 响应模型
│   │   ├── scoring.py         # 评分引擎（纯规则）
│   │   ├── narrator.py        # 报告叙述（规则模板 + 可选 LLM 改写）
│   │   ├── seed.py            # 量表种子导入
│   │   └── routers/           # /api/scales /api/sessions /api/reports
│   ├── data/scales.json       # 教师 + 学生量表题库
│   ├── requirements.txt
│   ├── .env.example
│   └── README.md
├── frontend/               # Next.js 前端
│   ├── app/
│   │   ├── page.tsx                      # 首页（教师/学生入口）
│   │   ├── assess/[role]/page.tsx        # 知情同意 + 作答页
│   │   └── report/[sessionId]/page.tsx   # 报告页
│   ├── components/
│   │   ├── RadarChart.tsx
│   │   └── DimensionBar.tsx
│   ├── lib/ (api.ts, types.ts)
│   ├── tailwind.config.ts
│   ├── package.json
│   └── README.md
├── scripts/
│   ├── start_backend.sh
│   └── start_frontend.sh
└── README.md
```

---

## 一键启动（开发模式）

**第一次运行**需开两个终端，分别启动后端与前端。

### 终端 1：启动后端

```bash
bash scripts/start_backend.sh
```

脚本会自动：

1. 在 `backend/.venv/` 创建 Python 虚拟环境
2. 安装依赖
3. 首次启动时自动建表并写入教师/学生量表数据
4. 启动 FastAPI 服务：<http://localhost:8000>

健康检查：<http://localhost:8000/api/health>
Swagger API 文档：<http://localhost:8000/docs>

### 终端 2：启动前端

```bash
bash scripts/start_frontend.sh
```

前端服务地址：<http://localhost:3000>

> **国内网络慢？** 启动前建议切换 npm 镜像：
>
> ```bash
> npm config set registry https://registry.npmmirror.com
> ```

---

## 核心接口

| 方法 | 路径 | 作用 |
|---|---|---|
| GET | `/api/health` | 健康检查 |
| GET | `/api/scales/by-role/{teacher\|student}` | 按角色获取最新官方量表（含维度和题项） |
| POST | `/api/sessions/start` | 开始匿名测评，返回 sessionId + 量表内容 |
| POST | `/api/sessions/{id}/submit` | 提交答卷 → 触发评分 + 报告生成 |
| GET | `/api/reports/{sessionId}` | 获取个人报告 JSON |

## 计分规则

```
维度原始均分 = Σ 有效得分 / 有效题数
维度标准分   = (均分 − 1) / 4 × 100
共核指数 CCI = AIA/AIK/AIC/AIE 四维标准分等权平均
学生 SFI     = CCI
教师 TFI     = AIA/AIK/AIC/AIE/AIP 五维标准分等权平均
```

## 层级阈值配置

PRD 要求层级阈值需用试点样本以分位点方法标定。首期使用可配置常量（见 `backend/app/config.py`）：

```python
LEVEL_THRESHOLDS = [50.0, 65.0, 80.0]
# 0-50 → L1 基础感知
# 50-65 → L2 发展应用
# 65-80 → L3 熟练整合
# 80-100 → L4 创新引领
```

试点后可直接修改这一常量，无需改动评分逻辑。

## 启用大模型叙述（可选）

默认关闭。若需开启：

```bash
# backend/.env
LLM_ENABLED=true
LLM_API_BASE=https://api.deepseek.com/v1
LLM_API_KEY=sk-...
LLM_MODEL=deepseek-chat
```

说明：
- 模型只在**已生成分数与规则模板叙述之后**对文本做润色，不改分、不改层级、不改维度归属
- 若接口失败或超时，自动回退到纯规则模板
- 提示词内禁止出现实名、学号、手机号、原始答题文本

---

## 从本地迁移到公网（未来上线参考）

1. **数据库**：SQLite → PostgreSQL
   ```bash
   pip install psycopg2-binary
   export DATABASE_URL='postgresql+psycopg2://user:pass@host:5432/ailtk'
   ```
2. **后端部署**：推荐 Docker 容器化 + Nginx 反代
3. **前端部署**：Vercel / 自建 Next.js 节点 / 静态导出 + CDN
4. **域名 + HTTPS**：使用云服务商域名 + SSL
5. **合规检查**（PRD 合规章节）：
   - 《生成式人工智能服务管理暂行办法》—— 若启用 LLM 且面向境内公众开放，需选择已备案模型并在页面公示
   - 《人工智能生成合成内容标识办法》—— 若面向公众，需对模型生成内容做显式或隐式标识
   - 《网络数据安全管理条例》《个人信息保护法》—— 最小必要采集、知情同意、审计日志、事件响应
6. **备份策略**：数据库每日备份 + PITR；报告与导出文件快照
7. **监控**：Sentry（错误）+ Prometheus/Grafana（性能与任务）

## 已实现（MVP）与未实现清单

### ✅ 已实现（匿名测评 MVP 闭环）

- 首页 + 知情同意 + 教师/学生双入口
- 31 题单题卡片式作答，自动保存草稿到 localStorage，支持断点续答
- 5 维评分、CCI/SFI/TFI 综合指数、四级水平判定
- 雷达图 + 维度分布条 + 强弱项 + 学习路径
- 规则模板叙述 + 大模型改写开关
- 前端直接生成 PDF 报告
- 质量控制（缺失率、长串同选检测）

### 🔲 未实现（需后续迭代）

- 账户系统（注册登录、历史记录追踪、前后测对比）
- 管理员后台（量表版本冻结、活动管理、审批申诉、审计日志）
- 研究者角色（脱敏导出、信效度检验面板）
- 群体对比分析（班级/学院/课程聚合）
- SSO / 校园统一认证
- 多租户隔离（`tenant_code` 字段已在数据层预留）
- 扩展题库与自适应测评
- 多语言（英文版）
- 移动端原生 App

---

## 致谢与参考

本工具包依据以下材料开发：
- 《v2 高校师生 AILS 线上测评工具包网页应用产品需求文档》
- 《AILTK 高校教师与学生量表题号版本》（教师 31 题 + 学生 31 题，已去掉检测性题目）

遵循 PRD 四条不让步原则：
1. 先冻结量表版本，再开发系统
2. 主量表固定施测，扩展题库负责自适应
3. 评分由规则引擎完成，模型只负责报告叙述
4. 报告用于发展支持，不作唯一高风险决策依据

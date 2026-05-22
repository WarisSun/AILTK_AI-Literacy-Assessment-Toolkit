# AILTK Backend（FastAPI）

高校师生人工智能素养一体化测评工具包的后端服务。

## 技术栈

- FastAPI 0.115
- SQLAlchemy 2.0（SQLite 默认，生产可切 PostgreSQL）
- Pydantic v2
- 大模型叙述支持：默认关闭；可通过环境变量启用任一 OpenAI 兼容接口（OpenAI / DeepSeek / 通义千问 / 本地 vLLM 等）

## 快速开始

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 首次启动时自动建表并写入教师/学生量表种子数据
uvicorn app.main:app --reload --port 8000
```

打开 http://localhost:8000/docs 查看交互式 API 文档。

## 切换到 PostgreSQL

```bash
pip install psycopg2-binary
export DATABASE_URL='postgresql+psycopg2://user:pass@localhost:5432/ailtk'
uvicorn app.main:app
```

## 启用大模型叙述（可选）

```bash
cp .env.example .env
# 编辑 .env
# LLM_ENABLED=true
# LLM_API_KEY=sk-...
# LLM_API_BASE=https://api.deepseek.com/v1
# LLM_MODEL=deepseek-chat
uvicorn app.main:app --reload
```

注意事项（源自 PRD 硬约束）：
- 大模型只做叙述改写，不参与评分；失败自动回退到规则模板。
- 提示词内禁止出现实名、学号、手机号、原始答题文本。
- 若未来面向境内公众开放，需按《生成式人工智能服务管理暂行办法》完成备案/登记义务。

## 主要接口

| 方法 | 路径 | 作用 |
| --- | --- | --- |
| GET | /api/health | 健康检查 |
| GET | /api/scales | 可用量表列表 |
| GET | /api/scales/by-role/{role} | 按角色（teacher/student）取量表全量（含维度与题项） |
| POST | /api/sessions/start | 开始一次匿名测评会话，返回 sessionId 与题目 |
| POST | /api/sessions/{id}/submit | 提交答卷，触发评分与报告生成 |
| GET | /api/reports/{sessionId} | 获取个人报告 JSON |

## 层级阈值配置

PRD 明确层级阈值需要试点数据来标定。首期使用可配置常量：

```python
# app/config.py
LEVEL_THRESHOLDS = [50.0, 65.0, 80.0]
# 0-50 → L1 基础感知
# 50-65 → L2 发展应用
# 65-80 → L3 熟练整合
# 80-100 → L4 创新引领
```

后期拿到真实样本后，可直接在这里改为实证分位点（例如 25/50/75 分位），无需改动计分与报告代码。

## 计分规则（与 PRD 一致）

```
维度原始均分 = Σ 有效得分 / 有效题数
维度标准分   = (均分 − 1) / 4 × 100
共核指数 CCI = AIA/AIK/AIC/AIE 四维标准分等权平均
学生 SFI     = CCI
教师 TFI     = AIA/AIK/AIC/AIE/AIP 五维标准分等权平均
```

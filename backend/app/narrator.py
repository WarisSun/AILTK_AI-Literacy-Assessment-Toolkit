"""报告叙述生成器。

PRD 硬约束：
- 规则引擎始终运行；大模型只做"叙述生成与改写"，绝不改分、不改维度归属、不改层级。
- 若大模型接口未启用或调用失败，直接使用规则模板文本。
- 任何时刻不向外部模型传递实名、学号、手机号、原始答题文本。
"""
from __future__ import annotations

import json
from typing import Any

import httpx

from .config import settings


# ────────────────────────── 维度水平叙述 ──────────────────────────
# 风格：严谨、书面、可被研究报告或教学评价引用；不使用第二人称命令式与口语化用词。

DIMENSION_NARRATIVES: dict[str, dict[str, str]] = {
    "AIA": {
        "L1": "对人工智能持开放态度，但主动接触与系统反思尚不充分，对其在学习与工作中的角色与边界仍处于初步认知阶段。",
        "L2": "已形成较为稳定的接纳与关注意愿，认可人工智能在学习、教学或科研中的辅助价值，并开始有意识地了解其发展。",
        "L3": "能够辩证看待人工智能的潜力与局限，对其在自身专业领域中的适用边界形成较为清晰、可解释的判断。",
        "L4": "在态度层面具备前瞻性与示范性，能够带动同伴或学生形成理性、负责任的人工智能使用文化。",
    },
    "AIK": {
        "L1": "了解人工智能的基本术语与常见应用场景，对其技术原理、运作机制与发展脉络的认识尚较为有限。",
        "L2": "已掌握人工智能的核心概念与典型方法，能够区分主要技术路径，知识结构初步成型。",
        "L3": "对人工智能的技术体系、算法逻辑与发展脉络有较为系统的把握，能够独立判断方法选型与适用场景。",
        "L4": "具备将人工智能知识转化为教学或研究资源的能力，能够在专业领域内进行知识凝练与对外输出。",
    },
    "AIC": {
        "L1": "能够使用部分常见人工智能工具完成基础任务，应用经验尚处起步阶段，对输出质量缺乏稳定的判断与校核机制。",
        "L2": "能够将人工智能工具有序融入个人学习或教学流程，具备稳定的使用习惯与基本的结果校验意识。",
        "L3": "能够根据任务情境选择合适的人工智能工具与方法，对输出进行批判性评估，并完成多轮迭代优化。",
        "L4": "能够基于开源平台或 API 设计可复用的解决方案，具备方法创新、流程沉淀与对外推广的综合能力。",
    },
    "AIE": {
        "L1": "对人工智能可能引发的风险已有初步意识，但对相关伦理原则与法律规范的了解仍较为零散。",
        "L2": "能够识别常见的算法偏见与合规边界，在使用过程中具备基本的风险防范意识与自我审视习惯。",
        "L3": "能够系统识别人工智能在数据、模型与应用各环节的伦理风险，并在实践中坚持以人为本的判断准则。",
        "L4": "能够带动同行或学生形成负责任的人工智能使用规范，并参与制度性、规则性的伦理建设工作。",
    },
    "AIP": {
        "L1": "已初步认识到人工智能在教学与科研中的价值，相关教学实践与课程融合尚处于探索阶段。",
        "L2": "能够在课程教学或科研工作中尝试引入人工智能工具，初步形成可复用的教学环节与流程。",
        "L3": "能够将人工智能系统性地整合到课程设计、教学评价与专业发展中，形成相对稳定的实施路径。",
        "L4": "能够引领人工智能赋能教育的创新实践，对所在学院或学科形成示范、辐射与培育能力。",
    },
}


OVERALL_LABELS = {
    "L1": "基础感知型",
    "L2": "发展应用型",
    "L3": "熟练整合型",
    "L4": "创新引领型",
}


# ────────────────────────── 学习路径库 ──────────────────────────
# 编写原则：
#   1) 措辞严谨、书面、逻辑清晰，避免"翻车""刷""避坑""傻瓜手册"等口语与网络用语；
#   2) 紧扣高校师生真实场景（课程学习、课程作业、毕业设计、教研组、教学评价、学术研究等）；
#   3) 每一条建议都包含明确目标 + 可交付产出；
#   4) 行动表达使用"完成 / 撰写 / 形成 / 整理 / 设计 / 牵头 / 申报 / 投递"等具体动词，避免空洞动词；
#   5) 不得出现奖惩、聘任、录用等结论性导向，仅作发展性建议。
LEARNING_PATHS: dict[str, dict[str, dict[str, list[dict[str, str]]]]] = {
    "student": {
        "AIA": {
            "L1": [
                {
                    "action": "结合本学期一门核心课程，安排每周约 30 分钟阅读权威机构发布的人工智能科普或综述材料，逐步建立对人工智能基本概念与应用图景的认识。",
                    "eta": "约 4 周",
                },
                {
                    "action": "选择一款与本专业学习场景相关的人工智能工具，完成一次完整的使用体验，并形成不少于 300 字的使用观察记录。",
                    "eta": "1 次完整体验",
                },
            ],
            "L2": [
                {
                    "action": "在课程学习中持续关注人工智能在本专业领域的典型应用案例，每月梳理一例其所解决的问题与潜在局限，形成简要案例笔记。",
                    "eta": "1 案例 / 月",
                },
                {
                    "action": "在小组研讨或课程汇报中主动表达对人工智能应用的判断与依据，并在交流中检视自身立场，形成可记录的观点变化说明。",
                    "eta": "1 次研讨",
                },
            ],
            "L3": [
                {
                    "action": "围绕一门核心课程或一项学习任务，撰写一份《人工智能适用边界判断清单》，明确何种环节适合借助人工智能、何种环节应坚持自主完成。",
                    "eta": "约 1 周",
                },
                {
                    "action": "选择一个人工智能应用相关的争议性议题（如学术诚信、原创性判定），完成一篇约 1000 字的立场分析短文。",
                    "eta": "约 2 周",
                },
            ],
            "L4": [
                {
                    "action": "在班级、社团或学生组织内策划一次以人工智能使用文化为主题的分享活动，推动形成具有共识的使用规范。",
                    "eta": "1 次活动",
                },
                {
                    "action": "牵头起草一份面向同学群体的《负责任人工智能使用倡议》，结合学院或社团实际情况进行公开发布。",
                    "eta": "约 3 周",
                },
            ],
        },
        "AIK": {
            "L1": [
                {
                    "action": "系统学习一门面向本科生的人工智能入门课程（如 Coursera《机器学习》、学堂在线《人工智能基础》），完成全部章节学习与配套作业。",
                    "eta": "约 4 周",
                },
                {
                    "action": "围绕监督学习、生成式模型、提示工程、算法偏差等核心概念整理学习卡片或思维导图，形成可在课程复习中复用的知识结构。",
                    "eta": "约 2 周",
                },
            ],
            "L2": [
                {
                    "action": "围绕大模型工作机制阅读一份系统性的图解或综述材料，能够以一段简练表述向同专业同学解释 Transformer 的基本思想与典型用途。",
                    "eta": "约 1 周",
                },
                {
                    "action": "选取两至三款主流大模型，结合本专业的典型任务比较其能力范围、响应风格与适用情境，形成一份对比记录。",
                    "eta": "约 2 周",
                },
            ],
            "L3": [
                {
                    "action": "选择一篇本专业领域的人工智能研究文献进行精读，撰写一份约 1500 字的研究解读，重点说明研究方法、主要结论与适用局限。",
                    "eta": "约 3 周",
                },
                {
                    "action": "梳理人工智能在某一具体领域（如医疗、法律、教育）的发展脉络，形成一份关键技术与代表性应用的时间线综述。",
                    "eta": "约 2 周",
                },
            ],
            "L4": [
                {
                    "action": "参与一次校级或更高层级的人工智能学科竞赛或学术训练营，在团队协作中检验并扩展自身知识体系。",
                    "eta": "1 次赛事",
                },
                {
                    "action": "围绕本专业的人工智能应用现状撰写一篇小型综述，向学院通讯、专业期刊或学生学术平台投稿。",
                    "eta": "约 4 周",
                },
            ],
        },
        "AIC": {
            "L1": [
                {
                    "action": "选择一项常规学习任务（如文献检索、写作初稿、数据整理），完整使用人工智能工具完成一次，并复盘其中可信与不可信的部分。",
                    "eta": "1 次任务",
                },
                {
                    "action": "结合本专业的学习需求，整理 5 条结构清晰、目标明确的提示词模板，用于课程作业中的稳定复用。",
                    "eta": "约 1 周",
                },
            ],
            "L2": [
                {
                    "action": "在一门课程作业中完整设计人工智能协同流程，包括分工、产出校对、引用规范与最终自我反思，确保学习过程的主体性。",
                    "eta": "约 2 周",
                },
                {
                    "action": "选择一份既有的课程笔记或读书报告，借助人工智能工具进行同主题重做，对比两次结果以识别效率与误差的边界。",
                    "eta": "1 次对照实验",
                },
            ],
            "L3": [
                {
                    "action": "围绕一项具体的学术任务（如毕业设计选题、综述提纲），形成两至三条人工智能协同方案并进行优劣比较，最终选定可执行版本。",
                    "eta": "约 2 周",
                },
                {
                    "action": "结合个人学习需求，借助低代码平台搭建一个轻量化辅助工具，并在小范围内进行试用与迭代。",
                    "eta": "约 3 周",
                },
            ],
            "L4": [
                {
                    "action": "在课程项目或学科竞赛中承担人工智能协作主导角色，沉淀一套可复用的提示词模板与质量校验流程。",
                    "eta": "1 次项目",
                },
                {
                    "action": "将个人较为成熟的人工智能协作工作流整理为一份操作指引文档，分享给本班或社团成员参考使用。",
                    "eta": "约 2 周",
                },
            ],
        },
        "AIE": {
            "L1": [
                {
                    "action": "通读《生成式人工智能服务管理暂行办法》及所在学校关于学术规范与人工智能使用的相关文件，识别其中的关键条款。",
                    "eta": "约 1 小时",
                },
                {
                    "action": "在课程作业与论文写作中按照学校规范如实标注人工智能协助情况，形成稳定的合规使用习惯。",
                    "eta": "持续执行",
                },
            ],
            "L2": [
                {
                    "action": "针对一次完整的课程作业或论文初稿，依据数据来源、潜在偏见与引用规范，完成一份人工智能使用合规自查清单。",
                    "eta": "1 次自查",
                },
                {
                    "action": "在小组研讨或班级活动中牵头组织一次人工智能伦理讨论，形成至少三条可被同学共同遵守的使用约定。",
                    "eta": "1 次研讨",
                },
            ],
            "L3": [
                {
                    "action": "围绕一个真实的人工智能争议案例（如学术写作辅助、深度伪造内容），完成一篇约 1500 字的伦理分析，明确判断依据与改进建议。",
                    "eta": "约 2 周",
                },
                {
                    "action": "对比国内人工智能治理文件与欧盟《人工智能法案》的核心条款，整理一份适用于本专业研究与学习的关注点对照表。",
                    "eta": "约 2 周",
                },
            ],
            "L4": [
                {
                    "action": "在班级或学院范围内推动一份《学生人工智能使用规范》的起草与签署，形成具有约束力与共识的行为指引。",
                    "eta": "约 4 周",
                },
                {
                    "action": "结合本专业特点撰写一份《人工智能伦理影响初评模板》，供同学在课程项目或论文写作中作为前置评估工具使用。",
                    "eta": "约 3 周",
                },
            ],
        },
    },
    "teacher": {
        "AIA": {
            "L1": [
                {
                    "action": "参加一次校内或学院组织的人工智能教学研讨或工作坊，记录其中至少三项可迁移到本人课程的做法。",
                    "eta": "1 次活动",
                },
                {
                    "action": "订阅一至两个权威的人工智能与教育信息源（学术期刊、官方机构推送），保持每周一次的浏览与摘录习惯。",
                    "eta": "持续 4 周",
                },
            ],
            "L2": [
                {
                    "action": "在所授课程班级中开展一次匿名问卷，了解学生对人工智能的使用现状与态度，形成本课程的基线认知。",
                    "eta": "约 1 周",
                },
                {
                    "action": "与本学科两位以上同事就人工智能教学定位进行深入交流，记录其经验做法与典型困惑。",
                    "eta": "1 次交流",
                },
            ],
            "L3": [
                {
                    "action": "撰写一份《课程人工智能使用立场说明》，在课程大纲与首节课中明确告知学生人工智能工具的适用范围与边界。",
                    "eta": "约 1 周",
                },
                {
                    "action": "牵头或共同发起一次跨学科教师沙龙，围绕人工智能时代的教师定位与角色变化形成可分享的研讨纪要。",
                    "eta": "1 次活动",
                },
            ],
            "L4": [
                {
                    "action": "在教研组层面起草《人工智能友好型课堂文化建设方案》，明确教师角色、学生权益与课堂规则。",
                    "eta": "约 4 周",
                },
                {
                    "action": "在学术会议、专业期刊或教研类公众号发表一篇阐述个人人工智能教学理念的文章，篇幅不少于 1500 字。",
                    "eta": "1 次成文",
                },
            ],
        },
        "AIK": {
            "L1": [
                {
                    "action": "完成一门面向高校教师的人工智能系统课程或专题阅读（如《人工智能通识》《Prompt 工程实战》），完成配套作业与阅读笔记。",
                    "eta": "约 4 周",
                },
                {
                    "action": "梳理本学科与人工智能的五个典型交叉点，形成一页可在备课与教研中复用的知识地图。",
                    "eta": "约 1 周",
                },
            ],
            "L2": [
                {
                    "action": "选取一个人工智能核心概念（如 RAG、智能体、参数微调），面向本学科同事开展一次约 15 分钟的微课讲解。",
                    "eta": "1 次微课",
                },
                {
                    "action": "围绕本学科典型教学任务，比较两至三款主流大模型在课件准备、案例生成、答疑辅助等环节的表现，形成对比简报。",
                    "eta": "约 2 周",
                },
            ],
            "L3": [
                {
                    "action": "围绕本学科一项典型人工智能应用完成一份调研报告，覆盖技术路径、教学价值、应用边界与潜在风险。",
                    "eta": "约 3 周",
                },
                {
                    "action": "为本学科研究生或高年级本科生编写一份人工智能工具使用入门讲义，作为教学辅助资源。",
                    "eta": "约 3 周",
                },
            ],
            "L4": [
                {
                    "action": "申报或参与一项人工智能与本学科交叉的研究课题，将个人知识体系沉淀为团队可共享的研究资产。",
                    "eta": "1 次申报",
                },
                {
                    "action": "撰写一篇人工智能在本学科教学或研究中的应用案例论文，投递专业期刊或教育类学术会议。",
                    "eta": "约 8 周",
                },
            ],
        },
        "AIC": {
            "L1": [
                {
                    "action": "在一节课中尝试引入一个人工智能辅助环节（如导入案例生成、答疑、习题讲评），完成一次完整教学闭环。",
                    "eta": "1 次试点",
                },
                {
                    "action": "围绕本学科典型教学任务整理五条可复用的提示词模板，形成稳定的备课工具集。",
                    "eta": "约 1 周",
                },
            ],
            "L2": [
                {
                    "action": "为一门完整课程编写《人工智能协作教学方案》，明确学生使用边界、教师把关环节与质量校验机制。",
                    "eta": "约 2 周",
                },
                {
                    "action": "在一次形成性评价中引入人工智能工具（如自动出题、作业初评），并对结果进行人工校核与对比分析。",
                    "eta": "1 次评价",
                },
            ],
            "L3": [
                {
                    "action": "整理一份覆盖三类以上活动的可复用人工智能课堂活动模板包，每个活动均配套清晰的学习目标与评价方式。",
                    "eta": "约 3 周",
                },
                {
                    "action": "围绕一个长期存在的教学痛点，尝试基于低代码平台搭建一个面向学生的轻量化智能体工具，并在课程中试用。",
                    "eta": "约 4 周",
                },
            ],
            "L4": [
                {
                    "action": "将个人较为成熟的人工智能教学实践提炼为可推广案例，撰写完整说明并开放给本学院其他教师参考使用。",
                    "eta": "约 4 周",
                },
                {
                    "action": "面向本学院教师组织一次人工智能教学专题工作坊，覆盖不少于 10 位教师，形成可持续的教研共同体。",
                    "eta": "1 次工作坊",
                },
            ],
        },
        "AIE": {
            "L1": [
                {
                    "action": "通读《生成式人工智能服务管理暂行办法》《人工智能生成合成内容标识办法》等核心文件，标记与教学实践相关的条款。",
                    "eta": "约 1 小时",
                },
                {
                    "action": "更新课程大纲中关于人工智能使用的条款，明确学生使用边界与告知义务，并在首节课向学生说明。",
                    "eta": "1 次更新",
                },
            ],
            "L2": [
                {
                    "action": "设计一份课程作业的人工智能使用合规自查清单，覆盖数据来源、潜在偏见与引用规范，纳入作业评价流程。",
                    "eta": "约 1 周",
                },
                {
                    "action": "在教研组组织一次围绕人工智能伦理的专题研讨，形成至少三条本组共同遵守的可操作规则。",
                    "eta": "1 次研讨",
                },
            ],
            "L3": [
                {
                    "action": "将数据最小化与知情同意原则纳入个人课程设计规范，并形成可复用的范例文档，在教研组内分享。",
                    "eta": "约 2 周",
                },
                {
                    "action": "选择一个真实争议案例（如学术写作辅助、算法偏见或隐私风险）开展一次班级伦理工作坊，引导学生形成判断框架。",
                    "eta": "1 次工作坊",
                },
            ],
            "L4": [
                {
                    "action": "牵头起草本学院《人工智能使用伦理指南》，推动至少一项学院级规范文件正式出台。",
                    "eta": "约 8 周",
                },
                {
                    "action": "在校内或学术会议公开分享个人人工智能教学伦理实践经验，沉淀为可被他人参考的教研资料。",
                    "eta": "1 次分享",
                },
            ],
        },
        "AIP": {
            "L1": [
                {
                    "action": "在一个具体的学情诊断场景中尝试使用人工智能工具开展一次形成性评价实验，记录学生反馈与教学启示。",
                    "eta": "1 次实验",
                },
                {
                    "action": "在本课程的教学设计中显式标注一项适合人工智能辅助与一项不适合人工智能介入的能力培养目标。",
                    "eta": "1 次更新",
                },
            ],
            "L2": [
                {
                    "action": "设计一份关于师生人工智能协作的教学课件，明确学生使用范围、教师指导环节与评价方式。",
                    "eta": "约 2 周",
                },
                {
                    "action": "在一个完整教学单元中嵌入人工智能评价反馈，覆盖前测、中测与后测三个环节，形成可分析的过程数据。",
                    "eta": "1 次完整循环",
                },
            ],
            "L3": [
                {
                    "action": "构建本课程的《人工智能素养培育评价表》，覆盖态度、知识、能力、伦理四个维度的学习目标与水平描述。",
                    "eta": "约 3 周",
                },
                {
                    "action": "设计一个人工智能支持的项目式学习单元，引导学生在真实情境中综合训练人工智能素养各维度能力。",
                    "eta": "约 4 周",
                },
            ],
            "L4": [
                {
                    "action": "将个人人工智能素养培育实践提炼为可推广的教学模式，输出为校级或省级教师培训课程材料。",
                    "eta": "约 8 周",
                },
                {
                    "action": "申报或参与一项面向人工智能教育评价改革的研究课题，沉淀为可投稿的学术成果。",
                    "eta": "1 次课题",
                },
            ],
        },
    },
}


def _level_index(code: str) -> int:
    try:
        return settings.LEVEL_CODES.index(code)
    except ValueError:
        return 0


def _next_level(code: str) -> str:
    idx = min(_level_index(code) + 1, len(settings.LEVEL_CODES) - 1)
    return settings.LEVEL_CODES[idx]


def _level_name_of(code: str) -> str:
    idx = _level_index(code)
    if 0 <= idx < len(settings.LEVEL_NAMES):
        return settings.LEVEL_NAMES[idx]
    return code


def _pick_extremes(scores: list[dict]) -> tuple[list[dict], list[dict]]:
    sorted_scores = sorted(scores, key=lambda s: s["standard_score"], reverse=True)
    n = len(sorted_scores)
    top_k = 2 if n >= 4 else 1
    bottom_k = 2 if n >= 4 else 1
    strengths = sorted_scores[:top_k]
    growth = sorted_scores[-bottom_k:]
    strengths_set = {s["code"] for s in strengths}
    growth = [g for g in growth if g["code"] not in strengths_set]
    return strengths, growth


def _format_path_string(item: dict[str, str]) -> str:
    eta = f"（{item['eta']}）" if item.get("eta") else ""
    return (
        f"[{item['dimension_name']} {item['dimension_code']} · {item['level_code']}] "
        f"{item['action']}{eta}"
    )


def _build_learning_path_items(
    role: str,
    strengths: list[dict],
    growth: list[dict],
) -> list[dict[str, str]]:
    role_bank = LEARNING_PATHS.get(role, {})
    items: list[dict[str, str]] = []

    for g in growth:
        bank = role_bank.get(g["code"], {}).get(g["level_code"], [])
        for action in bank[:2]:
            items.append(
                {
                    "dimension_code": g["code"],
                    "dimension_name": g["name"],
                    "level_code": g["level_code"],
                    "level_name": g["level_name"],
                    "action": action["action"],
                    "eta": action.get("eta", ""),
                    "category": "growth",
                }
            )

    for s in strengths[:1]:
        next_lv = _next_level(s["level_code"])
        bank = role_bank.get(s["code"], {}).get(next_lv, [])
        if bank:
            items.append(
                {
                    "dimension_code": s["code"],
                    "dimension_name": s["name"],
                    "level_code": next_lv,
                    "level_name": _level_name_of(next_lv),
                    "action": bank[0]["action"],
                    "eta": bank[0].get("eta", ""),
                    "category": "strength",
                }
            )

    return items[:6]


def build_rule_narrative(
    role: str,
    dimension_scores: list[dict],
    overall: list[dict],
    quality_flag: str,
) -> dict[str, Any]:
    cci_item = next((o for o in overall if o["indicator"] == "CCI"), None)
    final_item = next((o for o in overall if o["indicator"] in ("SFI", "TFI")), cci_item)
    final_level = final_item["level_code"] if final_item else "L1"
    overall_label = OVERALL_LABELS.get(final_level, "发展应用型")

    strengths, growth = _pick_extremes(dimension_scores)

    strengths_lines = []
    for s in strengths:
        tip = DIMENSION_NARRATIVES.get(s["code"], {}).get(s["level_code"], "")
        strengths_lines.append(
            f"{s['name']}（{s['level_name']}，{s['standard_score']} 分）：{tip}"
        )

    growth_lines = []
    for g in growth:
        tip = DIMENSION_NARRATIVES.get(g["code"], {}).get(g["level_code"], "")
        growth_lines.append(
            f"{g['name']}（{g['level_name']}，{g['standard_score']} 分）：{tip}"
        )

    learning_path_items = _build_learning_path_items(role, strengths, growth)
    learning_path = [_format_path_string(i) for i in learning_path_items]

    summary = (
        f"本次测评结果显示，你在人工智能素养上的总体画像属于 {overall_label}（{final_level}）。"
        f"共核指数 CCI 为 {cci_item['score'] if cci_item else 0} 分"
    )
    if final_item and final_item["indicator"] == "TFI":
        summary += f"，教师完整指数 TFI 为 {final_item['score']} 分。"
    elif final_item and final_item["indicator"] == "SFI":
        summary += f"，学生完整指数 SFI 为 {final_item['score']} 分。"
    else:
        summary += "。"

    caution = "本报告仅作为发展性反馈，不应作为奖惩、聘任、处分、录用等唯一决策依据。"
    if (
        "attention_risk" in quality_flag
        or "speed_risk" in quality_flag
        or "straightline_risk" in quality_flag
    ):
        caution = (
            "检测到答题质量存在风险（如速答或选项高度一致），请谨慎解释本次结果。" + caution
        )

    return {
        "summary": summary,
        "strengths": strengths_lines,
        "growth_areas": growth_lines,
        "learning_path": learning_path,
        "learning_path_items": learning_path_items,
        "caution_note": caution,
        "source": "rule",
    }


# ────────────────────────── LLM 增强 ──────────────────────────


_LLM_SYS_PROMPT = (
    "你是 AILS 高校师生人工智能素养测评的报告叙述与个性化学习建议生成器。\n"
    "硬约束（违反任意一条都视为失败）：\n"
    "1) 不得修改任何分数（standard_score）、维度名称（name / code）、层级（level_code）。\n"
    "2) 不得给出人格、心理、就业、聘任、处分、录用等结论性内容。\n"
    "3) 表述使用『反映 / 提示 / 建议 / 可考虑 / 可尝试』等谨慎措辞，不堆砌套话、不浮夸。\n"
    "4) 仅以输入提供的 dimension scores 为依据，不臆造维度。\n"
    "5) 输出严格 JSON，且符合以下结构：\n"
    "   {\n"
    "     \"summary\": string,\n"
    "     \"strengths\": string[],\n"
    "     \"growth_areas\": string[],\n"
    "     \"learning_path_items\": [\n"
    "        { \"dimension_code\": string, \"dimension_name\": string,\n"
    "          \"level_code\": string, \"level_name\": string,\n"
    "          \"action\": string, \"eta\": string,\n"
    "          \"category\": \"growth\"|\"strength\"|\"maintain\" }\n"
    "     ],\n"
    "     \"learning_path\": string[],\n"
    "     \"caution_note\": string\n"
    "   }\n"
    "6) learning_path_items 必须满足：\n"
    "   - dimension_code 必须出现在输入 scores 中；\n"
    "   - 每条行动必须『针对该维度』并匹配该维度当前层级（成长项使用当前层级，优势项可向上一层级提出突破建议）；\n"
    "   - 每条提供大致时间投入 eta（如『约 2 周』『约 4 周』『1 次工作坊』）；\n"
    "   - category 取 growth / strength / maintain 之一；\n"
    "   - 共 4–6 条；优先覆盖成长空间维度（每个维度 1–2 条），再加 1 条优势维度的进阶建议。\n"
    "7) learning_path 字符串数组由 learning_path_items 拼接而成，格式：\n"
    "   '[{dimension_name} {dimension_code} · {level_code}] {action}（{eta}）'。\n"
    "8) 学习建议的写作硬要求（违反即重写）：\n"
    "   - 风格严谨、书面、逻辑清晰；可用于课程教学或教学评价材料中引用；\n"
    "   - 紧扣高校师生真实场景：课程学习、课程作业、毕业设计、文献研读、教研组、教学评价、学术研究、学院活动等；\n"
    "   - 每条建议必须有明确目标 + 可交付产出物（如『撰写一份调研报告』『形成对比记录』『完成一篇 1500 字立场短文』『编写讲义』）；\n"
    "   - 行动动词使用：完成 / 撰写 / 形成 / 整理 / 设计 / 牵头 / 申报 / 投递 / 起草 / 整合 等具体动词；\n"
    "   - 严禁使用网络口语与梗：『翻车』『刷』『避坑』『傻瓜手册』『打卡』『吐槽』『假装做完了』等；\n"
    "   - 严禁使用空洞动词：建立认知 / 形成共识 / 树立观念 / 规范使用 / 提升素养。\n"
    "9) 输出语言：简体中文；面向高校师生，专业、克制、可执行。"
)


def _validate_llm_items(items: Any, allowed_codes: set[str]) -> list[dict]:
    if not isinstance(items, list):
        return []
    valid: list[dict] = []
    for it in items:
        if not isinstance(it, dict):
            continue
        if it.get("dimension_code") not in allowed_codes:
            continue
        if not it.get("action") or not it.get("level_code"):
            continue
        valid.append(
            {
                "dimension_code": str(it["dimension_code"]),
                "dimension_name": str(it.get("dimension_name", "")),
                "level_code": str(it["level_code"]),
                "level_name": str(it.get("level_name", "")),
                "action": str(it["action"]),
                "eta": str(it.get("eta", "")),
                "category": str(it.get("category", "growth")),
            }
        )
    return valid[:6]


def enhance_with_llm(
    narrative: dict[str, Any],
    role: str,
    dimension_scores: list[dict],
    overall: list[dict],
) -> dict[str, Any]:
    """若启用 LLM，让模型基于个人维度分数生成针对性叙述与学习建议。
    任何字段不合规则回退到规则模板版本。
    """
    if not settings.LLM_ENABLED or not settings.LLM_API_KEY:
        return narrative

    try:
        prompt_payload = {
            "role": role,
            "dimensions": [
                {
                    "code": d["code"],
                    "name": d["name"],
                    "standard_score": d["standard_score"],
                    "level_code": d["level_code"],
                    "level_name": d["level_name"],
                }
                for d in dimension_scores
            ],
            "overall": [
                {
                    "indicator": o["indicator"],
                    "score": o["score"],
                    "level_code": o["level_code"],
                    "level_name": o["level_name"],
                }
                for o in overall
            ],
            "rule_baseline": {
                "summary": narrative.get("summary", ""),
                "strengths": narrative.get("strengths", []),
                "growth_areas": narrative.get("growth_areas", []),
                "learning_path_items": narrative.get("learning_path_items", []),
                "caution_note": narrative.get("caution_note", ""),
            },
        }

        base = (
            settings.LLM_API_BASE.rstrip("/")
            if settings.LLM_API_BASE
            else "https://api.openai.com/v1"
        )
        url = f"{base}/chat/completions"
        headers = {
            "Authorization": f"Bearer {settings.LLM_API_KEY}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": settings.LLM_MODEL,
            "response_format": {"type": "json_object"},
            "temperature": 0.4,
            "messages": [
                {"role": "system", "content": _LLM_SYS_PROMPT},
                {
                    "role": "user",
                    "content": json.dumps(prompt_payload, ensure_ascii=False),
                },
            ],
        }

        with httpx.Client(timeout=settings.LLM_TIMEOUT_SEC) as client:
            resp = client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()
            content = data["choices"][0]["message"]["content"]
            parsed = json.loads(content)

        allowed_codes = {d["code"] for d in dimension_scores}

        for key in ("summary", "caution_note"):
            if isinstance(parsed.get(key), str) and parsed[key].strip():
                narrative[key] = parsed[key].strip()
        for key in ("strengths", "growth_areas"):
            val = parsed.get(key)
            if isinstance(val, list) and val:
                narrative[key] = [str(x) for x in val]

        llm_items = _validate_llm_items(parsed.get("learning_path_items"), allowed_codes)
        if llm_items:
            narrative["learning_path_items"] = llm_items
            narrative["learning_path"] = [_format_path_string(i) for i in llm_items]
        elif isinstance(parsed.get("learning_path"), list) and parsed["learning_path"]:
            narrative["learning_path"] = [str(x) for x in parsed["learning_path"]][:6]

        narrative["source"] = "rule+llm"
        return narrative
    except Exception:
        return narrative

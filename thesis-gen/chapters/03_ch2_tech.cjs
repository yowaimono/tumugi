const { h1, h2, h3, para } = require("../lib/format.cjs")

function chapter2() {
  const lines = []

  lines.push(h1("第二章 系统使用相关技术简介"))

  lines.push(h2("2.1 Python 编程语言与异步并发模型"))
  lines.push(h3("2.1.1 Python 介绍"))
  lines.push(
    para(
      "Python 作为一种解释型、跨平台的高级编程语言，以其语法简洁、开发效率高、生态完善等特点，在 Web 开发、数据科学与人工智能工程中具有广泛应用。本系统涉及遥感影像预处理、异步 Web API、数据库读写以及大模型交互等多个环节，Python 能够以统一语言贯通从原型验证到工程落地的全过程。"
    )
  )
  lines.push(h3("2.1.2 Python 的技术特点与优势"))
  lines.push(
    para(
      "（1）生态优势：后端框架（FastAPI）、网络请求（httpx）、ORM（SQLAlchemy）、任务调度（APScheduler）、文档渲染与导出（markdown、playwright）等关键组件均可在 Python 生态中获得稳定实现。"
    )
  )
  lines.push(
    para(
      "（2）异步并发：系统在与 LLM 进行 HTTP 调用、读取/写入沙箱文件、访问 SQLite 数据库时存在大量 I/O 等待。通过 asyncio 的 async/await 模型，可以减少线程阻塞带来的资源浪费，提升服务端并发处理能力。"
    )
  )
  lines.push(
    para(
      "（3）工程可维护性：通过类型注解、Pydantic 数据校验以及模块化工程结构，可以在保证开发效率的同时提升长期可维护性，适合毕业设计从“能跑”进一步走向“可用、可扩展”。"
    )
  )

  lines.push(h2("2.2 FastAPI 框架"))
  lines.push(h3("2.2.1 FastAPI 介绍"))
  lines.push(
    para(
      "FastAPI 是一个现代化的 Python Web 框架，基于 ASGI（Asynchronous Server Gateway Interface）标准，天然支持异步请求处理。其核心优势在于：以类型提示为基础的请求/响应校验、自动生成 OpenAPI 文档，以及接近 Go/Node.js 的高并发性能表现。"
    )
  )
  lines.push(h3("2.2.2 FastAPI 在本系统中的应用"))
  lines.push(
    para(
      "本系统后端采用 FastAPI 提供 RESTful API。API 负责承载任务创建、检测结果查询、管理员辖区管理、报告生成与沙箱文件读写等核心能力。"
    )
  )
  lines.push(
    para(
      "在工程实现上，FastAPI 与 Pydantic 结合使得接口输入输出具备一致的 Schema 约束：包括任务（Task）、点位（DetectionResult）、管理员（Administrator）以及报告（Report）等对象均可以通过数据模型进行结构化表达，减少前后端联调成本。"
    )
  )
  lines.push(
    para(
      "另外，FastAPI 的生命周期管理（如 lifespan 钩子）与后台调度器（APScheduler）适合组合实现“请求立即返回、后台异步执行”的业务形态，满足遥感影像处理与报告生成这种长耗时任务的工程需求。"
    )
  )

  lines.push(h2("2.3 YOLOv8 目标检测"))
  lines.push(h3("2.3.1 目标检测在遥感巡检中的作用"))
  lines.push(
    para(
      "遥感巡检的关键在于将“影像”转化为“可执行的执法线索”。目标检测算法能够对影像中的疑似违规目标进行定位与分类，输出结构化信息（边界框、类别、置信度），为后续的空间责任匹配与报告撰写提供事实依据。"
    )
  )
  lines.push(h3("2.3.2 YOLOv8 的工程优势"))
  lines.push(
    para(
      "YOLOv8 属于单阶段目标检测方法，具有实时性强、部署链路成熟的特点。相较于两阶段检测器（如 Faster R-CNN），YOLO 系列更适合在“切片数量多、推理吞吐要求高”的遥感场景中使用。"
    )
  )
  lines.push(
    para(
      "结合遥感场景的小目标特性，系统总体采用“滑窗切片 + 批量推理 + NMS 合并 + 坐标还原”的流水线：首先将大幅面 GeoTIFF 切割为推理输入大小的切片；再对切片进行批量检测；随后对重叠区域输出进行合并去重；最后将切片内坐标映射回原图地理坐标，得到经纬度级别的违规点位。"
    )
  )

  lines.push(h2("2.4 AI Agent 与 ReAct 框架"))
  lines.push(h3("2.4.1 AI Agent 的概念"))
  lines.push(
    para(
      "AI Agent 是一种具备“目标驱动 + 工具调用 + 状态迭代”的智能系统形态。与传统的文本生成不同，Agent 需要能根据任务目标（如生成巡检通报）主动获取必要信息、执行动作并校验中间结果，再输出最终材料。"
    )
  )
  lines.push(h3("2.4.2 ReAct（Reasoning and Acting）框架"))
  lines.push(
    para(
      "ReAct 将推理与行动统一在一个可控循环中：模型先输出 Thought（当前推理），再输出 Action（要调用的工具）与 Action Input（结构化参数），系统执行工具后生成 Observation（观测结果）并回填给模型，直到输出 Final（最终报告）。"
    )
  )
  lines.push(
    para(
      "本系统的 Agent 以 OpenAI-Compatible 接口进行对话调用（/v1/chat/completions），并通过正则解析 Action/Action Input/Final 字段实现可控执行。通过限制最大步数与温度参数，可在一定程度上降低“幻觉内容”对执法文书的影响。"
    )
  )

  lines.push(h3("2.4.3 Agent 的前沿发展：规划、反思与长期记忆"))
  lines.push(
    para(
      "近年来 Agent 研究的一个重点方向是从“即时反应式工具调用”进一步走向“可规划、可自我修正、可积累经验”的智能体形态。其一，规划（Planning）强调在执行前先给出可分解的子目标与步骤顺序，并在执行过程中动态调整；其二，反思（Reflection）强调对中间结果与失败原因进行自我诊断，生成可复用的改进策略；其三，长期记忆（Long-term Memory）强调将历史任务的关键事实、决策与结果以结构化形式保存，供后续任务检索与复用。"
    )
  )
  lines.push(
    para(
      "对于政务巡检类系统而言，这些前沿能力具有直接工程价值：规划可以将“查事实—套模板—合规检查—生成材料”的流程显式化并可控；反思可以在生成结果出现数字不一致、措辞不规范时触发自检与再生成；长期记忆可以沉淀辖区常见问题、历史整改结论与典型措辞，提升材料生成的稳定性与一致性。"
    )
  )

  lines.push(h3("2.4.4 RAG 与法规知识注入：从“会写”到“有依据”"))
  lines.push(
    para(
      "在水利执法文书生成中，引用法规条款、技术标准与历史案例是提高说服力与合规性的关键。检索增强生成（RAG）通过“向量检索 + 生成”的方式，将外部知识库（如《河湖管理条例》、地方性监管办法、典型整改案例库）按段落切分并建立索引，在生成时检索与当前点位类别、情节程度相关的条款，再以“带引用的写作”方式组织报告内容，从而降低模型凭空编造的风险。"
    )
  )
  lines.push(
    para(
      "与通用聊天系统不同，工程落地时需要强调证据链：RAG 的检索结果不仅作为生成上下文，还应以结构化形式（条款编号、来源、命中片段）保留到日志或附录中，实现可复核与可审计。"
    )
  )

  lines.push(h3("2.4.5 Agent 的评测、治理与安全约束"))
  lines.push(
    para(
      "Agent 从研究走向可用系统，需要明确评测指标与治理策略。评测层面，可从任务成功率（是否生成符合模板的可交付材料）、事实一致性（报告中的数值是否与检测结果一致）、工具调用可靠性（Action 解析成功率、工具错误率）、引用覆盖率（关键结论是否附带证据或条款引用）以及整体时延与成本等维度建立基准测试。治理层面，应采用结构化输出约束（如固定公文小节、表格字段）、最大步数限制、工具白名单与参数校验、以及敏感信息脱敏与内容安全策略，确保系统输出满足政务场景对合规性、可解释性与可追责的要求。"
    )
  )

  lines.push(h3("2.4.6 多 Agent（Multi-Agent）协作架构与关键机制"))
  lines.push(
    para(
      "多 Agent 系统（Multi-Agent Systems, MAS）强调通过多个具有不同角色与能力边界的智能体协作完成复杂任务。与单 Agent 相比，多 Agent 更适合处理“目标多、约束多、输出需要多轮审校”的场景：例如在政务材料生成中，既要保证事实一致性，又要满足格式规范、法规引用与风险分级等多目标约束。多 Agent 的核心思想是将复杂任务拆解为多个可控子任务，由不同 Agent 在各自职责范围内产出中间结果，再由编排者进行汇总或裁决。"
    )
  )
  lines.push(
    para(
      "典型的协作模式包括：（1）监督者/编排者（Supervisor/Orchestrator）模式：由一个上层 Agent 制定计划与分配任务，下层 Agent 执行并反馈结果；（2）角色分工（Role-based）模式：如“事实核验 Agent”“法规检索 Agent”“公文润色 Agent”“风险分级 Agent”等并行或串行协作；（3）黑板（Blackboard）模式：将共享状态写入统一的结构化空间（如 JSON/数据库表），各 Agent 读写同一事实源避免信息漂移；（4）辩论与投票（Debate/Voting）机制：对关键结论（如责任归属、风险等级）由多个 Agent 独立给出判断，再通过一致性投票或置信度加权得到最终决策。"
    )
  )
  lines.push(
    para(
      "工程落地时需要关注多 Agent 的边界与风险：一是协作开销与成本会随 Agent 数量增长，应通过并行度控制、结果缓存与中间产物复用降低时延；二是信息一致性问题更突出，应以“工具返回的结构化事实 + 共享黑板”作为单一事实源；三是权限边界需更细粒度，避免将高风险工具能力同时暴露给所有 Agent；四是在政务合规场景下，多 Agent 更应服务于“可审校、可追责”的流程设计，例如将审校 Agent 的输出作为可审计记录，而非仅用于内部对话。"
    )
  )

  lines.push(h2("2.5 MCP（Model Context Protocol）"))
  lines.push(h3("2.5.1 MCP 协议概述"))
  lines.push(
    para(
      "MCP（Model Context Protocol）为模型提供标准化的工具发现与调用接口，使得模型可以通过统一协议访问外部能力（如数据库、GIS、文件系统等）。相较于在 Prompt 中硬编码各种工具说明，MCP 更利于工程化扩展与权限边界控制。"
    )
  )
  lines.push(h3("2.5.2 MCP 在本系统中的落地方式"))
  lines.push(
    para(
      "本系统通过 MCP 客户端以 stdio 方式启动外部工具进程，并使用 JSON-RPC 进行初始化、工具列表获取与工具调用。随后系统将每个 MCP 工具封装为 Agent 可调用的 Tool，统一注入到 ReAct 的 system prompt 中。"
    )
  )
  lines.push(
    para(
      "通过该机制，Agent 可以在报告生成过程中主动查询任务点位、匹配管理员辖区、读取/写入报告草稿等，从而形成“以事实为驱动”的报告生成闭环，提升报告内容的准确性与可追溯性。"
    )
  )

  lines.push(h2("2.6 前端工程化与可视化技术"))
  lines.push(h3("2.6.1 Vue3 组件化开发模式"))
  lines.push(
    para(
      "前端采用 Vue3 构建用户交互界面。Vue3 以组件为基本组织单元，能够将任务列表、任务详情、地图点位、管理员配置与报告编辑等功能拆分为可复用组件，提升界面开发效率与长期可维护性。结合组合式 API（Composition API），状态管理与异步请求逻辑可被抽象为可复用的 hooks，使得复杂业务页面的代码结构更清晰。"
    )
  )
  lines.push(h3("2.6.2 Vite 构建工具与开发体验"))
  lines.push(
    para(
      "工程构建采用 Vite。相较于传统打包工具，Vite 在开发阶段以原生 ES Module 提供快速热更新能力，显著降低前端开发与联调的等待时间；在生产构建阶段则使用成熟的打包优化策略输出静态资源。该工具链更适合毕业设计类项目的快速迭代与需求变更。"
    )
  )
  lines.push(h3("2.6.3 地图与点位可视化的工程要点"))
  lines.push(
    para(
      "智慧水利监管系统的核心交互之一是点位可视化。前端通常需要支持点位的聚合展示、筛选与高亮，以及点击点位后展示证据截图与责任人信息。为保证性能，工程实现中需关注：分页加载、分层渲染、以及在点位数量较大时的聚合策略（cluster）等。通过将空间信息以经纬度形式统一表达，前端可以与后端的空间匹配结果形成一致的数据语义。"
    )
  )

  lines.push(h2("2.7 数据库与 ORM 技术"))
  lines.push(h3("2.7.1 SQLite 的选型与适用性"))
  lines.push(
    para(
      "系统采用 SQLite 作为嵌入式数据库，主要考虑到毕业设计项目的部署便捷性与低运维成本。SQLite 无需独立数据库服务进程，适合单机或小规模试运行环境，可快速完成数据落库、查询与版本迭代。在需要更高并发或更复杂空间查询时，可进一步迁移到 PostgreSQL/PostGIS，实现空间索引与空间函数增强。"
    )
  )
  lines.push(h3("2.7.2 SQLAlchemy 异步 ORM"))
  lines.push(
    para(
      "后端采用 SQLAlchemy 异步 ORM 进行数据持久化。通过 ORM 映射，Task、DetectionResult、Administrator 与 Report 等实体在代码中可直接以对象形式读写，减少手写 SQL 带来的错误风险。异步会话（AsyncSession）与 FastAPI 的依赖注入结合，使接口处理过程能够在 asyncio 事件循环下以非阻塞方式完成数据库 I/O，提高并发能力。"
    )
  )
  lines.push(
    para(
      "在工程上，ORM 的重要价值还体现在一致性约束与可演进性：当字段需要扩展（例如新增 `polygon_json`）时，可通过启动阶段的容错迁移与数据模型同步，降低版本升级的失败概率。"
    )
  )

  lines.push(h2("2.8 文档渲染、材料导出与可交付性"))
  lines.push(h3("2.8.1 Markdown 作为报告中间格式"))
  lines.push(
    para(
      "系统将巡检报告以 Markdown 作为中间表示格式。Markdown 具有结构清晰、易编辑、易版本管理的优点，能够兼容公文常见的标题层级、表格与列表，并便于在浏览器中进行实时预览。通过将生成与编辑统一落在 Markdown 之上，可实现“机器生成—人工修订—统一导出”的协作模式。"
    )
  )
  lines.push(h3("2.8.2 静态资源挂载与可访问性"))
  lines.push(
    para(
      "为便于前端预览与下载，后端将存储目录挂载为静态资源路径（/static），报告文件、证据截图与沙箱渲染产物均位于该目录之下。该设计将“文件交付”转化为标准 HTTP 静态访问问题，降低前端实现复杂度，同时为后续权限控制与下载审计预留扩展空间。"
    )
  )
  lines.push(h3("2.8.3 Playwright 与 PDF 导出"))
  lines.push(
    para(
      "在政务材料交付场景中，PDF 是常见归档格式。系统通过 Playwright 启动无头浏览器渲染 HTML 并导出 PDF，可最大程度保证导出效果与浏览器预览一致，避免服务端模板引擎在复杂排版下的差异。通过设置 A4 页面、页边距与背景打印等参数，导出文件可直接用于下发与归档。"
    )
  )

  lines.push(h2("2.9 本章小结"))
  lines.push(
    para(
      "本章梳理了系统的核心技术体系。后续章节将在此基础上展开系统总体设计、数据处理链路与关键功能实现细节。"
    )
  )

  return lines
}

module.exports = { chapter2 }

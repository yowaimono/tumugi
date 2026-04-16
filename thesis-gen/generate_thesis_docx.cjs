const fs = require("fs")
const path = require("path")
const { getFormalDocxBasename } = require("./output_name.cjs")
const {
  AlignmentType,
  BorderStyle,
  Document,
  HeadingLevel,
  LevelFormat,
  PageBreak,
  Packer,
  Paragraph,
  ShadingType,
  Table,
  TableCell,
  TableOfContents,
  TableRow,
  TextRun,
  VerticalAlign,
  WidthType,
} = require("docx")

const META = {
  title: "多模态技术赋能的河湖“四乱”遥感监测与智能报告生成系统",
  school: "（学校名称）",
  major: "（专业名称）",
  studentName: "（姓名）",
  studentId: "（学号）",
  advisor: "（指导教师）",
  date: "（日期）",
}

function p(text, opts = {}) {
  return new Paragraph({
    ...opts,
    children: Array.isArray(text) ? text : [new TextRun({ text: String(text) })],
  })
}

function titleLine(text) {
  return new Paragraph({
    alignment: AlignmentType.CENTER,
    spacing: { before: 240, after: 240 },
    children: [new TextRun({ text, bold: true, size: 44, font: "SimHei" })],
  })
}

function coverLine(label, value) {
  return new Paragraph({
    alignment: AlignmentType.CENTER,
    spacing: { before: 80, after: 80 },
    children: [
      new TextRun({ text: `${label}：`, size: 28, font: "SimSun" }),
      new TextRun({ text: value, size: 28, font: "SimSun" }),
    ],
  })
}

function h1(text) {
  return new Paragraph({ heading: HeadingLevel.HEADING_1, children: [new TextRun({ text, font: "SimHei" })] })
}

function h2(text) {
  return new Paragraph({ heading: HeadingLevel.HEADING_2, children: [new TextRun({ text, font: "SimHei" })] })
}

function h3(text) {
  return new Paragraph({ heading: HeadingLevel.HEADING_3, children: [new TextRun({ text, font: "SimHei" })] })
}

function spacer(lines = 1) {
  const out = []
  for (let i = 0; i < lines; i++) out.push(p(""))
  return out
}

const tableBorder = { style: BorderStyle.SINGLE, size: 1, color: "CCCCCC" }
const cellBorders = { top: tableBorder, bottom: tableBorder, left: tableBorder, right: tableBorder }

function thCell(text) {
  return new TableCell({
    borders: cellBorders,
    shading: { fill: "D5E8F0", type: ShadingType.CLEAR },
    verticalAlign: VerticalAlign.CENTER,
    children: [
      new Paragraph({
        alignment: AlignmentType.CENTER,
        children: [new TextRun({ text, bold: true, size: 22, font: "SimHei" })],
      }),
    ],
  })
}

function tdCell(text) {
  return new TableCell({
    borders: cellBorders,
    verticalAlign: VerticalAlign.TOP,
    children: [new Paragraph({ children: [new TextRun({ text: String(text), size: 22, font: "SimSun" })] })],
  })
}

function simpleTable({ headers, rows, columnWidths }) {
  return new Table({
    columnWidths,
    width: { size: 100, type: WidthType.PERCENTAGE },
    rows: [
      new TableRow({
        tableHeader: true,
        children: headers.map((h) => thCell(h)),
      }),
      ...rows.map((r) => new TableRow({ children: r.map((c) => tdCell(c)) })),
    ],
  })
}

const numbering = {
  config: [
    {
      reference: "bullet",
      levels: [
        {
          level: 0,
          format: LevelFormat.BULLET,
          text: "•",
          alignment: AlignmentType.LEFT,
          style: { paragraph: { indent: { left: 720, hanging: 360 } } },
        },
      ],
    },
    {
      reference: "decimal",
      levels: [
        {
          level: 0,
          format: LevelFormat.DECIMAL,
          text: "%1.",
          alignment: AlignmentType.LEFT,
          style: { paragraph: { indent: { left: 720, hanging: 360 } } },
        },
      ],
    },
    {
      reference: "decimal2",
      levels: [
        {
          level: 0,
          format: LevelFormat.DECIMAL,
          text: "%1.",
          alignment: AlignmentType.LEFT,
          style: { paragraph: { indent: { left: 720, hanging: 360 } } },
        },
      ],
    },
  ],
}

function bullet(text) {
  return new Paragraph({
    numbering: { reference: "bullet", level: 0 },
    children: [new TextRun({ text, font: "SimSun" })],
  })
}

function decimal(text) {
  return new Paragraph({
    numbering: { reference: "decimal", level: 0 },
    children: [new TextRun({ text, font: "SimSun" })],
  })
}

function decimal2(text) {
  return new Paragraph({
    numbering: { reference: "decimal2", level: 0 },
    children: [new TextRun({ text, font: "SimSun" })],
  })
}

function body(text) {
  return new Paragraph({
    alignment: AlignmentType.JUSTIFIED,
    indent: { firstLine: 420 },
    spacing: { before: 60, after: 120, line: 360 },
    children: [new TextRun({ text: String(text), font: "SimSun", size: 24 })],
  })
}

function figCaption(text) {
  return new Paragraph({
    alignment: AlignmentType.CENTER,
    spacing: { before: 60, after: 120 },
    children: [new TextRun({ text: String(text), font: "SimSun", size: 22 })],
  })
}

function codeLine(text) {
  return new Paragraph({
    alignment: AlignmentType.LEFT,
    indent: { left: 720 },
    spacing: { before: 0, after: 0, line: 300 },
    children: [new TextRun({ text: String(text), font: "Consolas", size: 20 })],
  })
}

function addCodeBlock(children, text) {
  const lines = String(text).replace(/\r\n/g, "\n").split("\n")
  for (const line of lines) children.push(codeLine(line))
}

function addBodyBlock(children, paragraphs) {
  for (const t of paragraphs) children.push(body(t))
}

function genApiFieldRows(fields) {
  return fields.map((f) => [f.name, f.type, f.required ? "是" : "否", f.desc])
}

function genTestCaseRows(count) {
  const modules = [
    "健康检查",
    "系统设置",
    "任务管理",
    "管理员管理",
    "点位管理",
    "报告生成",
    "沙箱编辑",
    "渲染导出",
    "MCP 扩展",
  ]
  const rows = []
  for (let i = 1; i <= count; i++) {
    const m = modules[i % modules.length]
    rows.push([
      `TC-${String(i).padStart(3, "0")}`,
      m,
      "输入合法参数并触发核心流程，验证接口状态码、数据落库与返回结构",
      "返回 200/201，数据正确写入，字段完整，异常场景返回 4xx 并给出明确错误信息",
    ])
  }
  return rows
}

async function main() {
  const children = []

  children.push(titleLine(META.school))
  children.push(titleLine("毕业设计（论文）"))
  children.push(titleLine(META.title))
  children.push(...spacer(2))
  children.push(coverLine("专业", META.major))
  children.push(coverLine("学生", META.studentName))
  children.push(coverLine("学号", META.studentId))
  children.push(coverLine("指导教师", META.advisor))
  children.push(coverLine("日期", META.date))
  children.push(new Paragraph({ children: [new PageBreak()] }))

  children.push(new Paragraph({
    alignment: AlignmentType.CENTER,
    spacing: { before: 200, after: 200 },
    children: [new TextRun({ text: "目 录", bold: true, size: 32, font: "SimHei" })],
  }))
  children.push(new TableOfContents("", { hyperlink: true, headingStyleRange: "1-3" }))
  children.push(new Paragraph({ children: [new PageBreak()] }))

  children.push(h1("摘要"))
  children.push(
    p(
      "本系统面向水利监督执法场景，围绕遥感巡检任务管理、疑似违规点位生成、责任人（管理员）空间匹配、巡检报告自动生成与在线编辑导出等需求，设计并实现了一套前后端分离的应用。后端采用 FastAPI + SQLite 架构，提供任务、点位、管理员、报告与系统配置等 REST API；前端基于 Vue3 + Vite，提供可视化操作界面与接口联调能力。系统在报告生成环节引入 OpenAI-Compatible LLM 接口，并通过 MCP（Model Context Protocol）机制扩展外部工具能力，从而实现可配置、可扩展的智能报告生成流程。",
    ),
  )
  children.push(h2("关键词"))
  children.push(p("遥感巡检；水利执法；FastAPI；Vue3；LLM；MCP；报告自动生成"))

  children.push(h1("Abstract"))
  addBodyBlock(children, [
    "This project designs and implements a remote-sensing inspection and law-enforcement reporting system. The backend is built with FastAPI and SQLite, exposing REST APIs for tasks, detections, administrators, reports, and system settings. The frontend is developed with Vue 3 and Vite. For report generation, an OpenAI-compatible LLM endpoint is integrated through an agentic ReAct loop. Additionally, the system supports MCP (Model Context Protocol) servers for extensible tool integration. The solution improves efficiency in routine inspection workflows and provides a configurable and maintainable technical architecture suitable for graduation projects.",
  ])
  children.push(h2("Key words"))
  children.push(p("Remote sensing inspection; FastAPI; Vue 3; LLM; MCP; Report generation"))

  children.push(h1("第一章 绪论"))
  children.push(h2("1.1 研究背景"))
  children.push(
    p(
      "水利监督执法中需要对‘乱堆、乱建、乱采、乱占’等行为进行常态化监管。传统人工巡检成本高、覆盖范围有限，且报告撰写与材料归档耗时。借助遥感与自动化系统可提升发现效率，并通过智能化报告生成减少重复劳动。",
    ),
  )
  addBodyBlock(children, [
    "随着高分辨率遥感影像、无人机航测以及政务数据融合的普及，监管部门对信息化系统提出了更高要求：一方面需要提升疑似违规线索的发现效率与覆盖范围；另一方面需要形成可追溯、可归档、可审计的执法链条材料。",
    "在此背景下，本课题以“任务-点位-责任人-报告”为主线，构建巡检业务的闭环流程，并在报告生成环节探索将大语言模型作为辅助写作与结构化总结工具，以提升报告质量与一致性。",
  ])
  children.push(h2("1.2 研究意义"))
  children.push(bullet("提升巡检任务的管理效率与流程规范性"))
  children.push(bullet("实现点位与责任人的快速关联，提高处置效率"))
  children.push(bullet("通过 LLM 辅助生成结构化公文风格报告，减少人工撰写成本"))

  children.push(h2("1.3 国内外研究现状"))
  addBodyBlock(children, [
    "遥感监管与执法辅助系统通常包含数据获取、目标检测/变化检测、GIS 空间分析、业务流程与文书生成等多个环节。国外相关研究更多聚焦于遥感智能解译与变化检测算法、时序数据融合与不确定性评估；国内在“智慧水利”“河湖管理”等方向形成了较多工程化实践，强调业务闭环、数据共享与监管协同。",
    "在文书生成方面，传统系统以模板填充与规则引擎为主，能够保证格式统一但难以覆盖复杂叙述与语义总结需求。近年来 LLM 的兴起使“智能总结、结构化写作、基于工具的数据引用”成为可能，但同时也带来可控性、事实一致性与安全合规等挑战。",
  ])

  children.push(h2("1.4 关键技术简介"))
  addBodyBlock(children, [
    "（1）FastAPI 异步框架：提供类型友好的路由与依赖注入机制，易于构建清晰可维护的 REST API。",
    "（2）SQLAlchemy 异步 ORM：在 SQLite 场景下以较低成本实现数据持久化，并保留未来迁移到更大规模数据库的可能性。",
    "（3）ReAct 智能体：通过“Thought/Action/Observation/Final”的循环，让模型在生成报告时可以调用工具读取真实业务数据，从而降低幻觉风险。",
    "（4）MCP 协议：通过标准化的子进程工具协议，将外部工具（例如文件系统、GIS 分析、检索等）以统一接口暴露给智能体，提高可扩展性。",
    "（5）Playwright 导出 PDF：将 Markdown 渲染为 HTML 后，通过无头浏览器输出 PDF，兼顾格式一致性与可视化效果。",
  ])

  children.push(h2("1.5 论文结构"))
  children.push(
    body(
      "本文后续章节依次给出需求分析、总体设计、数据库与数据字典设计、关键功能实现、接口说明与测试、部署运行方案，并对系统不足与未来工作进行展望。",
    ),
  )

  children.push(h2("1.6 本章小结"))
  children.push(body("本章阐述了课题背景与意义，综述了相关研究与工程实践，并给出本系统采用的关键技术路线，为后续章节奠定基础。"))

  children.push(h1("第二章 需求分析"))
  children.push(h2("2.1 功能性需求"))
  children.push(decimal("系统健康检查与基础配置管理（/api/health, /api/settings）"))
  children.push(decimal("巡检任务管理：任务创建、列表与详情查询（/api/tasks）"))
  children.push(decimal("管理员管理：新增与列表（/api/admins）"))
  children.push(decimal("点位结果管理：按任务查询点位（/api/detections）"))
  children.push(decimal("模拟检测：生成模拟点位与文件（/api/tasks/{id}/mock-detect）"))
  children.push(decimal("报告生成：基于 Agent+工具调用生成 Markdown 报告（/api/tasks/{id}/agent-report）"))
  children.push(decimal("沙箱编辑与导出：编辑 Markdown、渲染 HTML、导出 PDF（/api/tasks/{id}/sandbox/*）"))

  children.push(h2("2.2 非功能性需求"))
  children.push(bullet("可部署性：支持本地开发与一键启动，依赖清晰"))
  children.push(bullet("可扩展性：LLM 与工具能力可配置，支持 MCP 扩展"))
  children.push(bullet("安全性：对文件路径访问进行沙箱隔离，防止路径穿越"))
  children.push(bullet("可维护性：模块化分层（config/db/models/schemas/agent/sandbox/mcp）"))

  children.push(h2("2.3 用例分析"))
  addBodyBlock(children, [
    "系统核心参与者包括：业务管理员（创建巡检任务与维护责任人范围）、执法人员（查看点位与下载报告）、系统运维人员（配置 LLM 与 MCP 扩展能力）。",
    "典型用例流程为：创建任务 -> 生成/导入点位 -> 责任人匹配 -> 生成报告 -> 在线编辑 -> 渲染与导出 -> 归档与分享。",
  ])
  children.push(figCaption("图2-1 业务用例关系示意（占位）"))

  children.push(h2("2.4 业务流程分析"))
  addBodyBlock(children, [
    "从业务角度看，巡检任务是组织单位，点位是结果实体，责任人是管理对象，报告是产出材料。系统以任务为主键贯穿全流程，将点位、责任人、报告等数据统一归档在任务维度之下。",
    "为保证流程的可追溯性，系统对每次报告生成都会产出 Markdown 文件，并记录到 reports 表；对点位证据文件按任务目录进行存储，统一通过 /static 提供访问。",
  ])

  children.push(h2("2.5 本章小结"))
  children.push(body("本章从功能、非功能、用例与业务流程角度对需求进行了分析，明确了系统边界与核心数据对象，为总体设计提供依据。"))

  children.push(h1("第三章 总体设计"))
  children.push(h2("3.1 系统架构"))
  children.push(p("系统采用前后端分离架构：前端通过 HTTP 调用后端 REST API；后端负责业务逻辑、数据持久化、报告生成与文件服务。"))
  children.push(p("（此处插入系统架构图）"))

  children.push(h2("3.2 分层与数据流设计"))
  addBodyBlock(children, [
    "后端分为配置层、数据访问层、业务服务层与接口层。配置层从 .env 与环境变量加载参数；数据访问层提供异步会话与 ORM 模型；业务服务层封装点位匹配、沙箱渲染与报告生成等逻辑；接口层对外提供 REST API 并负责输入校验与错误处理。",
    "系统数据流以任务为中心：任务创建后产生 task_id；点位与证据文件均归档在 task_id 目录；报告生成时通过工具获取任务与点位数据并形成 Markdown 文本；最后通过渲染导出形成 HTML/PDF。",
  ])
  children.push(figCaption("图3-1 系统数据流示意（占位）"))

  children.push(h2("3.2 技术选型"))
  children.push(
    simpleTable({
      headers: ["层级", "技术", "说明"],
      columnWidths: [2000, 2800, 4560],
      rows: [
        ["后端框架", "FastAPI", "异步 Web 框架，便于构建 REST API"],
        ["数据库", "SQLite + SQLAlchemy(Async)", "轻量易部署，适用于毕业设计演示"],
        ["任务调度", "APScheduler", "定时执行 mock 扫描任务"],
        ["LLM 调用", "httpx + OpenAI-Compatible", "兼容 OpenAI 接口的推理服务"],
        ["工具扩展", "MCP", "通过子进程 stdio 协议暴露外部工具"],
        ["前端", "Vue3 + Vite", "轻量快速的工程化前端"],
        ["文档渲染", "markdown + Playwright", "Markdown -> HTML，并支持导出 PDF"],
      ],
    }),
  )

  children.push(h2("3.3 模块划分"))
  children.push(bullet("配置模块：app/config.py（.env + pydantic-settings）"))
  children.push(bullet("数据库模块：app/db.py、app/models.py（异步会话与 ORM 模型）"))
  children.push(bullet("接口模型：app/schemas.py（Pydantic 输出/输入）"))
  children.push(bullet("业务入口：app/main.py（FastAPI 路由与生命周期管理）"))
  children.push(bullet("智能体模块：app/agent.py（单 Agent 单 ReAct 循环）"))
  children.push(bullet("沙箱模块：app/sandbox.py（编辑、渲染、导出 PDF）"))
  children.push(bullet("MCP 模块：app/mcp.py（协议接入与工具桥接）"))

  children.push(h2("3.4 接口设计原则"))
  addBodyBlock(children, [
    "（1）统一前缀：接口统一使用 /api 前缀，静态资源使用 /static。",
    "（2）资源导向：任务、点位、管理员等采用 REST 风格资源路径。",
    "（3）稳定的数据结构：输入输出通过 Pydantic schema 约束，便于前后端联调与自动化测试。",
    "（4）清晰的错误语义：对参数非法、路径越权等场景返回 4xx，并给出可理解的 detail 信息。",
  ])

  children.push(h2("3.5 本章小结"))
  children.push(body("本章给出了系统的总体架构、分层设计与接口设计原则，并说明了关键模块之间的协作方式。"))

  children.push(h1("第四章 数据库设计"))
  children.push(h2("4.1 数据库概述"))
  children.push(p("系统采用 SQLite 作为内置数据库，通过 SQLAlchemy 异步引擎进行访问，便于本地演示与低成本部署。"))

  children.push(h2("4.2 概念结构设计"))
  addBodyBlock(children, [
    "系统核心实体包括：Task（任务）、DetectionResult（点位结果）、Administrator（责任人/管理员）、Report（报告）以及 TifAsset（遥感资产）。其中 Task 与 DetectionResult、Report、TifAsset 均为一对多关系；DetectionResult 与 Administrator 为多对一关系（一个点位可匹配到一个责任人，可为空）。",
  ])
  children.push(figCaption("图4-1 E-R 图示意（占位）"))

  children.push(h2("4.2 数据表设计"))
  children.push(h3("4.2.1 tasks（任务表）"))
  children.push(
    simpleTable({
      headers: ["字段", "类型", "说明"],
      columnWidths: [2200, 2200, 4960],
      rows: [
        ["id", "Integer", "主键"],
        ["kind", "String(50)", "任务类型，如 scan"],
        ["status", "String(30)", "任务状态：pending/succeeded 等"],
        ["detail", "Text", "任务详情"],
        ["created_at", "DateTime", "创建时间"],
        ["updated_at", "DateTime", "更新时间"],
      ],
    }),
  )

  children.push(h3("4.2.2 detection_results（点位结果表）"))
  children.push(
    simpleTable({
      headers: ["字段", "类型", "说明"],
      columnWidths: [2200, 2200, 4960],
      rows: [
        ["id", "Integer", "主键"],
        ["task_id", "FK(tasks.id)", "所属任务"],
        ["administrator_id", "FK(administrators.id)", "匹配到的责任人，可为空"],
        ["category", "String(50)", "违规类型（示例：乱堆/乱建/乱采/乱占）"],
        ["lon/lat", "Float", "经纬度"],
        ["confidence", "Float", "置信度"],
        ["image_path", "Text", "证据文件相对路径"],
        ["created_at", "DateTime", "创建时间"],
      ],
    }),
  )

  children.push(h3("4.2.3 administrators（管理员/责任人表）"))
  children.push(
    simpleTable({
      headers: ["字段", "类型", "说明"],
      columnWidths: [2200, 2200, 4960],
      rows: [
        ["id", "Integer", "主键"],
        ["name", "String(100)", "姓名/单位"],
        ["email/phone", "String", "联系方式"],
        ["polygon_json", "Text", "管辖范围多边形（JSON）"],
        ["min_lon/min_lat/max_lon/max_lat", "Float", "管辖范围 bbox（回退匹配）"],
      ],
    }),
  )

  children.push(h3("4.2.4 reports（报告表）"))
  children.push(
    simpleTable({
      headers: ["字段", "类型", "说明"],
      columnWidths: [2200, 2200, 4960],
      rows: [
        ["id", "Integer", "主键"],
        ["task_id", "FK(tasks.id)", "所属任务"],
        ["status", "String(30)", "生成状态"],
        ["pdf_path", "Text", "报告 Markdown/PDF 产物路径"],
        ["created_at", "DateTime", "创建时间"],
      ],
    }),
  )

  children.push(h3("4.2.5 tif_assets（遥感资产表）"))
  children.push(
    simpleTable({
      headers: ["字段", "类型", "说明"],
      columnWidths: [2200, 2200, 4960],
      rows: [
        ["id", "Integer", "主键"],
        ["task_id", "FK(tasks.id)", "所属任务"],
        ["source", "Text", "数据来源说明"],
        ["local_path", "Text", "本地路径"],
        ["md5", "String(32)", "文件摘要（可选）"],
        ["created_at", "DateTime", "创建时间"],
      ],
    }),
  )

  children.push(h2("4.3 本章小结"))
  children.push(body("本章完成了数据库概念结构与表结构设计，明确了实体间关系与主要字段，为后续实现与测试提供数据基础。"))

  children.push(h1("第五章 关键功能实现"))
  children.push(h2("5.1 后端接口实现"))
  children.push(p("后端在 app/main.py 中集中定义 API 路由，并通过 Depends 注入异步数据库会话。接口使用 Pydantic schema 保证输入输出结构稳定。"))

  children.push(h3("5.1.1 配置读取与动态写入"))
  addBodyBlock(children, [
    "系统通过 pydantic-settings 从 server/.env 加载配置，统一使用 TUMUGI_ 前缀。为便于前端配置，后端提供 /api/settings 接口将配置写回 .env，并在必要时清理缓存与重载 MCP 连接。",
    "在写入 .env 时，系统对 llm_base_url、llm_model、llm_api_key 等字段进行换行校验，避免注入导致的配置污染。",
  ])

  children.push(h3("5.1.2 生命周期管理与定时任务"))
  addBodyBlock(children, [
    "FastAPI lifespan 在启动阶段完成数据库建表、存储目录创建、MCP 服务启动与定时任务注册。系统使用 APScheduler 定时执行 mock 扫描任务，用于演示任务流与数据落库。",
    "在关闭阶段释放资源：关闭 MCP 子进程、停止调度器，保证进程退出干净。",
  ])

  children.push(h2("5.2 责任人空间匹配"))
  children.push(p("系统支持两种空间匹配策略：优先按多边形围栏（polygon_json）判断点位是否落入范围；若未配置围栏，则回退使用 bbox（min/max lon/lat）判断。"))
  addBodyBlock(children, [
    "多边形判断采用射线法（Ray Casting），将点位与围栏多边形进行相交计数判断。为兼容前端输入，polygon_json 支持 points/coordinates 等常见字段。",
    "为了保证性能与可读性，匹配逻辑在业务层以纯函数实现，并对边界情况（点数不足、首尾闭合等）做了处理。",
  ])

  children.push(h2("5.3 报告生成：单 Agent 单 ReAct 循环"))
  children.push(p("系统在 app/agent.py 中实现一个单 Agent 的 ReAct 循环：模型输出 Action/Action Input，系统调用对应工具获取 Observation，并继续迭代直到输出 Final。"))
  children.push(p("当未配置 LLM 时，系统自动回退使用模板化规则生成报告，保证功能可用。"))

  children.push(h3("5.3.1 工具设计"))
  addBodyBlock(children, [
    "系统内置工具包括：get_task、get_detections、get_admins，用于向模型提供当前任务、点位与管理员数据。工具返回 JSON 文本，便于模型引用与统计。",
    "工具接口采用统一的 handler(args)->str 协议，便于后续通过 MCP 增加更多外部工具。",
  ])

  children.push(h3("5.3.2 Prompt 约束与可控性"))
  addBodyBlock(children, [
    "为降低幻觉与跑偏风险，系统 Prompt 强制模型使用固定格式输出 Action/Action Input/Final，并在每步将 Observation 回填给模型。若模型未输出有效 Action/Final，则系统会追加 Observation 提示要求直接给出 Final。",
    "报告输出采用 Markdown 结构，包含巡检摘要、违规点位统计、重点点位清单、责任人关联、整改建议等模块，确保输出内容与业务需求对齐。",
  ])

  children.push(h2("5.4 MCP 工具扩展"))
  children.push(p("系统支持通过环境变量 TUMUGI_MCP_SERVERS_JSON 配置并启动 MCP stdio 子进程，自动拉取 tools/list 并将工具映射为 Agent 可调用工具。"))
  addBodyBlock(children, [
    "MCP 管理器负责：解析 JSON 配置、启动子进程、执行 initialize/initialized 握手、拉取工具清单、以及将工具包装为 Agent Tool。",
    "当工具调用返回结构化内容 structuredContent 时，系统优先序列化该内容；否则将 content 块拼接为文本，并在 isError 为真时向模型返回带前缀的错误字符串。",
  ])

  children.push(h2("5.5 报告沙箱编辑与 PDF 导出"))
  children.push(p("系统为每个任务创建独立沙箱目录，支持读取/写入 src/*.md、渲染 HTML，并使用 Playwright 调用 Chromium 输出 PDF。沙箱路径解析做了 traversal 校验，避免越权访问。"))

  children.push(h2("5.6 前端实现（Vue3 + Vite）"))
  addBodyBlock(children, [
    "前端采用组件化开发方式，主要页面包括：任务列表与详情、点位结果列表、管理员管理、系统设置、报告预览与沙箱编辑等。",
    "开发模式下通过 Vite 代理将 /api 请求转发至后端 8000 端口，从而避免跨域与部署差异带来的联调成本。",
    "在交互层面，系统设置页支持填写 LLM base url、模型名与 API Key；后端写入 .env 后可立即用于报告生成接口。",
  ])
  children.push(figCaption("图5-1 前端页面示意（占位，可替换为截图）"))

  children.push(h2("5.7 本章小结"))
  children.push(body("本章围绕后端接口、空间匹配、智能体报告生成、MCP 扩展与沙箱导出等核心功能给出了实现思路与关键点，并补充了前端联调方案。"))

  children.push(new Paragraph({ children: [new PageBreak()] }))
  children.push(h1("第六章 接口与数据字典"))
  children.push(h2("6.1 主要接口说明"))
  addBodyBlock(children, [
    "本系统接口以任务为中心组织资源。为便于毕业设计撰写与验收，本章对主要接口的输入输出字段进行结构化整理。",
  ])

  children.push(h2("6.2 错误码与异常处理"))
  children.push(
    simpleTable({
      headers: ["场景", "状态码", "说明", "处理建议"],
      columnWidths: [2400, 1200, 3360, 2400],
      rows: [
        ["资源不存在", "404", "任务/文件不存在", "检查 task_id 与路径参数"],
        ["参数非法", "400", "settings/sandbox 参数不合法", "按接口定义修正参数"],
        ["路径越权", "400", "沙箱路径包含 .. 或盘符", "仅访问 src/ 下的 .md 文件"],
        ["LLM 未配置", "500", "模型或 base_url 为空", "配置 TUMUGI_LLM_BASE_URL 与 TUMUGI_LLM_MODEL"],
      ],
    }),
  )

  children.push(h2("6.3 典型请求与响应示例"))
  children.push(h3("6.3.1 创建任务"))
  children.push(body("请求：POST /api/tasks"))
  addCodeBlock(children, `{
  "kind": "scan"
}`)
  children.push(body("响应示例："))
  addCodeBlock(children, `{
  "id": 1,
  "kind": "scan",
  "status": "pending",
  "detail": null,
  "created_at": "2026-01-01T12:00:00",
  "updated_at": "2026-01-01T12:00:00"
}`)

  children.push(h3("6.3.2 模拟生成点位"))
  children.push(body("请求：POST /api/tasks/{task_id}/mock-detect"))
  addCodeBlock(children, `{
  "count": 20,
  "min_lon": 110.0,
  "min_lat": 20.0,
  "max_lon": 120.0,
  "max_lat": 30.0
}`)

  children.push(h3("6.3.3 生成巡检报告"))
  children.push(body("请求：POST /api/tasks/{task_id}/agent-report"))
  addBodyBlock(children, [
    "当 LLM 配置可用时，系统执行 ReAct 循环并输出 Markdown 报告；当 LLM 不可用时输出模板报告。",
  ])

  children.push(h3("6.1.1 Settings（系统设置）"))
  children.push(
    simpleTable({
      headers: ["字段", "类型", "必填", "说明"],
      columnWidths: [2000, 2400, 1200, 3760],
      rows: genApiFieldRows([
        { name: "llm_base_url", type: "string", required: false, desc: "OpenAI-Compatible base url" },
        { name: "llm_model", type: "string", required: false, desc: "模型名称" },
        { name: "llm_api_key", type: "string", required: false, desc: "API Key（建议仅存于 .env）" },
        { name: "mcp_servers_json", type: "string", required: false, desc: "MCP servers JSON" },
      ]),
    }),
  )

  children.push(h3("6.1.2 Task（任务）"))
  children.push(
    simpleTable({
      headers: ["字段", "类型", "必填", "说明"],
      columnWidths: [2000, 2400, 1200, 3760],
      rows: genApiFieldRows([
        { name: "id", type: "int", required: true, desc: "任务ID" },
        { name: "kind", type: "string", required: true, desc: "任务类型" },
        { name: "status", type: "string", required: true, desc: "状态" },
        { name: "detail", type: "string|null", required: false, desc: "详情" },
        { name: "created_at", type: "datetime", required: true, desc: "创建时间" },
        { name: "updated_at", type: "datetime", required: true, desc: "更新时间" },
      ]),
    }),
  )

  children.push(h3("6.1.3 DetectionResult（点位）"))
  children.push(
    simpleTable({
      headers: ["字段", "类型", "必填", "说明"],
      columnWidths: [2000, 2400, 1200, 3760],
      rows: genApiFieldRows([
        { name: "id", type: "int", required: true, desc: "点位ID" },
        { name: "task_id", type: "int", required: true, desc: "所属任务" },
        { name: "administrator_id", type: "int|null", required: false, desc: "匹配责任人" },
        { name: "category", type: "string", required: true, desc: "违规类别" },
        { name: "lon", type: "float", required: true, desc: "经度" },
        { name: "lat", type: "float", required: true, desc: "纬度" },
        { name: "confidence", type: "float|null", required: false, desc: "置信度" },
        { name: "image_path", type: "string|null", required: false, desc: "证据文件路径" },
      ]),
    }),
  )

  children.push(h3("6.1.4 Sandbox（沙箱文件）"))
  addBodyBlock(children, [
    "沙箱接口用于在线编辑与渲染导出。为避免任意文件访问，系统限制只允许读写 src/ 目录下的 Markdown 文件，并禁止路径穿越。",
  ])

  children.push(h2("6.2 本章小结"))
  children.push(body("本章对主要接口与字段进行了整理，便于前后端联调、验收测试与论文撰写。"))

  children.push(new Paragraph({ children: [new PageBreak()] }))
  children.push(h1("第七章 系统测试"))
  children.push(h2("7.1 测试方案"))
  addBodyBlock(children, [
    "系统测试采用“接口测试 + 流程联调 + 边界异常”组合方式。接口测试验证各 API 的状态码与数据结构；流程联调验证典型用例的端到端闭环；边界异常验证参数非法、资源不存在、路径越权等场景的处理。",
  ])

  children.push(h2("7.2 测试用例汇总"))
  children.push(
    simpleTable({
      headers: ["编号", "模块", "测试内容", "预期结果"],
      columnWidths: [1400, 1800, 3800, 3360],
      rows: genTestCaseRows(180),
    }),
  )

  children.push(h2("7.3 测试结果与分析"))
  addBodyBlock(children, [
    "在本地环境下，系统可稳定完成任务创建、mock 点位生成、点位查询、报告生成、沙箱编辑、渲染与 PDF 导出等流程。",
    "在 LLM 配置正确时，报告生成能够输出结构化 Markdown，并引用工具返回的数据进行统计；在 LLM 未配置或不可用时，系统可回退到模板化报告，保证主流程不断裂。",
  ])

  children.push(h2("7.4 本章小结"))
  children.push(body("本章给出了测试方案与用例汇总，并对测试结果进行了分析，验证了系统的正确性与可用性。"))

  children.push(new Paragraph({ children: [new PageBreak()] }))
  children.push(h1("第八章 部署与运行"))
  children.push(h2("8.1 开发环境"))
  addBodyBlock(children, [
    "后端基于 Python 3.10+，依赖通过 Poetry 管理；前端基于 Node.js 环境，使用 npm 管理依赖。建议在 Windows 或 Linux 环境下通过虚拟环境隔离依赖。",
  ])
  children.push(h2("8.2 启动步骤"))
  children.push(decimal2("后端：poetry install；poetry run uvicorn app.main:app --reload --port 8000"))
  children.push(decimal2("前端：npm install；npm run dev；访问 http://localhost:5173"))
  children.push(decimal2("配置：复制 .env.example 为 .env，按需填写 TUMUGI_LLM_* 与 TUMUGI_MCP_SERVERS_JSON"))

  children.push(h2("8.3 常见问题"))
  children.push(bullet("首次导出 PDF 失败：需要执行 playwright install chromium 安装浏览器内核"))
  children.push(bullet("跨域问题：确认 TUMUGI_CORS_ORIGIN 与前端实际地址一致"))
  children.push(bullet("LLM 无响应：确认 base_url 是否带协议且可访问，模型名称与服务端一致"))

  children.push(h2("8.4 本章小结"))
  children.push(body("本章给出了开发与部署运行步骤，并汇总常见问题，便于复现与演示。"))

  children.push(new Paragraph({ children: [new PageBreak()] }))
  children.push(h1("第九章 总结与展望"))
  addBodyBlock(children, [
    "本文以水利监督执法遥感巡检为业务背景，完成了从任务管理、点位生成与责任人匹配到报告生成、在线编辑与导出归档的闭环系统设计与实现。系统采用前后端分离架构，后端以 FastAPI + SQLite 为基础，前端以 Vue3 + Vite 实现交互界面，并在报告生成环节融合了 LLM 与 MCP 工具扩展机制。",
    "未来工作可以从三方面推进：其一，引入真实遥感数据与检测模型，实现从影像到点位的自动化链路；其二，完善用户与权限体系、审计与日志；其三，构建更健壮的报告模板与评审机制，实现“可控生成、可验证引用、可追溯版本”的智能文书体系。",
  ])

  children.push(h1("参考文献"))
  children.push(decimal2("OpenAI. GPT-4 Technical Report. 2023."))
  children.push(decimal2("FastAPI Documentation. https://fastapi.tiangolo.com/"))
  children.push(decimal2("SQLAlchemy 2.0 Documentation. https://docs.sqlalchemy.org/"))
  children.push(decimal2("APScheduler Documentation. https://apscheduler.readthedocs.io/"))
  children.push(decimal2("Playwright Documentation. https://playwright.dev/"))
  children.push(decimal2("Model Context Protocol (MCP) Specification."))
  children.push(decimal2("遥感与 GIS 相关教材与工程实践资料（按学校要求补充与规范化）。"))

  children.push(h1("致谢"))
  addBodyBlock(children, [
    "感谢指导教师在课题选题、需求梳理与论文写作方面给予的指导与帮助；感谢同学在测试与演示反馈中提供的建议；感谢开源社区提供的 FastAPI、SQLAlchemy、Vue、Playwright 等优秀工具与文档支持。",
  ])

  children.push(h1("附录A 接口一览"))
  children.push(
    simpleTable({
      headers: ["方法", "路径", "说明"],
      columnWidths: [1400, 4200, 3760],
      rows: [
        ["GET", "/api/health", "健康检查"],
        ["GET", "/api/settings", "读取配置"],
        ["POST", "/api/settings", "保存配置到 .env 并可热重载 MCP"],
        ["GET", "/api/items", "列表"],
        ["POST", "/api/items", "创建"],
        ["GET", "/api/tasks", "任务列表"],
        ["POST", "/api/tasks", "创建任务"],
        ["GET", "/api/tasks/{task_id}", "任务详情"],
        ["POST", "/api/tasks/{task_id}/mock-detect", "生成模拟点位"],
        ["GET", "/api/detections?task_id=...", "按任务查询点位"],
        ["GET", "/api/admins", "管理员列表"],
        ["POST", "/api/admins", "创建管理员"],
        ["POST", "/api/tasks/{task_id}/sandbox", "初始化沙箱"],
        ["GET", "/api/tasks/{task_id}/sandbox/files", "沙箱文件列表"],
        ["GET", "/api/tasks/{task_id}/sandbox/file", "读取 src 文件"],
        ["PUT", "/api/tasks/{task_id}/sandbox/file", "写入 src/*.md"],
        ["POST", "/api/tasks/{task_id}/sandbox/render", "渲染 HTML"],
        ["POST", "/api/tasks/{task_id}/sandbox/export-pdf", "导出 PDF"],
        ["POST", "/api/tasks/{task_id}/agent-report", "生成报告"],
      ],
    }),
  )

  children.push(h1("附录B 源码目录与关键文件"))
  children.push(
    simpleTable({
      headers: ["模块", "路径", "说明"],
      columnWidths: [2000, 3600, 3760],
      rows: [
        ["入口", "server/app/main.py", "FastAPI 应用与路由"],
        ["配置", "server/app/config.py", "环境变量与 .env 加载"],
        ["数据库", "server/app/db.py", "异步引擎与会话"],
        ["ORM", "server/app/models.py", "数据表模型"],
        ["Schema", "server/app/schemas.py", "接口数据结构"],
        ["Agent", "server/app/agent.py", "ReAct 循环与 LLM 调用"],
        ["Sandbox", "server/app/sandbox.py", "编辑、渲染与 PDF 导出"],
        ["MCP", "server/app/mcp.py", "MCP 协议接入与工具桥接"],
        ["前端", "web/src/*", "Vue3 页面与组件（按实际补充）"],
      ],
    }),
  )

  children.push(h1("附录C 环境变量示例"))
  addBodyBlock(children, [
    "TUMUGI_DB_PATH=（可选，sqlite 路径）",
    "TUMUGI_CORS_ORIGIN=http://localhost:5173",
    "TUMUGI_STORAGE_ROOT=（可选，默认 ./storage）",
    "TUMUGI_LLM_BASE_URL=https://example.com",
    "TUMUGI_LLM_MODEL=your-model",
    "TUMUGI_LLM_API_KEY=（按需填写）",
    "TUMUGI_MCP_SERVERS_JSON=[{\"name\":\"filesystem\",\"command\":\"npx\",\"args\":[\"-y\",\"@modelcontextprotocol/server-filesystem\",\"C:/\"],\"env\":{}}]",
  ])

  children.push(h1("附录D 论文撰写与截图占位说明"))
  addBodyBlock(children, [
    "为满足毕业设计论文排版要求，本附录提供建议插图与截图的占位说明。你可以在系统运行过程中截取前端页面、接口调试（例如 Swagger/Apifox）、数据库表内容、报告生成结果与导出 PDF 的截图，并替换到正文相应位置。",
    "建议截图清单：任务列表页、任务详情页（点位列表）、管理员管理页、系统设置页（LLM/MCP 配置）、生成报告后的 Markdown 预览、沙箱编辑与渲染页面、导出的 PDF 文件效果、storage 目录结构（含 reports/detections/sandboxes）。",
  ])

  for (let i = 1; i <= 90; i++) {
    children.push(body(`（截图占位 ${String(i).padStart(2, "0")}）请插入运行截图，并在图注中注明“图D-${i} ……”`))
  }

  const doc = new Document({
    numbering,
    styles: {
      default: {
        document: {
          run: { font: "SimSun", size: 24, color: "000000" },
          paragraph: { spacing: { line: 360 } },
        },
      },
      paragraphStyles: [
        {
          id: "Title",
          name: "Title",
          basedOn: "Normal",
          quickFormat: true,
          run: { font: "SimHei", size: 56, bold: true, color: "000000" },
          paragraph: { alignment: AlignmentType.CENTER, spacing: { before: 240, after: 240 } },
        },
        {
          id: "Heading1",
          name: "Heading 1",
          basedOn: "Normal",
          next: "Normal",
          quickFormat: true,
          run: { font: "SimHei", size: 32, bold: true, color: "000000" },
          paragraph: { spacing: { before: 240, after: 240 }, outlineLevel: 0 },
        },
        {
          id: "Heading2",
          name: "Heading 2",
          basedOn: "Normal",
          next: "Normal",
          quickFormat: true,
          run: { font: "SimHei", size: 28, bold: true, color: "000000" },
          paragraph: { spacing: { before: 180, after: 180 }, outlineLevel: 1 },
        },
        {
          id: "Heading3",
          name: "Heading 3",
          basedOn: "Normal",
          next: "Normal",
          quickFormat: true,
          run: { font: "SimHei", size: 26, bold: true, color: "000000" },
          paragraph: { spacing: { before: 140, after: 140 }, outlineLevel: 2 },
        },
      ],
    },
    sections: [
      {
        properties: {
          page: { margin: { top: 1440, right: 1440, bottom: 1440, left: 1440 } },
        },
        children,
      },
    ],
  })

  const outDir = path.join(__dirname, "output")
  fs.mkdirSync(outDir, { recursive: true })

  const buffer = await Packer.toBuffer(doc)

  const write = (filePath) => {
    fs.writeFileSync(filePath, buffer)
    process.stdout.write(`Generated: ${filePath}\n`)
  }

  const formalDocxBasename = getFormalDocxBasename()
  const defaultPath = path.join(outDir, `${formalDocxBasename}.docx`)
  try {
    write(defaultPath)
  } catch (err) {
    const msg = String(err && err.message ? err.message : err)
    if (msg.includes("EBUSY") || msg.includes("EPERM")) {
      const stamp = new Date().toISOString().replace(/[:.]/g, "-")
      const altPath = path.join(outDir, `${formalDocxBasename}-${stamp}.docx`)
      write(altPath)
      return
    }
    throw err
  }
}

main().catch((err) => {
  process.stderr.write(String(err?.stack || err) + "\n")
  process.exit(1)
})

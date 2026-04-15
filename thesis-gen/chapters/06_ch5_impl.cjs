const { h1, h2, h3, para } = require("../lib/format.cjs")

function chapter5() {
  const lines = []

  lines.push(h1("第五章 系统重要功能的实际与实现"))

  lines.push(h2("5.1 异步任务调度系统的实现"))
  lines.push(h3("5.1.1 FastAPI 生命周期管理（lifespan）"))
  lines.push(
    para(
      "系统后端采用 FastAPI 作为 Web 服务框架，并通过 `asynccontextmanager` 定义应用生命周期钩子（lifespan）。在应用启动阶段，系统会执行数据库初始化（创建表结构）、存储根目录初始化、MCP 工具服务启动以及后台调度器启动等关键动作；在应用关闭阶段再统一释放外部资源（如关闭 MCP 子进程、停止调度器）。"
    )
  )
  lines.push(
    para(
      "以 `tumugi/server/app/main.py` 为例，系统通过 `engine.begin()` 启动数据库连接，在启动时执行 `Base.metadata.create_all` 以保证表结构存在；同时对管理员表执行一次 `ALTER TABLE ... ADD COLUMN polygon_json` 的容错迁移（若字段已存在则捕获异常忽略）。该策略在毕业设计项目中具有较强的可移植性：即使数据库尚未初始化或历史结构有差异，也能在启动时自动对齐到可运行状态。"
    )
  )
  lines.push(h3("5.1.2 后台调度器与定时任务"))
  lines.push(
    para(
      "系统使用 APScheduler 的 `AsyncIOScheduler` 作为定时任务调度框架。在 `lifespan` 内，调度器会注册一个固定周期触发的巡检任务（示例为每 12 小时执行一次的 `_mock_scan_job`），并通过 `scheduler.start()` 启动。该设计的工程意义在于：将“定时巡检”的业务需求从 API 请求中解耦出来，使得系统在无人操作时也能保持常态化运行。"
    )
  )
  lines.push(
    para(
      "在异步架构下，调度器与 FastAPI 共用同一事件循环（asyncio loop），避免了多线程定时任务与异步 ORM 之间的并发冲突。任务函数内部通过 `AsyncSessionLocal` 获取异步数据库会话，完成任务表记录的写入与提交，从而形成可追溯的任务链路。"
    )
  )

  lines.push(h2("5.2 核心 API 的设计与安全保障"))
  lines.push(h3("5.2.1 RESTful 路由组织与统一响应"))
  lines.push(
    para(
      "系统对外提供的 API 以 `/api` 为统一前缀，面向任务（Task）、检测结果（DetectionResult）、管理员（Administrator）、报告（Report）以及沙箱（Sandbox）等领域对象进行建模，遵循 RESTful 风格设计。FastAPI 结合 Pydantic Schema 实现了结构化请求/响应校验，能够在参数缺失或类型不匹配时直接返回明确的 4xx 错误，降低前后端联调成本。"
    )
  )
  lines.push(h3("5.2.2 静态资源挂载与访问边界"))
  lines.push(
    para(
      "系统通过 `StaticFiles` 将存储根目录挂载到 `/static` 路径下，用于提供检测证据文件与报告文件的访问。为避免任意文件暴露，系统将所有生成产物限定存储在 `storage_root` 下的子目录中（如 reports、detections、sandboxes）。通过目录边界约束，能够将“可访问文件集合”限定在业务允许的范围内，从而降低误配置带来的安全风险。"
    )
  )

  lines.push(h2("5.3 空间关联模块的算法细节"))
  lines.push(h3("5.3.1 点在多边形内判定（射线法）"))
  lines.push(
    para(
      "空间关联用于回答“该违规点位归属哪个责任人”。系统在 `main.py` 中实现了 `_point_in_polygon` 函数作为点在多边形内判定的核心算法。其思路与第四章的射线法一致：遍历多边形边界的每条线段，判断射线与边界是否发生交叉，并通过交叉次数的奇偶性确定包含关系。为了避免除零错误，工程实现中对分母为 0 的情况使用极小量 `1e-12` 进行平滑处理，保证数值稳定性。"
    )
  )
  lines.push(h3("5.3.2 多边形 JSON 解析与容错"))
  lines.push(
    para(
      "管理员辖区可能来自不同数据源（如前端绘制、外部 GIS 导入），其 JSON 结构可能是列表或字典。系统通过 `_parse_polygon_json` 进行容错解析：支持 `points` 或 `coordinates` 字段；支持首尾闭合点重复的情况（若首尾相同则去掉最后一个点）；并对点坐标做 float 转换校验。该容错解析能显著降低数据格式差异导致的运行失败风险。"
    )
  )
  lines.push(h3("5.3.3 多级匹配策略：polygon 优先 + bbox 回退"))
  lines.push(
    para(
      "系统通过 `_match_admin` 实现多级匹配：若管理员配置了 `polygon_json`，则优先使用射线法进行精确匹配；若未配置多边形，则回退到 bbox（min_lon/min_lat/max_lon/max_lat）矩形匹配。该策略体现了工程系统的渐进式建设思想：在数据建设不完善的早期，bbox 匹配可以保证可用性；在数据逐步完善后，多边形匹配可提供更精细的责任边界划分。"
    )
  )

  lines.push(h2("5.4 基于 ReAct 框架的智能 Agent 实现"))
  lines.push(h3("5.4.1 Agent 与 Tool 抽象"))
  lines.push(
    para(
      "系统在 `agent.py` 中定义 `Tool` 数据结构（name、description、handler），用于统一抽象“可被模型调用的外部能力”。其中 handler 为异步函数，输入为 JSON 对象并返回字符串形式的 Observation。该抽象使得工具既可以来源于系统内部（任务/点位/管理员查询），也可以来源于 MCP 外部工具服务器，从而形成可扩展的能力体系。"
    )
  )
  lines.push(h3("5.4.2 LLM 调用与可用性判定"))
  lines.push(
    para(
      "`Agent` 通过 `httpx.AsyncClient` 访问 OpenAI-Compatible 的 `/v1/chat/completions` 接口，核心请求参数包含 model、messages 与 temperature（工程实现中设为 0.2 以降低输出随机性）。系统以 `base_url` 与 `model` 是否配置作为 LLM 可用性判定条件，若未配置则认为 LLM 不可用，从而进入模板化降级流程。"
    )
  )
  lines.push(h3("5.4.3 ReAct 循环的受控执行与异常处理"))
  lines.push(
    para(
      "`Agent.run_react` 采用受控循环执行（默认 max_steps=6）。每轮循环先获取模型输出，再通过正则表达式解析 `Action:` 与 `Action Input:`，并尝试将 Action Input 解析为 JSON；若模型直接输出 `Final:` 则立即返回。若未解析到 Action/Final，系统会将当前输出追加到对话历史，并要求模型直接给出 Final；若 Action 指向未知工具，则回填“Unknown tool”的 Observation 并要求输出 Final。该设计实现了“可控失败”，避免模型无限循环或产生不可解释行为。"
    )
  )
  lines.push(h3("5.4.4 报告生成 API 的端到端实现"))
  lines.push(
    para(
      "系统在 `main.py` 中提供 `/api/tasks/{task_id}/agent-report` 路由作为报告生成入口。接口通过异步 ORM 查询任务、检测结果与管理员信息，构建内置工具 `get_task/get_detections/get_admins`，并在 MCP 可用时追加 MCP 工具集合。随后根据 LLM 可用性选择 ReAct 生成或 `fallback_report` 降级生成，并将最终 Markdown 报告写入 `storage_root/reports` 目录，同时创建 `Report` 数据库记录，返回 report_url 与 content_markdown，支撑前端即时预览与后续归档。"
    )
  )
  lines.push(h3("5.4.5 无大模型时的模板化降级"))
  lines.push(
    para(
      "当 LLM 不可用或未配置时，系统调用 `Agent.fallback_report` 生成模板报告。该报告通过 Counter 统计违规类别数量，输出巡检摘要、点位明细 Top10、整改建议模板与责任人匹配说明等固定结构，从而保证在无大模型条件下业务仍可交付最小可用成果，并为人工复核提供规范化底稿。"
    )
  )

  lines.push(h3("5.4.6 Prompt 模板化与结构化输出约束（可扩展设计）"))
  lines.push(
    para(
      "为进一步提升政务材料的规范性，后续可将 Agent 的 system prompt 与 user prompt 从“自由文本描述”升级为“可配置模板 + 槽位填充”的方式：例如将违规类别、经纬度、面积/长度、证据截图链接、责任人信息等作为模板槽位，并固化报告必须包含的公文小节（巡检概况、证据与事实、法规依据、整改要求、责任单位与时限、附件清单）。该策略能够显著降低大模型输出结构漂移，并便于在不同地区、不同业务口径下进行模板切换。"
    )
  )
  lines.push(
    para(
      "结合《毕业设计规划》中的设想，可将提示词角色定义为“水利监督专家”，并引入场景化约束，如“围绕检测到的[四乱]行为，位于[经纬度]，面积约[数值]平方米，结合《河湖管理条例》生成[字数]的整改建议”。当系统未来接入 RAG 法规检索能力时，模板可要求输出“条款编号 + 引用片段”，从而形成可审校的依据链。"
    )
  )

  lines.push(h3("5.4.7 RAG 法规检索、引用溯源与审校流程（可扩展设计）"))
  lines.push(
    para(
      "在当前版本中，系统主要通过工具调用保证“事实数据”可追溯；下一步可进一步引入面向法规与制度的知识增强：将法规条文、执法标准与典型案例整理成知识库，使用向量检索在生成阶段召回相关条款，并要求报告对关键结论提供引用。与此同时，系统可增加审校（Review）环节：包括数值一致性检查（点位数量、类别统计与正文一致）、敏感信息检查（个人电话/地址脱敏）以及措辞规范检查（公文用语与时限表达）。上述审校流程既可以由规则引擎实现，也可以由“第二轮审校 Agent”在严格模板约束下实现。"
    )
  )

  lines.push(h3("5.4.8 多模态差分分析、智能分发与对话式巡检助理（可扩展设计）"))
  lines.push(
    para(
      "为进一步提升系统创新性与工程工作量，后续可扩展三类 Agent 能力：其一，多模态 Agent 分析同一位置前后两期遥感影像，结合变化检测（差分/时序特征）判断违规行为是否扩大或已整改，实现“持续跟踪”的闭环；其二，智能分发 Agent 基于违规类别、置信度、面积/数量、历史复发情况等特征构建风险评分，并自动决定推送层级（村级河长/乡镇/县级）与处置优先级；其三，对话式巡检助理在 Web 端提供自然语言查询入口，支持按辖区、时间范围与违规类型自动查库并生成可视化统计摘要，从而将系统从“被动展示”升级为“可交互决策支持”。"
    )
  )
  lines.push(
    para(
      "上述扩展均可沿用当前“单 Agent + Tool 调用”的主干架构：对多模态差分可封装为工具（输入两期影像/ROI，输出变化指标）；对智能分发可封装为策略工具（输入特征向量，输出风险等级与推送建议）；对对话式查询可封装为数据库聚合查询工具（输入自然语言解析后的结构化条件，输出统计结果与图表数据）。这种“能力工具化”设计能够最大化复用既有 ReAct 执行框架与 MCP 扩展机制。"
    )
  )

  lines.push(h3("5.4.9 多 Agent 协作式报告生产线（可扩展设计）"))
  lines.push(
    para(
      "在政务巡检材料生产中，报告往往不仅是“生成一段文本”，而是“事实汇总—合规引用—风险研判—格式定稿—审校发布”的多阶段流程。基于本系统既有的 Tool/MCP 能力抽象，后续可在不改变底层数据模型的前提下扩展为多 Agent 协作流水线：由编排者（Supervisor）分配任务，各角色 Agent 只访问其必要工具集合，并将中间产物写入共享的结构化黑板（例如以 JSON 形式存储在数据库或报告元数据中），最后由发布 Agent 汇总生成可交付版本。"
    )
  )
  lines.push(
    para(
      "角色划分可以与业务模块一一对应：感知总结 Agent 负责汇总检测结果（类别、数量、Top 点位）；空间推理 Agent 负责责任人匹配解释与边界说明；法规与制度 Agent 负责检索相关条款并输出“条款编号—引用片段—适用条件”；风险分级/分发 Agent 负责基于规模、类型与历史复发计算处置优先级并给出推送建议；公文写作 Agent 负责将结构化事实填入固定模板；审校 Agent 负责一致性检查（数值/引用/附件）、敏感信息脱敏与措辞规范校验。通过这种分工，系统能够把“生成”变为“可审校的生产线”，并降低单一 Agent 一步到位导致的不可控风险。"
    )
  )
  lines.push(
    para(
      "多 Agent 协作的关键工程点包括：统一事实源（所有统计数字必须来自工具返回的 JSON 或数据库聚合结果）、共享黑板（中间产物结构化存储，避免口头传递造成漂移）、权限与成本控制（不同 Agent 绑定不同工具白名单与并发度）、以及冲突裁决策略（对责任归属与风险等级采用二次核验或投票机制）。这些设计可以作为后续系统实现的迭代路线，在论文层面先完成方法论论证与方案设计，再逐步落地到工程实现。"
    )
  )

  lines.push(h2("5.5 MCP 工具扩展机制的实现"))
  lines.push(h3("5.5.1 JSON-RPC over stdio 的通信模型"))
  lines.push(
    para(
      "系统在 `mcp.py` 中实现 MCP 客户端，采用“子进程 + 标准输入输出”的通信方式，并以 JSON-RPC 2.0 作为消息格式。该模型具备语言无关与部署简单的优势：外部工具服务可以用任意语言实现，只要遵循 MCP 的 JSON-RPC 协议即可被发现与调用；同时子进程天然形成隔离边界，便于后续施加权限与资源限制。"
    )
  )
  lines.push(h3("5.5.2 请求-响应匹配与并发写入控制"))
  lines.push(
    para(
      "`McpServerClient` 通过 `_pending` 字典维护请求 id 对应的 Future，并在 `_reader_loop` 中按行读取 stdout JSON 消息后按 id 回填结果。为避免并发写入造成消息交叉，系统使用 `_write_lock` 保证每次写入为原子操作，并要求单条 MCP 消息不包含换行（若检测到换行直接抛出协议异常）。"
    )
  )
  lines.push(h3("5.5.3 工具发现与 Tool 封装"))
  lines.push(
    para(
      "MCP 工具列表通过 `tools/list` 获取，接口可能分页，因此 `list_tools` 会处理 nextCursor 直到获取全部工具。`McpManager.to_agent_tools` 将工具定义转换为 Agent 可调用的 `Tool`，并使用 `server_name.tool_name` 作为全限定名避免重名冲突。工具调用结果优先返回 structuredContent 的 JSON；若为 content blocks，则提取文本拼接为 Observation；若 isError 为真则返回带前缀的错误标识，便于 Agent 在推理中识别工具异常。"
    )
  )
  lines.push(h3("5.5.4 MCP 的动态重载机制"))
  lines.push(
    para(
      "系统在更新配置时使用 `app.state.mcp_lock` 作为互斥锁，先关闭旧的 McpManager 再启动新的 McpManager，并缓存工具列表。该机制允许在不重启主服务的情况下热更新工具能力，满足后续迭代引入新工具（如 GIS 叠加分析、法规条文检索）的需求。"
    )
  )

  lines.push(h2("5.6 沙箱环境下的在线编辑与 PDF 导出"))
  lines.push(h3("5.6.1 沙箱目录隔离与默认入口"))
  lines.push(
    para(
      "系统在 `sandbox.py` 中为每个任务建立独立沙箱目录 `storage_root/sandboxes/task_{task_id}`，并划分 `src`（源文件）与 `build`（构建产物）目录。`ensure_sandbox` 在首次访问时创建目录并生成默认 `src/report.md`，作为在线编辑器的默认入口文件。"
    )
  )
  lines.push(h3("5.6.2 路径安全校验与最小读写集合"))
  lines.push(
    para(
      "沙箱模块通过 `_safe_rel_path` 与 `resolve_in` 实现严格的路径安全校验：禁止空路径、禁止包含 `..` 的路径穿越、禁止包含 `:` 等异常字符；并在 resolve 后检查目标路径必须位于沙箱根目录之下，否则抛出 `SandboxPathError`。在 API 层面，读取仅允许 `src/` 下文件，写入仅允许 `src/*.md` 文件，从而将可读写集合限定在最小范围内，降低越权访问风险。"
    )
  )
  lines.push(h3("5.6.3 Markdown 渲染与 HTML 构建"))
  lines.push(
    para(
      "系统使用 `markdown` 库将 Markdown 转换为 HTML，并启用 tables、fenced_code 等扩展以支持表格与代码块。渲染时注入基础 CSS 保证预览可读性，并通过 `<base href>` 指定静态资源基路径，确保截图等资源可正确加载。渲染后的 HTML 写入 `build/` 目录，前端可直接通过静态资源路径访问预览页面。"
    )
  )
  lines.push(h3("5.6.4 Playwright 导出 PDF 与异常提示"))
  lines.push(
    para(
      "系统通过 Playwright 启动无头 Chromium，访问渲染后的 HTML 页面并调用 `page.pdf()` 输出 A4 PDF，同时开启 print_background 并设置页边距，以确保导出效果与预览一致。考虑到首次运行可能缺少浏览器内核，系统在异常信息中提示执行 `playwright install chromium`，体现了对部署与运维场景的工程化考虑。"
    )
  )

  lines.push(h2("5.7 配置管理与可观测性"))
  lines.push(h3("5.7.1 配置项分层与运行期更新"))
  lines.push(
    para(
      "系统的关键配置包括：LLM 的 base_url 与 model、MCP servers 配置、存储目录与静态挂载路径、以及与导出相关的运行时依赖等。工程实现中将配置抽象为 Settings，并支持在运行期更新后触发 MCP 重载，使工具能力无需重启即可生效。该设计提升了试运行阶段的迭代效率，并降低了因频繁重启导致的服务不可用窗口。"
    )
  )
  lines.push(h3("5.7.2 可观测性：任务状态、错误信息与可追溯日志"))
  lines.push(
    para(
      "系统采用“任务表状态 + detail 字段 + 静态文件路径”作为轻量级可观测性体系：后台任务执行结果会写入 task.status 与 task.detail，报告生成会写入报告文件并记录 report_url。相较于仅在日志中打印错误，状态字段能够被前端直接读取并展示，从而将排障信息前置到用户界面。对于更严格的生产环境，可进一步接入结构化日志与链路追踪，将关键操作（任务创建、MCP 重载、报告导出）记录为审计事件。"
    )
  )
  lines.push(h3("5.7.3 并发与资源控制"))
  lines.push(
    para(
      "在资源控制方面，系统通过“异步 I/O + 后台调度 + 受控循环”的组合限制最坏情况：Agent 的 ReAct 循环限制最大步数，避免外部 LLM 造成不可控的长尾；MCP 请求通过锁与 pending 机制保证并发安全；PDF 导出属于重资源任务，工程上建议在任务队列中执行并限制并发度，以防止浏览器实例过多造成内存压力。"
    )
  )

  lines.push(h2("5.8 安全与合规策略"))
  lines.push(h3("5.8.1 最小权限原则与边界划分"))
  lines.push(
    para(
      "系统将高风险能力（文件读写、外部工具调用）限制在可控边界内：沙箱读写仅允许 `src/` 下 Markdown 文件；静态资源仅暴露存储根目录下的业务产物；MCP 工具以子进程方式隔离，并可在未来对不同工具服务施加差异化权限。通过边界划分与最小权限原则，可降低误配置与恶意输入导致的安全风险。"
    )
  )
  lines.push(h3("5.8.2 外部生成内容的风险控制"))
  lines.push(
    para(
      "在政务材料场景中，生成内容的准确性与合规性至关重要。系统通过工具调用提供结构化事实约束，并通过温度参数与最大步数限制降低输出漂移；当 LLM 不可用或输出异常时，系统采用模板化降级，确保输出结构稳定。工程实践中可进一步引入“引用溯源”机制：要求报告中的统计数字与关键点位必须来自工具返回的 JSON，并在附录或日志中保留生成过程的关键 Observation，以便复核与审计。"
    )
  )
  lines.push(h3("5.8.3 数据与材料的生命周期管理"))
  lines.push(
    para(
      "系统生成的检测证据、报告草稿与最终 PDF 具有明确的材料属性，需要遵循可归档、可清理的生命周期管理策略。工程上可按任务批次建立目录并定期归档压缩；对沙箱 build 产物可随时重建并定期清理；对数据库可进行定期备份与一致性校验。通过生命周期管理，可在保障可追溯的前提下降低长期运行的存储压力。"
    )
  )

  lines.push(h2("5.9 本章小结"))
  lines.push(
    para(
      "本章围绕系统关键功能的工程实现进行了阐述：通过 FastAPI 生命周期与调度器实现异步任务管理；通过射线法与多级回退实现空间责任匹配；通过 ReAct 循环与模板降级实现报告生成的可控性；通过 MCP 将外部工具能力标准化接入；通过沙箱与 Playwright 实现安全可控的在线编辑与 PDF 导出。上述实现共同构成了从“算法识别”到“材料输出”的闭环落地能力。"
    )
  )

  return lines
}

module.exports = { chapter5 }

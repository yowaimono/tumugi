const { h1, h2, para } = require("../lib/format.cjs")

function chapterEnding() {
  const lines = []

  lines.push(h1("结语"))
  lines.push(
    para(
      "本文围绕水利监管与遥感巡检的业务需求，设计并实现了一个包含影像处理、违规点位检测、空间责任匹配与智能报告生成的闭环系统。系统以 FastAPI + Vue3 为工程底座，以 YOLOv8 作为感知引擎，并引入 ReAct + MCP 的 Agent 架构实现公文风报告自动生成。该方案在提高巡检效率、降低人工成本、提升执法材料规范性方面具有现实意义。"
    )
  )
  lines.push(h2("（一）主要研究成果与创新点"))
  lines.push(
    para(
      "围绕“遥感影像巡检—执法闭环输出”的总体目标，本文的主要成果与相对创新点体现在以下方面：其一，构建了面向水利监管业务的任务化处理链路，将影像推理、空间关联、报告生成与材料导出统一纳入可追溯的任务模型；其二，提出并落地了“空间围栏 polygon 优先、bbox 回退”的多级责任匹配策略，在数据建设不完善的情况下仍能保证系统可用；其三，在报告生成环节引入 ReAct 受控推理框架，并通过工具调用（Tool）将结构化事实约束注入生成过程，提高报告的可解释性与一致性；其四，引入 MCP 协议实现外部工具能力标准化接入，为后续扩展法规检索、GIS 叠加分析等能力提供了统一接口。"
    )
  )
  lines.push(h2("（二）不足与改进方向"))
  lines.push(
    para(
      "受限于数据规模、算力与时间，系统仍存在若干不足：第一，遥感目标检测模型的泛化能力仍依赖更大规模的多时相、多传感器训练数据与更严格的标注规范；第二，当前空间关联主要面向点与多边形的包含关系，尚未充分考虑河道缓冲区、线状目标与多层级行政区划叠加等复杂 GIS 场景；第三，Agent 生成的报告虽具备可控降级与事实工具约束，但在政务材料中仍需要更强的模板约束、引用溯源与审校流程，以避免措辞不规范或表述歧义。"
    )
  )
  lines.push(
    para(
      "未来工作可从以下方向继续推进：其一，完善多源数据融合（雨情、水位、视频巡检、无人机航拍）与变化检测，实现从“单次发现”到“持续跟踪”的风险管理；其二，引入任务队列与独立推理服务，将计算密集型推理与 Web 服务解耦，提高并发吞吐；其三，引入报告审校与合规模块，例如通过规则引擎检查数值一致性、通过引用机制绑定证据文件与坐标、通过模板系统锁定公文结构；其四，完善安全与审计能力，形成面向政务生产环境的可运维、可审计的工程体系。"
    )
  )
  lines.push(
    para(
      "围绕 Agent 的深化方向，未来可将“单次生成报告”升级为“多阶段智能决策”：一方面，引入多模态差分分析，对同一位置的前后两期遥感影像进行变化检测与趋势判断，形成“新增/扩大/已整改”的结论，并将该结论作为报告的重要依据；另一方面，引入智能分发策略，根据违规类型、规模、置信度与历史复发情况计算风险等级，自动确定处置优先级与推送对象；同时在前端增加对话式巡检助理入口，支持河湖长以自然语言查询辖区内近期违规情况、整改进度与统计汇总，从而提升系统交互性与决策支持能力。"
    )
  )
  lines.push(
    para(
      "此外，政务材料对“有依据、可复核”要求更高，后续可引入面向法规与制度的 RAG 机制：将法规条款与制度文件构建为知识库，在生成阶段检索相关条款并要求报告给出条款编号与引用片段；并建立审校流程，对数值一致性、引用完整性与措辞规范性进行自动检查，形成“生成—审校—发布”的工程闭环。"
    )
  )

  lines.push(h1("参考文献"))
  lines.push(para("1. Redmon J, Divvala S, Girshick R, et al. You Only Look Once: Unified, Real-Time Object Detection[C]. CVPR, 2016."))
  lines.push(para("2. Bochkovskiy A, Wang C Y, Liao H Y M. YOLOv4: Optimal Speed and Accuracy of Object Detection[OL]. arXiv:2004.10934, 2020."))
  lines.push(para("3. Ultralytics. Ultralytics YOLOv8 Documentation[OL]. https://docs.ultralytics.com/"))
  lines.push(para("4. Tiangolo S. FastAPI: A High Performance Web Framework for Building APIs with Python[OL]. https://fastapi.tiangolo.com/"))
  lines.push(para("5. Pydantic Team. Pydantic: Data Validation Using Python Type Hints[OL]. https://docs.pydantic.dev/"))
  lines.push(para("6. SQLAlchemy Authors. SQLAlchemy: The Python SQL Toolkit and Object Relational Mapper[OL]. https://www.sqlalchemy.org/"))
  lines.push(para("7. APScheduler Contributors. APScheduler Documentation[OL]. https://apscheduler.readthedocs.io/"))
  lines.push(para("8. Vaswani A, Shazeer N, Parmar N, et al. Attention is All You Need[C]. NeurIPS, 2017."))
  lines.push(para("9. OpenAI. GPT-4 Technical Report[OL]. arXiv:2303.08774, 2023."))
  lines.push(para("10. Yao S, Zhao J, Yu D, et al. ReAct: Synergizing Reasoning and Acting in Language Models[C]. ICLR, 2023."))
  lines.push(para("11. Wei J, Wang X, Schuurmans D, et al. Chain-of-Thought Prompting Elicits Reasoning in Large Language Models[C]. NeurIPS, 2022."))
  lines.push(para("12. Lewis P, Perez E, Piktus A, et al. Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks[C]. NeurIPS, 2020."))
  lines.push(para("13. RFC 7159. The JavaScript Object Notation (JSON) Data Interchange Format[S]. IETF, 2014."))
  lines.push(para("14. JSON-RPC 2.0 Specification[OL]. https://www.jsonrpc.org/specification"))
  lines.push(para("15. Model Context Protocol (MCP) Specification and SDK[OL]. https://modelcontextprotocol.io/"))
  lines.push(para("16. GDAL/OGR Contributors. GDAL — Geospatial Data Abstraction Library[OL]. https://gdal.org/"))
  lines.push(para("17. QGIS Development Team. QGIS Geographic Information System[OL]. https://qgis.org/"))
  lines.push(para("18. OGC. GeoJSON Format Specification[S]. Open Geospatial Consortium, 2016."))
  lines.push(para("19. W3C. Cascading Style Sheets Level 2 Revision 1 (CSS 2.1) Specification[S]. 2011."))
  lines.push(para("20. Microsoft. OpenXML File Formats and WordprocessingML Reference[OL]. https://learn.microsoft.com/"))
  lines.push(para("21. John MacFarlane. Pandoc User’s Guide[OL]. https://pandoc.org/MANUAL.html"))
  lines.push(para("22. Playwright Contributors. Playwright Documentation[OL]. https://playwright.dev/"))
  lines.push(para("23. Rossum G V, Drake F L. The Python Language Reference Manual[M]. Python Software Foundation, 2024."))
  lines.push(para("24. ESRI. GIS Fundamentals: Coordinate Systems and Map Projections[M]. ESRI Press, 2018."))
  lines.push(para("25. 朱庆, 李德仁. 遥感原理与应用[M]. 北京: 科学出版社, 2019."))

  lines.push(para("26. Lin T Y, Maire M, Belongie S, et al. Microsoft COCO: Common Objects in Context[C]. ECCV, 2014."))
  lines.push(para("27. He K, Zhang X, Ren S, et al. Deep Residual Learning for Image Recognition[C]. CVPR, 2016."))
  lines.push(para("28. Howard A G, Zhu M, Chen B, et al. MobileNets: Efficient Convolutional Neural Networks for Mobile Vision Applications[OL]. arXiv:1704.04861, 2017."))
  lines.push(para("29. Ren S, He K, Girshick R, et al. Faster R-CNN: Towards Real-Time Object Detection with Region Proposal Networks[C]. NeurIPS, 2015."))
  lines.push(para("30. Lin T Y, Goyal P, Girshick R, et al. Focal Loss for Dense Object Detection[C]. ICCV, 2017."))
  lines.push(para("31. Everingham M, Van Gool L, Williams C K I, et al. The Pascal Visual Object Classes (VOC) Challenge[J]. IJCV, 2010."))
  lines.push(para("32. Long J, Shelhamer E, Darrell T. Fully Convolutional Networks for Semantic Segmentation[C]. CVPR, 2015."))
  lines.push(para("33. Zhang Y, Li Y, Zhang Y, et al. Deep Learning for Remote Sensing Data: A Technical Tutorial on the State of the Art[J]. IEEE GRSM, 2016."))
  lines.push(para("34. Ma L, Liu Y, Zhang X, et al. Deep learning in remote sensing applications: A meta-analysis and review[J]. ISPRS Journal, 2019."))
  lines.push(para("35. OGC. Web Map Service (WMS) Implementation Standard[S]. Open Geospatial Consortium, 2006."))
  lines.push(para("36. OGC. Web Feature Service (WFS) Implementation Standard[S]. Open Geospatial Consortium, 2010."))
  lines.push(para("37. PostGIS Project. PostGIS Manual[OL]. https://postgis.net/documentation/"))
  lines.push(para("38. ISO/IEC 27001. Information security management systems — Requirements[S]. 2013."))
  lines.push(para("39. OWASP Foundation. OWASP Top 10: Web Application Security Risks[OL]. https://owasp.org/www-project-top-ten/"))
  lines.push(para("40. Fielding R T. Architectural Styles and the Design of Network-based Software Architectures[D]. University of California, Irvine, 2000."))
  lines.push(para("41. RFC 7231. Hypertext Transfer Protocol (HTTP/1.1): Semantics and Content[S]. IETF, 2014."))
  lines.push(para("42. RFC 6455. The WebSocket Protocol[S]. IETF, 2011."))
  lines.push(para("43. Fowler M. Patterns of Enterprise Application Architecture[M]. Addison-Wesley, 2002."))
  lines.push(para("44. Gamma E, Helm R, Johnson R, Vlissides J. Design Patterns: Elements of Reusable Object-Oriented Software[M]. Addison-Wesley, 1994."))
  lines.push(para("45. IEEE. IEEE Standard for Software Test Documentation (IEEE 829)[S]. IEEE, 2008."))

  lines.push(para("46. Schick T, Dwivedi-Yu J, Schutze H, et al. Toolformer: Language Models Can Teach Themselves to Use Tools[OL]. arXiv:2302.04761, 2023."))
  lines.push(para("47. Karpas E, Treviso M, Raileanu R, et al. MRKL Systems: A Modular, Neuro-Symbolic Architecture that Combines Large Language Models, External Knowledge Sources and Discrete Reasoning[OL]. arXiv:2205.00445, 2022."))
  lines.push(para("48. Yao S, Yu D, Zhao J, et al. Tree of Thoughts: Deliberate Problem Solving with Large Language Models[OL]. arXiv:2305.10601, 2023."))
  lines.push(para("49. Shinn N, Labash B, Gopinath A, et al. Reflexion: Language Agents with Verbal Reinforcement Learning[OL]. arXiv:2303.11366, 2023."))
  lines.push(para("50. Madaan A, Tandon N, Gupta P, et al. Self-Refine: Iterative Refinement with Self-Feedback[OL]. arXiv:2303.17651, 2023."))
  lines.push(para("51. Wang X, Zhou J, et al. Plan-and-Solve Prompting: Improving Zero-Shot Chain-of-Thought Reasoning by Large Language Models[OL]. arXiv:2305.04091, 2023."))
  lines.push(para("52. Xu B, Zhang Z, et al. ReWOO: Decoupling Reasoning from Observations for Efficient Tool Use[OL]. arXiv:2305.18323, 2023."))
  lines.push(para("53. OpenAI. Function Calling and Structured Outputs in Chat Completions[OL]. https://platform.openai.com/docs/"))
  lines.push(para("54. LangChain Contributors. LangChain Documentation: Building Applications with LLMs through Composability[OL]. https://python.langchain.com/"))
  lines.push(para("55. LlamaIndex Contributors. LlamaIndex Documentation: Data Framework for LLM Applications[OL]. https://docs.llamaindex.ai/"))

  lines.push(para("56. Wu Q, Bansal G, Zhang J, et al. AutoGen: Enabling Next-Gen LLM Applications via Multi-Agent Conversation[OL]. arXiv:2308.08155, 2023."))
  lines.push(para("57. Li G, Hammoud H, Itani H, et al. CAMEL: Communicative Agents for ‘Mind’ Exploration of Large Language Model Society[OL]. arXiv:2303.17760, 2023."))
  lines.push(para("58. Shen Y, Song K, Tan X, et al. HuggingGPT: Solving AI Tasks with ChatGPT and its Friends in HuggingFace[OL]. arXiv:2303.17580, 2023."))
  lines.push(para("59. Hong S, Zheng X, Chen J, et al. MetaGPT: Meta Programming for Multi-Agent Collaborative Framework[OL]. arXiv:2308.00352, 2023."))
  lines.push(para("60. Park J S, O’Brien J C, Cai C J, et al. Generative Agents: Interactive Simulacra of Human Behavior[C]. CHI, 2023."))
  lines.push(para("61. Qian C, Wang X, Yang J, et al. ChatDev: Communicative Agents for Software Development[OL]. arXiv:2307.07924, 2023."))
  lines.push(para("62. Wang L, Ma C, Feng X, et al. A Survey on Large Language Model based Autonomous Agents[OL]. arXiv:2308.11432, 2023."))

  lines.push(h1("致谢"))
  lines.push(
    para(
      "在江西水利电力大学数据科学与大数据技术专业（2022级）的学习生活即将画上句号之际，我谨向在毕业设计与论文撰写过程中给予我帮助与支持的老师、同学和家人致以诚挚的感谢。本论文与系统的完成离不开多方的指导与协作。首先，衷心感谢指导教师在选题方向、需求梳理、方案设计、关键技术路线确定与论文撰写规范方面给予的悉心指导，使我能够在工程实现与学术表达之间建立清晰的论证逻辑，并在多次讨论与修改中不断完善系统细节与写作质量。其次，感谢学院领导与各位任课教师在四年课程教学与实践训练中的培养，使我在统计学习、数据库与大数据工程、Web 开发、遥感与人工智能等知识体系上形成了较为完整的专业基础，为本项目的技术选型与实现提供了坚实支撑。再次，感谢同学与项目伙伴在需求讨论、前后端联调、数据准备与测试验证等环节提供的帮助与建议，使系统能够在限定周期内完成迭代并达到可交付水平。最后，感谢家人长期以来对我学习与生活的理解与支持；同时感谢开源社区贡献者与相关项目作者（FastAPI、SQLAlchemy、Ultralytics、Playwright、Pandoc 等），正是这些高质量的框架、工具与文档生态为本项目的落地提供了重要保障。"
    )
  )

  lines.push(h1("附录"))
  lines.push(h2("附录 A 主要 API 接口摘要"))
  lines.push(
    para(
      "为便于复现与验收，本文将核心 API 按业务模块整理如下：任务模块（任务创建、状态查询、列表分页）、检测结果模块（按任务查询、统计汇总）、管理员模块（辖区配置、人员信息）、报告模块（/agent-report 生成、静态下载）、沙箱模块（初始化、文件读写、渲染预览、导出 PDF）以及系统设置模块（配置更新、MCP 重载）。这些接口共同支撑了从巡检到执法材料输出的闭环流程。"
    )
  )
  lines.push(h2("附录 B 数据库核心表设计摘要"))
  lines.push(
    para(
      "数据库采用 SQLite 并通过 SQLAlchemy ORM 管理。核心实体包括：Task（记录任务类型、状态与处理详情）、DetectionResult（记录违规类别、坐标、置信度与证据文件路径，并关联责任人 administrator_id）、Administrator（记录责任人信息与辖区范围 polygon_json/bbox）、Report（记录报告文件路径与生成状态）。通过外键关联与任务 id 贯穿字段，系统实现了结果可追溯与材料可审计。"
    )
  )
  lines.push(h2("附录 C 关键算法伪代码"))
  lines.push(
    para(
      "（1）点在多边形内判定（射线法）：遍历多边形边，判断射线与边是否相交，累计交点数，奇数则在内；（2）责任人匹配：若 polygon_json 存在则优先射线法，否则回退 bbox 范围判断；（3）ReAct 循环：反复调用 LLM，解析 Action 与 Action Input，执行工具并将 Observation 回填，直至得到 Final。以上算法在工程实现中进一步加入了容错解析、数值稳定性处理与最大步数限制，以确保生产可用。"
    )
  )
  lines.push(h2("附录 D 配置与部署要点"))
  lines.push(
    para(
      "系统运行的关键配置包括：LLM 的 base_url 与 model（未配置时自动降级）、MCP servers 配置（JSON 格式，支持运行期重载）、存储根目录与静态挂载路径、Playwright 浏览器内核安装（如缺失需执行 chromium 安装）。在政务环境部署时还应关注网络访问控制、日志留存与定期归档清理策略，以满足合规与运维要求。"
    )
  )

  return lines
}

module.exports = { chapterEnding }

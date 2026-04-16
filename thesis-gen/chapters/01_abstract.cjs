const { h1, bold, para } = require("../lib/format.cjs")

function chapterAbstract() {
  const lines = []

  lines.push(h1("摘 要"))
  lines.push(
    para(
      "随着河湖长制和智慧水利建设的持续推进，基层河湖“四乱”问题监管逐步由人工巡查向数字化、智能化方式转变。然而，传统监管模式仍存在巡检范围有限、问题发现滞后、责任认定依赖人工以及报告编制效率偏低等不足，难以满足常态化、闭环化治理需求。针对上述问题，本文以河湖“四乱”监管场景为研究对象，围绕遥感监测、责任匹配与智能报告生成开展系统研究。"
    )
  )
  lines.push(
    para(
      "本文首先分析了智慧水利监管业务中“问题发现—责任落实—材料输出”的关键流程，构建了面向管理员端、河湖长移动端和后端服务协同运行的总体架构。在问题发现环节，采用滑窗切片与 YOLOv8 目标检测相结合的方法，对大幅面遥感影像中的疑似“四乱”目标进行识别，并依据影像仿射变换参数完成地理坐标还原；在责任落实环节，基于点位与辖区边界之间的空间关系，设计了包含 BBox 预筛和射线法判定的责任匹配机制；在材料输出环节，构建了结构化事实约束的智能报告生成流程，通过 Agent 工具调用实现任务信息汇聚、责任信息关联和报告初稿生成。"
    )
  )
  lines.push(
    para(
      "在此基础上，本文完成了系统原型实现，并对管理员端监管、移动巡河反馈、责任匹配、材料管理与运行保障等功能进行了设计与落地。测试结果表明，所实现系统能够较好支撑遥感线索生成、责任主体匹配和巡检报告输出等核心环节，在典型业务场景下形成从问题发现到结果交付的闭环处理流程；当外部智能能力不可用时，系统仍可通过模板化方式维持基本报告输出，具有一定的稳定性与实用性。"
    )
  )
  lines.push(
    para(
      "研究结果表明，将遥感影像识别、空间责任匹配与结构化事实约束生成机制进行一体化设计，能够有效提升基层智慧水利监管中的信息组织效率和材料生成效率。本文工作为河湖“四乱”问题的智能监管提供了可实现的技术路径，也为 AI Agent 在政务监管类场景中的应用研究提供了参考。"
    )
  )
  lines.push("")
  lines.push(para(bold("关键词") + "：河湖“四乱”; 遥感监测; 责任匹配; 智能报告生成; AI Agent"))

  lines.push("")
  lines.push(h1("Abstract"))
  lines.push(
    para(
      "With the continuous advancement of the river-chief system and smart water conservancy governance, the supervision of river and lake \"Four Disorders\" is gradually shifting from manual inspection to digital and intelligent approaches. However, traditional supervision still suffers from limited inspection coverage, delayed problem discovery, labor-intensive responsibility identification, and low report preparation efficiency. To address these issues, this paper takes the supervision of river and lake \"Four Disorders\" as the research scenario and studies remote sensing monitoring, responsibility matching, and intelligent report generation in an integrated manner."
    )
  )
  lines.push(
    para(
      "This paper first analyzes the key supervision workflow of problem discovery, responsibility assignment, and material output, and then constructs an overall architecture with collaboration among the administrator side, the river-chief mobile side, and backend services. In the problem discovery stage, a remote sensing clue generation pipeline based on sliding-window tiling and YOLOv8 object detection is designed, and affine transformation parameters are used to restore geographic coordinates. In the responsibility assignment stage, a spatial matching mechanism combining bounding-box pre-filtering and ray-casting point-in-polygon judgment is proposed. In the report generation stage, a structured-fact-constrained workflow is designed, where an Agent aggregates task facts, responsibility information, and feedback records to generate report drafts."
    )
  )
  lines.push(
    para(
      "Based on these designs, a system prototype is implemented and its major functions, including administrator-side supervision, mobile inspection feedback, responsibility matching, material management, and runtime safeguards, are completed. Test results show that the proposed system can effectively support remote sensing clue extraction, responsibility assignment, and inspection report generation, forming a closed-loop workflow from problem discovery to result delivery in typical supervision scenarios. When external intelligent services are unavailable, the system can still maintain basic report output through template-based fallback, demonstrating practical stability."
    )
  )
  lines.push(
    para(
      "The results indicate that the integrated design of remote sensing recognition, spatial responsibility matching, and structured-fact-constrained generation can improve information organization efficiency and material production efficiency in grassroots smart water conservancy supervision. This work provides a feasible technical path for intelligent supervision of river and lake \"Four Disorders\" and offers a reference for applying AI Agents in government supervision scenarios."
    )
  )
  lines.push("")
  lines.push(para(bold("Key Words") + ": River and Lake \"Four Disorders\"; Remote Sensing Monitoring; Responsibility Matching; Intelligent Report Generation; AI Agent"))

  return lines
}

module.exports = { chapterAbstract }

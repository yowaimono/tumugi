const { h1, bold, para } = require("../lib/format.cjs")

function chapterAbstract() {
  const lines = []

  lines.push(h1("摘 要"))
  lines.push(
    para(
      "随着全球气候变化的加剧和人类活动的频繁，水资源管理和河湖保护面临着前所未有的压力。传统的人工巡检模式在面对大面积、高频次的监控需求时，存在覆盖面窄、时效性差、人力成本高以及执法闭环断裂等瓶颈问题。本文针对这一现状，围绕河湖“四乱”监管场景，设计并实现了一套融合遥感影像识别、空间信息分析与大语言模型推理的多模态智能监管系统。"
    )
  )
  lines.push(
    para(
      "在感知层面，系统构建了针对大幅面 TIF 遥感影像的高效处理流水线。通过自适应滑窗切割算法与带重叠区域（Overlap）的预处理策略，解决了超大像素影像无法直接输入神经网络的问题。检测核心采用了改进的 YOLOv8 算法，利用多尺度特征融合与解耦检测头技术，实现了对遥感影像中疑似“四乱”违规点位的高精度识别，并结合影像仿射变换参数实现了像素坐标到 WGS84 经纬度的还原。"
    )
  )
  lines.push(
    para(
      "在分析层面，系统引入了 AI Agent 层，采用 ReAct（Reasoning and Acting）思维链推理框架与 MCP（Model Context Protocol）标准工具接口协议。Agent 能够自主决策并调用后端的数据库查询、地理信息匹配及报告渲染等工具；通过射线法空间关联算法，系统实现了检测结果与行政责任区多边形的自动匹配，从而精准指派执法责任。"
    )
  )
  lines.push(
    para(
      "在展示与管理层面，系统基于 FastAPI 异步框架与 Vue 3 前端技术栈，提供任务调度大屏、3D 可视化地图以及在线沙箱编辑器。实验结果表明，该系统在保证检测精度的同时，将单次巡检任务的闭环响应时间显著缩短，为实现水利监管的数字化、智能化提供了可落地的工程方案。"
    )
  )
  lines.push("")
  lines.push(para(bold("关键词") + "：多模态技术; 河湖“四乱”; 遥感监测; 智能报告生成; YOLOv8; AI Agent; MCP"))

  lines.push("")
  lines.push(bold("Abstract"))
  lines.push("")
  lines.push(
    para(
      "With the intensification of global climate change and frequent human activities, water resources management and river and lake protection are facing unprecedented pressure. Traditional manual inspection models suffer from narrow coverage, poor timeliness, high labor costs, and broken enforcement closed-loops. To address these issues, this paper designs and implements a multimodal intelligent supervision system for river and lake \"Four Disorders\" governance by integrating remote sensing recognition, spatial information analysis, and Large Language Model (LLM) reasoning."
    )
  )
  lines.push(
    para(
      "At the perception level, the system builds an efficient processing pipeline for large-format GeoTIFF images, combining adaptive sliding-window tiling and overlap strategies. An improved YOLOv8 detector with multi-scale feature fusion and decoupled heads is employed for high-precision detection, while affine transformation parameters are used to map pixel coordinates back to WGS84 latitude and longitude."
    )
  )
  lines.push(
    para(
      "At the analysis level, an AI Agent is introduced with the ReAct reasoning loop and the Model Context Protocol (MCP) for standardized tool calling. The Agent can call database query, GIS matching, and document rendering tools, and assign violations to responsible administrators through a ray-casting point-in-polygon method."
    )
  )
  lines.push("")
  lines.push(para(bold("Key Words") + ": Multimodal Technology; River and Lake \"Four Disorders\"; Remote Sensing Monitoring; Intelligent Report Generation; YOLOv8; AI Agent; MCP"))

  return lines
}

module.exports = { chapterAbstract }

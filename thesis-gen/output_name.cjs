const THESIS_TITLE = "多模态技术赋能的河湖“四乱”遥感监测与智能报告生成系统"

function formatDatePart(date = new Date()) {
  const year = String(date.getFullYear())
  const month = String(date.getMonth() + 1).padStart(2, "0")
  const day = String(date.getDate()).padStart(2, "0")
  return `${year}${month}${day}`
}

function getFormalDocxBasename(date = new Date()) {
  return `${formatDatePart(date)}-2022102191-张燕海-${THESIS_TITLE}`
}

module.exports = {
  THESIS_TITLE,
  formatDatePart,
  getFormalDocxBasename,
}

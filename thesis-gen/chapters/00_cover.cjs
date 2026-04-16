const { underline, bold } = require("../lib/format.cjs")
const META = require("./meta.cjs")

function chapterCover() {
  const lines = []

  lines.push(META.school)
  lines.push("")
  lines.push(bold("毕 业 设 计 (论 文)"))
  lines.push("")
  lines.push(`${underline(META.college)} 系（院）`)
  lines.push(`${underline(META.major)}专业`)
  lines.push("")
  lines.push(`> 毕业设计（论文）题目 ${underline(META.titleZh)}`)
  lines.push("")
  lines.push(`学生姓名 ${underline(META.name)}`)
  lines.push("")
  lines.push(`班 级 ${underline(META.className)}`)
  lines.push("")
  lines.push(`学 号 ${underline(META.studentId)}`)
  lines.push("")
  lines.push(`指导教师 ${underline(META.advisors)}`)
  lines.push("")
  lines.push(`完成日期 ${META.finishDate}`)
  lines.push("")
  lines.push(bold(META.titleZh))
  lines.push("")
  lines.push(bold(META.titleEn))
  lines.push("")
  lines.push(`总计 毕业设计（论文） ${underline(META.totalPages)} 页`)
  lines.push("")
  lines.push(`表 格 ${underline(META.tableCount)} 个`)
  lines.push("")
  lines.push(`插 图 ${underline(META.figureCount)} 幅`)
  lines.push("")

  return lines
}

module.exports = { chapterCover }

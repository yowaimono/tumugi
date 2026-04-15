const fs = require("fs")
const path = require("path")

const { pandocToDocx } = require("./lib/pandoc.cjs")

const { chapterCover } = require("./chapters/00_cover.cjs")
const { chapterAbstract } = require("./chapters/01_abstract.cjs")
const { chapter1 } = require("./chapters/02_ch1_intro.cjs")
const { chapter2 } = require("./chapters/03_ch2_tech.cjs")
const { chapter3 } = require("./chapters/04_ch3_design.cjs")
const { chapter4 } = require("./chapters/05_ch4_data_algo.cjs")
const { chapter5 } = require("./chapters/06_ch5_impl.cjs")
const { chapter6 } = require("./chapters/07_ch6_test.cjs")
const { chapterEnding } = require("./chapters/08_ending.cjs")

function writeMd({ outPath }) {
  const lines = []

  lines.push(...chapterCover())
  lines.push(...chapterAbstract())
  lines.push(...chapter1())
  lines.push(...chapter2())
  lines.push(...chapter3())
  lines.push(...chapter4())
  lines.push(...chapter5())
  lines.push(...chapter6())
  lines.push(...chapterEnding())

  fs.mkdirSync(path.dirname(outPath), { recursive: true })
  fs.writeFileSync(outPath, lines.join("\n"), "utf-8")
}

function main() {
  const baseDir = __dirname
  const outDir = path.join(baseDir, "output")

  const mdPath = path.join(outDir, "tumugi-thesis.school.md")
  const outDocxPath = path.join(outDir, "tumugi-thesis.school.docx")
  const tmpDocxPath = path.join(outDir, "tumugi-thesis.school.tmp.docx")

  const referenceDocxPath = path.join(baseDir, "11、毕业论文.docx")
  if (!fs.existsSync(referenceDocxPath)) {
    throw new Error(`Reference docx not found: ${referenceDocxPath}`)
  }

  writeMd({ outPath: mdPath })

  try {
    fs.rmSync(tmpDocxPath, { force: true })
  } catch (_) { }

  pandocToDocx({ mdPath, referenceDocxPath, outDocxPath: tmpDocxPath })

  try {
    fs.rmSync(outDocxPath, { force: true })
  } catch (_) { }

  try {
    fs.renameSync(tmpDocxPath, outDocxPath)
  } catch (e) {
    process.stderr.write(
      `Cannot overwrite output docx (it may be opened/locked): ${outDocxPath}\n` +
      `Generated temp docx instead: ${tmpDocxPath}\n` +
      `Please close the docx and re-run.\n`
    )
    return
  }

  process.stdout.write(`Generated: ${outDocxPath}\n`)
}

main()

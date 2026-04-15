const { execSync } = require("child_process")

function pandocToDocx({ mdPath, referenceDocxPath, outDocxPath }) {
  const cmd = [
    "pandoc",
    `\"${mdPath}\"`,
    "--toc",
    "--toc-depth=3",
    "--metadata=\"toc-title=目 录\"",
    "-o",
    `\"${outDocxPath}\"`,
    "--reference-doc=\"" + referenceDocxPath + "\"",
  ].join(" ")

  execSync(cmd, { stdio: "inherit" })
}

module.exports = { pandocToDocx }

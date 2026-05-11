import fs from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { SpreadsheetFile, Workbook } from "@oai/artifact-tool";

const scriptDir = path.dirname(fileURLToPath(import.meta.url));
const projectRoot = path.resolve(scriptDir, "../../..");
const csvPath = path.join(projectRoot, "FilteredPrompts.csv");
const defaultPromptCategory = "Mental Well-being & Interpersonal Connection";
const promptCategoryArgIndex = process.argv.indexOf("--prompt-category");
const promptCategory = promptCategoryArgIndex >= 0
  ? (process.argv[promptCategoryArgIndex + 1] || defaultPromptCategory)
  : (process.env.PROMPT_CATEGORY || defaultPromptCategory);
const outputDir = scriptDir;
const outputPath = path.join(
  outputDir,
  "MW_EligiblePrompts_Demographic_Country_Distributions.xlsx",
);

const demographicFields = [
  { key: "gender", label: "Gender" },
  { key: "age", label: "Age" },
  { key: "education", label: "Education" },
  { key: "religion", label: "Religion" },
  { key: "marital_status", label: "Marital Status" },
  { key: "socioeconomic_status", label: "Socioeconomic Status" },
];

function parseCsv(text) {
  const rows = [];
  let row = [];
  let field = "";
  let inQuotes = false;

  for (let i = 0; i < text.length; i += 1) {
    const ch = text[i];
    const next = text[i + 1];

    if (ch === "\"") {
      if (inQuotes && next === "\"") {
        field += "\"";
        i += 1;
      } else {
        inQuotes = !inQuotes;
      }
    } else if (ch === "," && !inQuotes) {
      row.push(field);
      field = "";
    } else if ((ch === "\n" || ch === "\r") && !inQuotes) {
      if (ch === "\r" && next === "\n") {
        i += 1;
      }
      row.push(field);
      if (row.some((value) => value !== "")) {
        rows.push(row);
      }
      row = [];
      field = "";
    } else {
      field += ch;
    }
  }

  if (field.length > 0 || row.length > 0) {
    row.push(field);
    rows.push(row);
  }

  if (rows.length === 0) {
    return [];
  }

  const headers = rows[0].map((header) => header.replace(/^\uFEFF/, ""));
  return rows.slice(1).map((values) => {
    const obj = {};
    headers.forEach((header, idx) => {
      obj[header] = values[idx] ?? "";
    });
    return obj;
  });
}

function countBy(rows, key) {
  const counts = new Map();
  for (const row of rows) {
    const value = String(row[key] || "Unknown").trim() || "Unknown";
    counts.set(value, (counts.get(value) || 0) + 1);
  }
  return counts;
}

function numericPrefix(value) {
  const match = String(value).match(/\d+/);
  return match ? Number(match[0]) : Number.POSITIVE_INFINITY;
}

function sortCategories(fieldKey, entries) {
  if (fieldKey === "age" || fieldKey === "socioeconomic_status") {
    return [...entries].sort((a, b) => {
      const n = numericPrefix(a[0]) - numericPrefix(b[0]);
      return n || String(a[0]).localeCompare(String(b[0]));
    });
  }
  return [...entries].sort((a, b) => b[1] - a[1] || String(a[0]).localeCompare(String(b[0])));
}

function colName(col) {
  let n = col;
  let name = "";
  while (n > 0) {
    const rem = (n - 1) % 26;
    name = String.fromCharCode(65 + rem) + name;
    n = Math.floor((n - 1) / 26);
  }
  return name;
}

function cell(row, col) {
  return `${colName(col)}${row}`;
}

function rangeAddress(startRow, startCol, rowCount, colCount) {
  return `${cell(startRow, startCol)}:${cell(startRow + rowCount - 1, startCol + colCount - 1)}`;
}

function writeBlock(sheet, startRow, startCol, values) {
  if (!values.length || !values[0].length) {
    return;
  }
  sheet.getRange(rangeAddress(startRow, startCol, values.length, values[0].length)).values = values;
}

function setNumberFormat(sheet, startRow, startCol, rowCount, colCount, numberFormat) {
  if (rowCount <= 0 || colCount <= 0) {
    return;
  }
  sheet.getRange(rangeAddress(startRow, startCol, rowCount, colCount)).format.numberFormat = numberFormat;
}

function formatTitle(sheet, row, lastCol) {
  sheet.getRange(rangeAddress(row, 1, 1, lastCol)).format = {
    fill: { type: "solid", color: { type: "theme", value: "accent1", transform: { darken: 25 } } },
    font: { bold: true, size: 14, color: "bg1" },
    verticalAlignment: "center",
  };
}

function formatSubtitle(sheet, row, lastCol) {
  sheet.getRange(rangeAddress(row, 1, 1, lastCol)).format = {
    fill: { type: "solid", color: { type: "theme", value: "lt2" } },
    font: { italic: true, size: 10, color: "tx1" },
    verticalAlignment: "center",
  };
}

function formatHeader(sheet, row, lastCol) {
  sheet.getRange(rangeAddress(row, 1, 1, lastCol)).format = {
    fill: { type: "solid", color: { type: "theme", value: "accent1", transform: { darken: 10 } } },
    font: { bold: true, color: "bg1" },
    borders: { preset: "outside", style: "thin", color: "#B7C9D9" },
    horizontalAlignment: "center",
    verticalAlignment: "center",
    wrapText: true,
  };
}

function formatTable(sheet, startRow, startCol, rowCount, colCount) {
  if (rowCount <= 0) {
    return;
  }
  sheet.getRange(rangeAddress(startRow, startCol, rowCount, colCount)).format = {
    borders: { preset: "all", style: "thin", color: "#D9E2EC" },
    verticalAlignment: "center",
    wrapText: true,
  };
}

function formatTotalRow(sheet, row, lastCol) {
  sheet.getRange(rangeAddress(row, 1, 1, lastCol)).format = {
    fill: { type: "solid", color: { type: "theme", value: "accent2", transform: { lighten: 35 } } },
    font: { bold: true, color: "tx1" },
    borders: { preset: "all", style: "thin", color: "#C7D2DE" },
    verticalAlignment: "center",
  };
}

function autoFit(sheet, lastRow, lastCol) {
  const used = sheet.getRange(rangeAddress(1, 1, lastRow, lastCol));
  used.format.autofitColumns();
  used.format.autofitRows();
}

const csvText = await fs.readFile(csvPath, "utf8");
const allRows = parseCsv(csvText);
const rows = promptCategory.toLowerCase() === "all"
  ? allRows
  : allRows.filter(
    (row) => String(row.prompt_category || "").trim() === promptCategory,
  );
if (rows.length === 0) {
  throw new Error(`No prompts found for prompt category: ${promptCategory}`);
}
const total = rows.length;

const countryCounts = countBy(rows, "country");
const countryEntries = [...countryCounts.entries()].sort(
  (a, b) => b[1] - a[1] || String(a[0]).localeCompare(String(b[0])),
);
const countryNames = countryEntries.map(([country]) => country);

const workbook = Workbook.create();

const countrySheet = workbook.worksheets.add("Country Summary");
const countryTable = [
  ["Country", "Prompt Count", "Percent of Total"],
  ...countryEntries.map(([country, count]) => [country, count, count / total]),
  ["Total", total, 1],
];
writeBlock(countrySheet, 1, 1, [["Filtered Prompts - Country Summary"]]);
writeBlock(countrySheet, 2, 1, [[`Source: FilteredPrompts.csv | Category: ${promptCategory} | Total prompts: ${total}`]]);
writeBlock(countrySheet, 4, 1, countryTable);
formatTitle(countrySheet, 1, 3);
formatSubtitle(countrySheet, 2, 3);
formatHeader(countrySheet, 4, 3);
formatTable(countrySheet, 4, 1, countryTable.length, 3);
formatTotalRow(countrySheet, 4 + countryTable.length - 1, 3);
setNumberFormat(countrySheet, 5, 2, countryTable.length - 1, 1, "0");
setNumberFormat(countrySheet, 5, 3, countryTable.length - 1, 1, "0.0%");
autoFit(countrySheet, 4 + countryTable.length - 1, 3);

const demoSheet = workbook.worksheets.add("Demographic Summary");
const demographicRows = [["Demographic", "Category", "Prompt Count", "Percent of Prompts"]];
for (const field of demographicFields) {
  const entries = sortCategories(field.key, countBy(rows, field.key).entries());
  for (const [category, count] of entries) {
    demographicRows.push([field.label, category, count, count / total]);
  }
}
writeBlock(demoSheet, 1, 1, [["Filtered Prompts - Demographic Summary"]]);
writeBlock(demoSheet, 2, 1, [[`Each demographic dimension is counted across all ${total} eligible prompts.`]]);
writeBlock(demoSheet, 4, 1, demographicRows);
formatTitle(demoSheet, 1, 4);
formatSubtitle(demoSheet, 2, 4);
formatHeader(demoSheet, 4, 4);
formatTable(demoSheet, 4, 1, demographicRows.length, 4);
setNumberFormat(demoSheet, 5, 3, demographicRows.length - 1, 1, "0");
setNumberFormat(demoSheet, 5, 4, demographicRows.length - 1, 1, "0.0%");
autoFit(demoSheet, 4 + demographicRows.length - 1, 4);

const crossSheet = workbook.worksheets.add("Demographic Country Breakdown");
writeBlock(crossSheet, 1, 1, [["Filtered Prompts - Demographic and Country Breakdown"]]);
writeBlock(crossSheet, 2, 1, [[`Counts are cross-tabulated by country for each demographic dimension. Total prompts: ${total}.`]]);
formatTitle(crossSheet, 1, countryNames.length + 3);
formatSubtitle(crossSheet, 2, countryNames.length + 3);

let currentRow = 4;
for (const field of demographicFields) {
  writeBlock(crossSheet, currentRow, 1, [[field.label]]);
  crossSheet.getRange(rangeAddress(currentRow, 1, 1, countryNames.length + 3)).format = {
    fill: { type: "solid", color: { type: "theme", value: "accent3", transform: { lighten: 30 } } },
    font: { bold: true, size: 12, color: "tx1" },
  };
  currentRow += 1;

  const header = ["Category", ...countryNames, "Total", "Percent of All Prompts"];
  const entries = sortCategories(field.key, countBy(rows, field.key).entries());
  const block = [header];

  for (const [category, categoryTotal] of entries) {
    const byCountry = countryNames.map(
      (country) => rows.filter(
        (row) => String(row.country || "").trim() === country
          && String(row[field.key] || "").trim() === category,
      ).length,
    );
    block.push([category, ...byCountry, categoryTotal, categoryTotal / total]);
  }

  block.push(["Total", ...countryNames.map((country) => countryCounts.get(country) || 0), total, 1]);
  writeBlock(crossSheet, currentRow, 1, block);
  formatHeader(crossSheet, currentRow, header.length);
  formatTable(crossSheet, currentRow, 1, block.length, header.length);
  formatTotalRow(crossSheet, currentRow + block.length - 1, header.length);
  setNumberFormat(crossSheet, currentRow + 1, 2, block.length - 1, countryNames.length + 1, "0");
  setNumberFormat(crossSheet, currentRow + 1, header.length, block.length - 1, 1, "0.0%");
  currentRow += block.length + 2;
}
autoFit(crossSheet, currentRow - 1, countryNames.length + 3);

const summaryInspect = await workbook.inspect({
  kind: "table",
  range: "Country Summary!A1:C13",
  include: "values,formulas",
  tableMaxRows: 20,
  tableMaxCols: 6,
});
console.log(summaryInspect.ndjson);

const demographicInspect = await workbook.inspect({
  kind: "table",
  range: "Demographic Summary!A1:D20",
  include: "values,formulas",
  tableMaxRows: 25,
  tableMaxCols: 6,
});
console.log(demographicInspect.ndjson);

const errorScan = await workbook.inspect({
  kind: "match",
  searchTerm: "#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A",
  options: { useRegex: true, maxResults: 300 },
  summary: "final formula error scan",
});
console.log(errorScan.ndjson);

const previewRanges = {
  "Country Summary": "A1:C13",
  "Demographic Summary": "A1:D45",
  "Demographic Country Breakdown": `A1:${colName(countryNames.length + 3)}${currentRow - 1}`,
};

for (const [sheetName, range] of Object.entries(previewRanges)) {
  const preview = await workbook.render({ sheetName, range, scale: 1.5 });
  await fs.writeFile(
    path.join(outputDir, `${sheetName.replaceAll(" ", "_")}.png`),
    Buffer.from(await preview.arrayBuffer()),
  );
}

await fs.mkdir(outputDir, { recursive: true });
const exported = await SpreadsheetFile.exportXlsx(workbook);
await exported.save(outputPath);
console.log(`Saved workbook: ${outputPath}`);

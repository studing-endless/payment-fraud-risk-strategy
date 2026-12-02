import { fileURLToPath, pathToFileURL } from "node:url";
import path from "node:path";
import assert from "node:assert/strict";
import { mkdir, readFile } from "node:fs/promises";
import { chromium } from "playwright";

const output = path.resolve(process.env.RISK_TEST_OUTPUT || ".qa/browser-test");
await mkdir(output, {recursive:true});
const url = process.env.RISK_TEST_URL || pathToFileURL(path.resolve("dashboard/index.html")).href;
const frozen = JSON.parse(await readFile("outputs/strategy_thresholds.json", "utf8"));
assert.equal(frozen.threshold_high, 0.2682178602934613);
assert.equal(frozen.threshold_low, 0.086682547208175);
const pages = [
  ["业务风险总览", "overview"], ["风险画像与规则分析", "profiles"],
  ["特征工程与模型评估", "features"], ["风控策略评估", "strategy"],
  ["评分卡解释与诊断", "scorecard"], ["风险监控与模型复盘", "monitoring"]
];
const browser = await chromium.launch({
  executablePath: process.env.RISK_BROWSER_PATH || undefined,
  headless: true,
});
const errors = [];
const externalRequests = [];
let controls = 0, tooltips = 0;

async function openDetails(page, name) {
  const summary = page.getByText(name, {exact:true});
  await summary.click();
  return summary.locator("..");
}

async function checkResources(page) {
  const links = page.locator(".resources a");
  assert.equal(await links.count(), 4);
  const local = (await links.all()).slice(0,2);
  for (const [index, link] of local.entries()) {
    const href = await link.evaluate(element => element.href);
    let data;
    if (href.startsWith("file:")) {
      data = await readFile(fileURLToPath(href));
    } else {
      const response = await page.request.get(href);
      assert.equal(response.status(), 200, href);
      assert.match(response.headers()["content-type"], /pdf|spreadsheet|octet-stream/);
      data = await response.body();
    }
    assert.equal(data.subarray(0, index === 0 ? 5 : 2).toString(), index === 0 ? "%PDF-" : "PK");
  }
  assert.match(await links.nth(2).getAttribute("href"), /^https:\/\/github\.com\/studing-endless\/payment-fraud-risk-strategy$/);
  assert.match(await links.nth(3).getAttribute("href"), /kaggle\.com\/competitions\/ieee-fraud-detection/);
}

async function checkTooltips(page) {
  // 每个模块至少检查一个标记，确保鼠标和键盘都能读到数据。
  const plot = page.locator("main figure.plot").first();
  const mark = plot.locator(".plot-mark").first();
  const tooltip = plot.getByRole("tooltip");
  const expected = await mark.getAttribute("aria-label");
  await mark.hover();
  assert.equal(await tooltip.innerText(), expected);
  await mark.focus();
  assert.equal(await tooltip.innerText(), expected);
  await mark.press("Escape");
  assert.equal(await tooltip.isVisible(), false);
  tooltips++;
  for (const chart of await page.locator("main figure.plot:has(.legend)").all()) {
    const [legend, point] = await Promise.all([chart.locator(".legend").boundingBox(), chart.locator(".plot-mark").first().boundingBox()]);
    assert.ok(legend.y + legend.height <= point.y, "图例与图形重叠");
  }
}

async function checkSelects(page) {
  for (const control of await page.locator("select:visible").all()) {
    const container = control.locator("xpath=../../..");
    const region = container.locator(".control-result").first();
    const values = await control.locator("option").evaluateAll(options => options.map(option => option.value));
    const defaultValue = await control.inputValue();
    const before = await region.innerHTML();
    for (const value of values.filter(option => option !== defaultValue)) {
      await control.selectOption(value);
      assert.notEqual(await region.innerHTML(), before);
      assert.ok(await region.locator("tbody tr, svg rect, img.chart-embed").count());
      for (const image of await region.locator("img:visible").all()) {
        await image.evaluate(img => img.decode());
        assert.ok(await image.evaluate(img => img.naturalWidth > 0));
      }
    }
    await control.selectOption(defaultValue);
    controls++;
  }
}

try {
  for (const width of [1440, 1280, 390]) {
    const page = await browser.newPage({viewport:{width,height:width === 390 ? 844 : 1000},deviceScaleFactor:1});
    page.on("pageerror", error => errors.push(error.message));
    page.on("console", message => {
      if (message.type() === "error") errors.push(message.text() + " " + message.location().url);
    });
    await page.goto(url);
    await page.getByRole("heading", {name:pages[0][0], exact:true}).waitFor();
    page.on("request", request => {
      if (new URL(request.url()).origin !== new URL(page.url()).origin) externalRequests.push(request.url());
    });
    const current = await page.evaluate(() => window.RISK_DATA.thresholds);
    assert.deepEqual(current, {threshold_high:frozen.threshold_high, threshold_low:frozen.threshold_low});
    await checkResources(page);
    for (const [index, [heading, slug]] of pages.entries()) {
      const button = page.locator("#nav button").nth(index);
      if (index) await button.click();
      await page.getByRole("heading", {name:heading, exact:true}).waitFor();
      assert.equal(await button.getAttribute("aria-current"), "page");
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), heading + " 页面溢出");
      await page.locator("h1").hover();
      await page.screenshot({path:path.join(output,slug + "-" + width + ".png"),fullPage:true});
      if (width === 1440 && (index === 0 || index === 3)) {
        await page.setViewportSize({width,height:1280});
        await page.screenshot({path:path.join(output,"dashboard-" + slug + ".png")});
        await page.setViewportSize({width,height:1000});
      }
      await checkTooltips(page);
      if (index === 0) {
        const content = await page.locator("main").innerText();
        for (const value of ["590,540","20,663","3.50%","47.15%","0.8042","7.1538","0.9603%","5.0995%","超限","达标"]) {
          assert.ok(content.includes(value), "总览缺少 " + value);
        }
        const raw = await openDetails(page,"各期原始缺失率");
        assert.deepEqual(await raw.locator("th").allTextContents(), ["字段","Train","Valid","OOT"]);
        assert.match(await raw.getByRole("row").filter({hasText:"card2"}).innerText(), /1\.58%\s+0\.90%\s+1\.82%/);
        const identity = await openDetails(page,"全量身份关联探索");
        assert.ok((await identity.locator("th").allTextContents()).every(label => /[\u4e00-\u9fff]/.test(label)));
        if (width === 390) {
          const table = raw.locator(".table-wrap");
          const moved = await table.evaluate(element => {
            element.scrollTop = 100;
            return [element.scrollTop, Math.abs(element.querySelector("th").getBoundingClientRect().top - element.getBoundingClientRect().top)];
          });
          assert.ok(moved[0] > 0 && moved[1] < 3, "表头需要在数据区域内吸顶");
        }
      }
      if (index === 2) {
        const model = await page.evaluate(() => window.RISK_DATA.models_by_period.find(row => row.period === "Valid" && row.model === "LR-A"));
        const rounded = await openDetails(page,"查看完整模型指标");
        assert.equal(await rounded.getByRole("row").filter({hasText:"LR-A"}).locator("td").last().innerText(), model.threshold.toFixed(4));
        const exact = await openDetails(page,"查看模型工作点完整精度");
        assert.equal(await exact.getByRole("row").filter({hasText:"LR-A"}).locator("td").last().innerText(), String(model.threshold));
        await openDetails(page,"查看 ROC、PR 与 KS 原始曲线");
        await page.locator("details[open] img").evaluate(img => img.decode());
        const ratio = page.getByLabel("行为特征");
        await ratio.selectOption("amount_ratio_24h");
        const result = ratio.locator("xpath=../../..").locator(".bar-label");
        assert.deepEqual(await result.allTextContents(), ["0–0.5","0.5–1","1–2","2–5","5+","无历史","缺失"]);
        await ratio.selectOption("txn_count_1h");
      }
      if (index === 3) {
        const display = await page.locator(".threshold-stats").innerText();
        assert.match(display, /0\.0867/);
        assert.match(display, /0\.2682/);
        assert.match(await page.locator("main").innerText(), /四位小数近似展示值/);
        assert.doesNotMatch(await page.locator("main").innerText(), /0\.2682178602934613|0\.086682547208175/);
        const exact = await openDetails(page,"查看冻结策略阈值完整精度");
        assert.ok((await exact.innerText()).includes(String(frozen.threshold_high)));
        assert.ok((await exact.innerText()).includes(String(frozen.threshold_low)));
        const results = await openDetails(page,"查看分层与约束明细");
        assert.match(await results.locator("td.bad").first().innerText(), /5\.0995%/);
        const scrolled = await results.locator(".table-wrap").last().evaluate(element => {
          element.scrollLeft = 100;
          return element.scrollLeft;
        });
        if (width === 390) assert.ok(scrolled > 0, "宽表应于容器内横向滚动");
        assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
      }
      if (index === 4) {
        assert.match(await page.locator("main").innerText(), /42\.53 → 4\.40/);
        assert.match(await page.locator("main").innerText(), /公开节选示例|分值贡献/);
        assert.match(await page.locator("main").innerText(), /基础分 582\.57/);
        assert.deepEqual(await page.getByLabel("字段", {exact:true}).locator("option").allTextContents().then(labels => labels.slice(0,2)),
          ["基础分","1 小时历史交易笔数"]);
      }
      if (index === 5) {
        await openDetails(page,"查看原始 WOE 类别稳定性");
        assert.deepEqual(await page.getByLabel("数据集", {exact:true}).locator("option").allTextContents(), ["Train","Valid","OOT"]);
        assert.match(await page.locator(".dataset-stats").innerText(), /0\.004419[\s\S]+0\.004362[\s\S]+0\.004233/);
      }
      await checkSelects(page);
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
      await page.evaluate(() => window.scrollTo(0,document.body.scrollHeight));
      assert.ok(await page.evaluate(() => {
        const {top,bottom} = document.querySelector("#nav").getBoundingClientRect();
        return window.scrollY > 0 && top >= 0 && bottom < innerHeight;
      }), "页面滚动后导航必须仍可见");
    }
    await page.goBack();
    await page.getByRole("heading", {name:pages[4][0], exact:true}).waitFor();
    await page.close();
  }
  assert.equal(controls, 16 * 3);
  assert.equal(tooltips, 6 * 3);
  assert.deepEqual(errors, []);
  assert.deepEqual(externalRequests, []);
  console.log("6 modules × 3 widths; 48 select controls; 18 tooltip checks; 18 full-page screenshots; frozen thresholds, resources and console verified.");
} finally {
  await browser.close();
}

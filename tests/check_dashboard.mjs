import { pathToFileURL } from "node:url";
import path from "node:path";
import assert from "node:assert/strict";
import { mkdir } from "node:fs/promises";
import { chromium } from "playwright";

const output = path.resolve(".qa", "browser-test");
await mkdir(output, {recursive:true});

const browser = await chromium.launch({
  executablePath: process.env.RISK_BROWSER_PATH || undefined,
  headless: true,
});
try {
  const page = await browser.newPage({viewport:{width:1440,height:1000},deviceScaleFactor:1});
  const errors = [];
  page.on("pageerror", error => errors.push(error.message));
  const url = process.env.RISK_TEST_URL || pathToFileURL(path.resolve("dashboard/index.html")).href;
  const screenshots = !url.includes("local.html");
  await page.goto(url);
  await page.locator("h1").filter({hasText:"业务风险总览"}).waitFor();
  await page.locator(".notice").filter({hasText:"5.0995%"}).waitFor();
  assert.match(await page.locator(".tiles").innerText(), /590,540/);
  assert.match(await page.locator(".tiles").innerText(), /20,663/);
  await page.locator("img").first().evaluate(img => img.decode());
  assert.match(await page.locator("main").innerText(), /47\.15%/);
  if (screenshots) await page.screenshot({path:path.join(output,"dashboard-overview.png")});
  if (url.startsWith("http")) {
    for (const link of await page.locator(".resources a").all()) {
      const href = await link.evaluate(el=>el.href);
      if (new URL(href).origin === new URL(url).origin) {
        const response = await page.request.get(href);
        assert.equal(response.status(), 200);
        assert.match(response.headers()["content-type"], /pdf|spreadsheet|octet-stream/);
      }
    }
  }
  const expected = [
    "业务风险总览","风险画像与规则分析","特征工程与模型评估",
    "风控策略评估","评分卡解释与诊断","风险监控与模型复盘"
  ];
  let controls = 0;
  for (let i=1; i<expected.length; i++) {
    await page.locator("nav button").nth(i).click();
    await page.locator("h1").filter({hasText:expected[i]}).waitFor();
    const selects = await page.locator("select:visible").all();
    for (const control of selects) {
      const region = control.locator("xpath=../..").locator("xpath=following-sibling::div");
      const before = await region.innerHTML();
      const options = await control.locator("option").all();
      for (let index=1; index<options.length; index++) {
        await control.selectOption({index});
        assert.notEqual(await region.innerHTML(), before);
        assert.ok(await region.locator("tbody tr").count());
      }
      await control.selectOption({index:0});
      controls++;
    }
    for (const image of await page.locator("img:visible").all()) {
      await image.evaluate(img=>img.decode());
      assert.ok(await image.evaluate(img=>img.naturalWidth>0));
    }
    if (i===3) {
      assert.match(await page.locator("main").innerText(), /0\.2682178602934613/);
      assert.match(await page.locator("main").innerText(), /0\.086682547208175/);
      assert.match(await page.locator("td.bad").first().innerText(), /5\.0995%/);
      await page.evaluate(()=>window.scrollTo(0,0));
      if (screenshots) await page.screenshot({path:path.join(output,"dashboard-strategy.png")});
    }
  }
  await page.locator("nav button").nth(2).click();
  await page.getByText("查看 ROC PR 与 KS 曲线").click();
  await page.locator("details select").selectOption("OOT");
  await page.locator("details img").evaluate(img=>img.decode());
  await page.setViewportSize({width:390,height:844});
  await page.locator("nav button").nth(3).click();
  await page.locator("h1").filter({hasText:expected[3]}).waitFor();
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  await page.screenshot({path:path.join(output,"dashboard-mobile.png")});
  assert.deepEqual(errors, []);
  console.log(`6 modules, ${controls+1} select controls, desktop and mobile layout, no browser errors`);
} finally {
  await browser.close();
}

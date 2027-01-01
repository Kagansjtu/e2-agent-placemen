// Print paper/word/proof.html to PDF with the Chromium build bundled for
// Playwright; used only to check pagination and typography of the Word output.
//   node scripts/proof_render.js paper/word/proof.html /tmp/proof.pdf
const { chromium } = require('/Users/zhangkaigan/.workbuddy/binaries/node/workspace/node_modules/playwright');
const path = require('path');

const EXE =
  '/Users/zhangkaigan/.workbuddy/binaries/node/workspace/chrome/mac_arm-152.0.7977.42/chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing';

(async () => {
  const html = process.argv[2];
  const out = process.argv[3];
  if (!html || !out) throw new Error('usage: node proof_render.js <in.html> <out.pdf>');
  const browser = await chromium.launch({ executablePath: EXE });
  const page = await browser.newPage();
  await page.goto('file://' + path.resolve(html), { waitUntil: 'load' });
  await page.waitForTimeout(400);
  await page.pdf({ path: out, preferCSSPageSize: true, printBackground: true });
  await browser.close();
  console.log('printed', out);
})().catch((e) => {
  console.error(e);
  process.exit(1);
});

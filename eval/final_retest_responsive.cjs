/* Corrected independent phone probes; explicit permission gate for the live Reset. */
const fs = require('fs'); const path = require('path'); const { createRequire } = require('module');
if (!process.argv.includes('--run-live-demo')) throw new Error('Explicit --run-live-demo authorization required.');
const pos = process.argv.indexOf('--playwright-root'); const root = pos >= 0 ? process.argv[pos + 1] : 'dashboard/web';
const { chromium, expect } = createRequire(path.resolve(root, 'package.json'))('@playwright/test');
const outPos = process.argv.indexOf('--output');
const output = path.resolve(outPos >= 0 ? process.argv[outPos + 1] : 'eval/evidence/live-or5');
fs.mkdirSync(output, { recursive: true });
const data = { url: 'https://cloudsentinel-sigma.vercel.app', startedAt: new Date().toISOString(), timezone: 'Asia/Dhaka', localSourceSha: require('child_process').execFileSync('git',['rev-parse','HEAD'],{encoding:'utf8'}).trim(), runnerSha256: require('crypto').createHash('sha256').update(fs.readFileSync(__filename)).digest('hex'), deployedGitSha: 'not exposed/verified', configuredViewport: '375x812', rows: [], errors: [] };
async function openDemo(page) {
  let buttons = page.getByRole('button', { name: 'Run the 3 AM demo', exact: true });
  if (!(await buttons.count())) {
    const navigation = page.getByRole('button', { name: 'Open navigation', exact: true });
    if (await navigation.isVisible()) await navigation.click();
  }
  await buttons.first().click();
}
const save = () => fs.writeFileSync(path.join(output, 'responsive-results.json'), JSON.stringify(data, null, 2));
(async () => {
 const browser = await chromium.launch({ headless: true, executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe' });
 try {
  for (const theme of ['light','dark']) {
   const context = await browser.newContext({ viewport: { width: 375, height: 812 }, isMobile: true, hasTouch: true, colorScheme: 'light' });
   const page = await context.newPage(); page.setDefaultTimeout(12000);
   page.on('pageerror',e => data.errors.push(e.message));
   await page.goto(data.url + '/fleet', { waitUntil: 'domcontentloaded', timeout: 60000 });
   await expect(page.getByRole('heading', { name: /^(Fleet Overview|Fleet Telemetry Control)$/ })).toBeVisible({ timeout: 90000 });
   if (theme === 'dark') await page.getByRole('button', { name: 'Dark theme', exact: true }).click();
   async function check(id, area, expected, action) {
    const startedAt = new Date().toISOString(); const tick = Date.now(); let actual; let status='PASS';
    try { actual=await action(); } catch(e) {status='FAIL';actual=e.message.slice(0,2000);}
    const name=`375-${theme}-responsive-${id}.png`;await page.screenshot({path:path.join(output,name),fullPage:false});
    const row={id:`375-${theme}-responsive-${id}`,area,expected,status,actual,owner:status==='PASS'?'None':'Alif (dashboard responsive layout / overlay)',startedAt,completedAt:new Date().toISOString(),elapsedSeconds:+((Date.now()-tick)/1000).toFixed(2),screenshot:path.relative(path.resolve('eval'),path.join(output,name)).replace(/\\/g,'/')};data.rows.push(row);save();console.log(JSON.stringify(row));
   }
   await expect(page.getByTestId('agent-card-beta')).toBeVisible({timeout:90000});
   await check('layout','Phone viewport and theme','Theme changes correctly and document fits the configured 375px viewport.',async()=>{
    await expect(page.getByRole('button',{name:'Dark theme',exact:true})).toHaveAttribute('aria-pressed',String(theme==='dark'));
    const size=await page.evaluate(()=>({innerWidth,clientWidth:document.documentElement.clientWidth,scrollWidth:document.documentElement.scrollWidth,theme:document.documentElement.dataset.theme}));
    if(size.scrollWidth>376)throw new Error('Theme functional, but content exceeds configured 375px viewport: '+JSON.stringify(size));return JSON.stringify(size);
   });
   await check('layout-expanded','Phone expanded navigation','Opening navigation still fits the configured 375px viewport.',async()=>{
    await page.getByRole('button',{name:'Open navigation',exact:true}).click();
    await expect(page.getByRole('button',{name:'Close navigation',exact:true})).toBeVisible();
    const size=await page.evaluate(()=>({clientWidth:document.documentElement.clientWidth,scrollWidth:document.documentElement.scrollWidth}));
    if(size.scrollWidth>376)throw new Error('Expanded navigation overflows: '+JSON.stringify(size));
    return JSON.stringify(size);
   });
   const closeNavigation=page.getByRole('button',{name:'Close navigation',exact:true});
   if(await closeNavigation.isVisible()) await closeNavigation.click();
   await check('review','Phone Review beta','Visible Review beta navigates to beta detail without forced clicks.',async()=>{
    const review=page.getByRole('link',{name:'Review beta',exact:true}); if(await review.count()) await review.click(); else await page.getByTestId('agent-card-beta').click();await expect(page).toHaveURL(/\/agents\/beta$/);await expect(page.getByTestId('memory-json-editor')).toBeVisible();return 'Review beta opens real detail; memory editor rendered. Layout fit is evaluated separately.';
   });
   await page.goto(data.url+'/fleet',{waitUntil:'domcontentloaded',timeout:60000});
   await expect(page.getByRole('heading',{name: /^(Fleet Overview|Fleet Telemetry Control)$/})).toBeVisible();
   await check('reset','Phone demo Reset control','Open demo panel and activate Reset without forced clicks or hidden-element access.',async()=>{
    await openDemo(page);await page.getByRole('button',{name:'Reset demo',exact:true}).click();await expect(page.getByRole('status').filter({hasText:'Demo reset:'})).toBeVisible({timeout:45000});return 'Reset reachable and succeeded in phone viewport.';
   });
   await context.close();
  }
 } finally {await browser.close();data.completedAt=new Date().toISOString();save();}
 if(data.rows.some(r=>r.status==='FAIL'))process.exitCode=1;
})().catch(e=>{data.fatal=e.message;save();console.error(e.message);process.exitCode=1;});

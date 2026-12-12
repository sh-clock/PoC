import { chromium } from 'playwright';
const browser = await chromium.launch();
const page = await browser.newPage();
page.on('console', m => console.log('CON', m.text()));
await page.goto('file:///home/z/work/PoC/tools/camtrack.html');
await page.waitForFunction('window.__camtrack && window.__camtrack.ready === true');
await page.setInputFiles('#file-gltf', '/home/z/work/PoC/glbs_v33/THRF9FD.glb');
await page.waitForFunction('window.__camtrack.loadedFiles.length === 1');
await page.evaluate(`(() => {
  const h = document.querySelector('#wg-light .wgroup-h');
  if (h && !document.querySelector('#wg-light').classList.contains('open')) h.click(); })()`);
await page.waitForTimeout(100);
await page.check('#tgl-lighton');
await page.selectOption('#light-mode', 'rotate');
await page.waitForTimeout(400);
await page.evaluate(`(() => {
  const r = window.SHView.V.renderer;
  if (!r || r.__w93wrap) return;
  r.__w93wrap = true;
  const orig = r.render.bind(r);
  r.render = (sc, cam, ...rest) => { window.__w93_cam = cam; return orig(sc, cam, ...rest); }; })()`);
await page.waitForTimeout(400);
const aim = await page.evaluate(`(() => {
  const V = window.SHView.V; let out = null;
  V.scene.traverse(o => { if (o.isMesh && o.userData && o.userData.lightHandle === 'aim') out = o; });
  window.__w93_aim = out;
  const three = V.three, cam = window.__w93_cam;
  const r = document.querySelector('#gl').getBoundingClientRect();
  const v = out.getWorldPosition(new three.Vector3()).project(cam);
  const pos = out.getWorldPosition(new three.Vector3()).toArray();
  const gold = (() => { let g = null; V.scene.traverse(o => { if (o.isMesh && o.userData && o.userData.lightHandle === 'pos') g = o; }); return g; })();
  const vg = gold.getWorldPosition(new three.Vector3()).project(cam);
  return { x: r.left + (v.x*0.5+0.5)*r.width, y: r.top + (-v.y*0.5+0.5)*r.height,
           pos, gold: gold.getWorldPosition(new three.Vector3()).toArray(),
           goldScr: [r.left + (vg.x*0.5+0.5)*r.width, r.top + (-vg.y*0.5+0.5)*r.height] }; })()`);
console.log('aim screen', aim.x, aim.y, 'pos3d', aim.pos, 'gold screen', aim.goldScr);
/* separate the two spheres on screen: orbit the view until they are >40px apart */
for (let i = 0; i < 8; i++) {
  const sep = await page.evaluate(`(() => {
    const V = window.SHView.V, three = V.three, cam = window.__w93_cam;
    const r = document.querySelector('#gl').getBoundingClientRect();
    const P = m => { const v = m.getWorldPosition(new three.Vector3()).project(cam);
      return [r.left + (v.x*0.5+0.5)*r.width, r.top + (-v.y*0.5+0.5)*r.height]; };
    let aim = null, gold = null;
    V.scene.traverse(o => { if (o.isMesh && o.userData && o.userData.lightHandle === 'aim') aim = o;
                            if (o.isMesh && o.userData && o.userData.lightHandle === 'pos') gold = o; });
    const a = P(aim), g = P(gold);
    window.__w93_aimScr = a;
    return Math.hypot(a[0]-g[0], a[1]-g[1]); })()`);
  console.log('separation', sep);
  if (sep > 40) break;
  await page.mouse.move(300, 300);
  await page.mouse.down();
  await page.mouse.move(560, 420, { steps: 10 });
  await page.mouse.up();
  await page.waitForTimeout(250);
}
const scr = await page.evaluate('window.__w93_aimScr');
console.log('dragging aim at', scr);
await page.mouse.move(scr[0], scr[1]);
await page.waitForTimeout(150);
const hint0 = await page.evaluate(`document.querySelector('#drag-hint').textContent + ' | handle=' + document.querySelector('#gl').classList.contains('handle')`);
console.log('hover hint:', hint0);
await page.mouse.down();
await page.mouse.move(aim.x, aim.y + 60, { steps: 6 });
await page.waitForTimeout(150);
const mid = await page.evaluate(`(() => ({
  hint: document.querySelector('#drag-hint').textContent,
  aimPos: window.__w93_aim.getWorldPosition(new window.SHView.V.three.Vector3()).toArray(),
  rot: window.__camtrack.rawDoc.models.find(m => m.file === 'THRF9FD.glb').light.rot,
  docRot: window.__camtrack.doc.models.find(m => m.file === 'THRF9FD.glb').light.rot }))()`);
console.log('mid-drag:', JSON.stringify(mid));
await page.mouse.up();
await page.waitForTimeout(200);
const end = await page.evaluate(`(() => ({
  rot: window.__camtrack.rawDoc.models.find(m => m.file === 'THRF9FD.glb').light.rot,
  docRot: window.__camtrack.doc.models.find(m => m.file === 'THRF9FD.glb').light.rot }))()`);
console.log('after drag:', JSON.stringify(end));
await browser.close();

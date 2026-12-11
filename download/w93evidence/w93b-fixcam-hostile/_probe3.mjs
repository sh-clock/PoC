import { chromium } from 'playwright';
const browser = await chromium.launch();
const page = await browser.newPage();
await page.goto('file:///home/z/work/PoC/tools/camtrack.html');
await page.waitForFunction('window.__camtrack && window.__camtrack.ready === true');
await page.setInputFiles('#file-gltf', '/home/z/work/PoC/glbs_v33/THRF9FD.glb');
await page.waitForFunction('window.__camtrack.loadedFiles.length === 1');
await page.evaluate(`(() => {
  const h = document.querySelector('#wg-light .wgroup-h');
  if (h && !document.querySelector('#wg-light').classList.contains('open')) h.click(); })()`);
await page.check('#tgl-lighton');
await page.selectOption('#light-mode', 'rotate');
await page.waitForTimeout(400);
await page.evaluate(`(() => {
  const r = window.SHView.V.renderer;
  const orig = r.render.bind(r);
  r.render = (sc, cam, ...rest) => { window.__w93_cam = cam; return orig(sc, cam, ...rest); }; })()`);
await page.waitForTimeout(300);
const stats = async () => page.evaluate(`(() => {
  const V = window.SHView.V, three = V.three, cam = window.__w93_cam;
  const r = document.querySelector('#gl').getBoundingClientRect();
  const P = m => { const v = m.getWorldPosition(new three.Vector3()).project(cam);
    return [r.left + (v.x*0.5+0.5)*r.width, r.top + (-v.y*0.5+0.5)*r.height]; };
  let aim = null, gold = null;
  V.scene.traverse(o => { if (o.isMesh && o.userData && o.userData.lightHandle === 'aim') aim = o;
                          if (o.isMesh && o.userData && o.userData.lightHandle === 'pos') gold = o; });
  const a = P(aim), g = P(gold);
  const dA = aim.getWorldPosition(new three.Vector3()).sub(cam.position).length();
  const dG = gold.getWorldPosition(new three.Vector3()).sub(cam.position).length();
  window.__w93_aimScr = a;
  return { a, g, sep: Math.hypot(a[0]-g[0], a[1]-g[1]), dA, dG }; })()`);
// orbit once + zoom hard toward the light
let st = await stats();
const vp = await page.evaluate(`(() => { const r = document.querySelector('#gl').getBoundingClientRect(); return {x:r.left,y:r.top,w:r.width,h:r.height}; })()`);
await page.mouse.move(vp.x + vp.w*0.75, vp.y + vp.h*0.5);
await page.mouse.down();
await page.mouse.move(vp.x + vp.w*0.45, vp.y + vp.h*0.35, { steps: 8 });
await page.mouse.up();
await page.waitForTimeout(250);
for (let i = 0; i < 30 && st.sep < 60; i++) {
  const s = await stats();
  await page.mouse.move(s.a[0], Math.max(10, Math.min(s.a[1], vp.y + vp.h - 10)));
  await page.mouse.wheel(0, -120);
  await page.waitForTimeout(60);
  st = await stats();
}
console.log('final', JSON.stringify(st));
// hover the aim
await page.mouse.move(st.a[0], st.a[1]);
await page.waitForTimeout(150);
console.log('hint at aim point:', await page.evaluate(`document.querySelector('#drag-hint').textContent + '|' + document.querySelector('#gl').classList.contains('handle')`));
await page.mouse.down();
await page.mouse.move(st.a[0], st.a[1] + 40, { steps: 6 });
await page.waitForTimeout(120);
console.log('mid:', await page.evaluate(`document.querySelector('#drag-hint').textContent`));
await page.mouse.up();
console.log('after plain:', await page.evaluate(`window.__camtrack.rawDoc.models.find(m => m.file === 'THRF9FD.glb').light.rot`));
await page.keyboard.down('Shift');
await page.mouse.move(st.a[0], st.a[1]);
await page.mouse.down();
await page.mouse.move(st.a[0], st.a[1] + 90, { steps: 10 });
await page.keyboard.up('Shift');
await page.mouse.up();
await page.waitForTimeout(150);
console.log('after shift-down:', await page.evaluate(`window.__camtrack.rawDoc.models.find(m => m.file === 'THRF9FD.glb').light.rot`));
await browser.close();

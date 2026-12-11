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
const cam0 = await page.evaluate('window.__w93_cam.position.toArray()');
console.log('cam0', cam0);
const vp = await page.evaluate(`(() => { const r = document.querySelector('#gl').getBoundingClientRect(); return {x:r.left,y:r.top,w:r.width,h:r.height}; })()`);
console.log('viewport', vp);
let cam1 = null;
for (let i = 0; i < 10; i++) {
  await page.mouse.move(vp.x + vp.w*0.75, vp.y + vp.h*0.5);
  await page.mouse.down();
  await page.mouse.move(vp.x + vp.w*0.45, vp.y + vp.h*0.35, { steps: 8 });
  await page.mouse.up();
  await page.waitForTimeout(250);
  const st = await page.evaluate(`(() => {
    const V = window.SHView.V, three = V.three, cam = window.__w93_cam;
    const r = document.querySelector('#gl').getBoundingClientRect();
    const P = m => { const v = m.getWorldPosition(new three.Vector3()).project(cam);
      return [r.left + (v.x*0.5+0.5)*r.width, r.top + (-v.y*0.5+0.5)*r.height]; };
    let aim = null, gold = null;
    V.scene.traverse(o => { if (o.isMesh && o.userData && o.userData.lightHandle === 'aim') aim = o;
                            if (o.isMesh && o.userData && o.userData.lightHandle === 'pos') gold = o; });
    const a = P(aim), g = P(gold);
    window.__w93_aimScr = a;
    return { cam: cam.position.toArray(), sep: Math.hypot(a[0]-g[0], a[1]-g[1]) }; })()`);
  cam1 = st;
  console.log('orbit', i, 'sep', st.sep.toFixed(1));
  if (st.sep > 40) break;
}
// wheel zoom
await page.mouse.move(640, 360);
for (let i = 0; i < 6; i++) { await page.mouse.wheel(0, -240); await page.waitForTimeout(80); }
await page.waitForTimeout(300);
const cam2 = await page.evaluate('window.__w93_cam.position.toArray()');
console.log('cam2 after zoom', cam2);
const sep = await page.evaluate(`(() => {
  const V = window.SHView.V, three = V.three, cam = window.__w93_cam;
  const r = document.querySelector('#gl').getBoundingClientRect();
  const P = m => { const v = m.getWorldPosition(new three.Vector3()).project(cam);
    return [r.left + (v.x*0.5+0.5)*r.width, r.top + (-v.y*0.5+0.5)*r.height]; };
  let aim = null, gold = null;
  V.scene.traverse(o => { if (o.isMesh && o.userData && o.userData.lightHandle === 'aim') aim = o;
                          if (o.isMesh && o.userData && o.userData.lightHandle === 'pos') gold = o; });
  const a = P(aim), g = P(gold); window.__w93_aimScr = a;
  return { a, g, sep: Math.hypot(a[0]-g[0], a[1]-g[1]) }; })()`);
console.log('after zoom:', JSON.stringify(sep));
await browser.close();

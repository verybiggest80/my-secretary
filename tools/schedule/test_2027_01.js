/* 2027 年 1 月班表的 jsdom 測試(含跨年):假造日期與使用者姓名,檢查首頁提醒、Cover、臨床工作頁、班表頁、VS Duty。
   用法(repo 根目錄):npm i --no-save jsdom --prefix tools/schedule && node tools/schedule/test_2027_01.js
   下個月複製一份改預期值即可。 */
const { JSDOM } = require(require.resolve('jsdom', { paths: [__dirname, process.cwd()] }));
const fs = require('fs');
const D = require('path').resolve(__dirname, '..', '..') + '/';
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let fails = 0;
const ok = (c, msg) => { console.log((c ? '  ✓ ' : '  ✗ ') + msg); if (!c) fails++; };
const txt = (el) => (el ? el.textContent.replace(/\s+/g, ' ').trim() : '');
function win([y, mo, d, h, mi = 0], ls = {}, scripts) {
  const dom = new JSDOM('<!doctype html><html><body><h1 id="t"></h1><button id="hb"></button><button id="gb"></button><section id="root" class="page active"></section></body></html>', { runScripts: 'outside-only', url: 'https://example.test/' });
  const w = dom.window;
  w.eval(`(function(){const R=Date;const FIX=new R(${y},${mo - 1},${d},${h},${mi},0).getTime();const S=R.now();class FD extends R{constructor(...a){if(a.length===0){super(FIX+(R.now()-S))}else{super(...a)}} static now(){return FIX+(R.now()-S)}};window.Date=FD;})()`);
  let copied = null;
  Object.defineProperty(w.navigator, 'clipboard', { value: { writeText: (t) => { copied = t; return Promise.resolve(); } } });
  w.scrollTo = () => {};
  for (const [k, v] of Object.entries(ls)) w.localStorage.setItem('sec_' + k, JSON.stringify(v));
  w.Pages = {};
  for (const f of scripts) w.eval(fs.readFileSync(D + f, 'utf8'));
  w.getCopied = () => copied;
  return w;
}
const HOME = ['js/store.js', 'js/schedule-data.js', 'js/pages/home.js'];
const WORK = ['js/store.js', 'js/vault.js', 'js/schedule-data.js', 'js/pages/work.js'];
function home(dt, name) {
  const w = win(dt, { realName: name, role: 'resident' }, HOME);
  const $ = (id) => w.document.getElementById(id);
  w.Pages.home.init($('root'), { navigate() {}, headerBtn: $('hb'), gearBtn: $('gb'), titleEl: $('t') });
  w.Pages.home.show();
  return w;
}
const coverMsgs = (w) => [...w.document.querySelectorAll('.cover-msg')].map(txt);
const work = (dt) => { const w = win(dt, {}, WORK); w.Pages.work.init(w.document.getElementById('root')); w.Pages.work.show(); return w; };
const tiles = (w) => [...w.document.querySelectorAll('.doc-tile')].map((t) => txt(t.querySelector('h3')) + ':' + txt(t.querySelector('.doc-name')) + (t.querySelector('.doc-note') ? '(' + txt(t.querySelector('.doc-note')) + ')' : ''));
const sched = (dt, ls) => { const w = win(dt, ls, WORK); w.Pages.work.init(w.document.getElementById('root')); w.Pages.work.show('schedule'); return w; };
const tagDays = (w, cls) => [...w.document.querySelectorAll(`#rz-month-card .cal-cell .${cls}`)].map((i) => +i.closest('.cal-cell').dataset.day).join(',');
const crs = (w) => [...w.document.querySelectorAll('.mt-cr-t')].map(txt).join(',');
const clouds = (w) => [...w.document.querySelectorAll('.cloud-open')].map((b) => txt(b.closest('.work-card').querySelector('.fname')));
(async () => {
  console.log('\n[跨年]');
  let w = work([2026, 12, 31, 21]); w.document.getElementById('w-day').click();
  console.log('    12/31 看明日:', tiles(w).join(' | '));
  ok(tiles(w).map((t) => t.split('(')[0]).join('|') === '🩺 病房會診:林均叡|🌙 值班:林均叡|🫁 ICU:林均叡|🛏 LICU:李隆志', '1/1 元旦:會診/ICU 改值班醫師林均叡,LICU 李隆志');
  w = work([2027, 1, 1, 6]);
  console.log('    1/1 06:00:', tiles(w).join(' | '));
  ok(tiles(w)[1] === '🌙 值班:王振宇(12/31 值班・07:30 交接)', '1/1 清晨值班仍是 12/31 王振宇');
  w = work([2027, 1, 1, 8]);
  ok(tiles(w)[1] === '🌙 值班:林均叡', '1/1 07:30 後換成林均叡');
  ok(clouds(sched([2026, 12, 31, 21], {})).join(',') === '1月腎臟科6合1班表,1月大內科班表,12月腎臟科6合1班表,12月大內科班表', '12/31 雲端班表:1月在前、12月還在');
  ok(clouds(sched([2027, 1, 1, 8], {})).join(',') === '1月腎臟科6合1班表,1月大內科班表', '1/1 07:30 後 12月卡片自動隱藏');
  w = home([2026, 12, 31, 21], '許瑞廷'); w.document.getElementById('cover-toggle').click();
  ok(!coverMsgs(w).some((m) => m.includes('尚未更新')), '12/31 看明天的 Cover 有 1月資料:' + coverMsgs(w).join(' | '));

  console.log('\n[首頁 明日會議提醒]');
  w = home([2027, 1, 3, 21], '曾珮禎');
  ok(crs(w) === '📣 提醒 腎臟科Orientation', '1/3 晚上病房CR 曾珮禎:Orientation');
  w.document.querySelector('.cr-copy').click(); await sleep(10);
  ok(w.getCopied().includes('1/4(一)晨會') && w.getCopied().includes('主講者: 曾珮禎醫師'), '複製內容:' + w.getCopied().replace(/\n/g, ' ⏎ '));
  ok(crs(home([2027, 1, 3, 21], '黃富誠')) === '', '黃富誠(12月病房CR)1月不再出現提醒');
  w = home([2027, 1, 11, 20], '曾珮禎');
  ok(crs(w) === '📣 提醒 大內科晨會,📣 提醒 科務會議' && w.document.querySelectorAll('.mt-item').length === 2, '1/12 大內科晨會 + 科務會議');
  ok(crs(home([2027, 1, 27, 20], '曾珮禎')) === '📣 提醒 大內科晨會,📣 提醒 教學門診,📣 提醒 超長期暨座談會', '1/28 三則提醒');
  w = home([2027, 1, 4, 20], '曾珮禎');
  w.document.querySelector('.cr-copy').click(); await sleep(10);
  ok(w.getCopied().includes('1/5(二)楊智超醫師教學門診') && w.getCopied().includes('葉峻銘、魏曼如、楊紫晴'), '1/5 教學門診名單');

  console.log('\n[首頁 Cover]');
  const cov = (d, n) => { const m = coverMsgs(home([2027, 1, d, 10], n)); console.log(`    ${n} 1/${d}:`, m.join(' | ')); return m; };
  const has = (m, ...k) => m.some((x) => k.every((y) => x.includes(y)));
  ok(!has(cov(5, '許瑞廷'), '幫忙會診'), '1/5 顏于竣上班:不用幫忙會診');
  ok(has(cov(6, '許瑞廷'), '普通照會，顏于竣 PM off', '4張'), '1/6 顏于竣 PM off:4張');
  let m = cov(7, '許瑞廷');
  ok(m.filter((x) => x.includes('幫忙會診')).length === 1 && has(m, '普通照會，顏于竣 換休', '7張'), '1/7 換休:7張,只出現一次');
  ok(has(cov(12, '許瑞廷'), '顏于竣 特休', '7張'), '1/12 特休:7張');
  ok(has(cov(13, '郭坤宙'), '顏于竣 特休', '7張') && !has(cov(13, '許瑞廷'), '幫忙會診'), '1/13 交換日:會診換給郭坤宙');
  ok(has(cov(18, '許瑞廷'), '區域: ICU，王劭璿醫師', '上限4張'), '1/18 F:ICU 王劭璿');
  ok(has(cov(22, '許瑞廷'), '區域: 一般病房，賴弘強醫師', '上限4張'), '1/22 F:一般病房 賴弘強');
  ok(has(cov(25, '許瑞廷'), '區域: 一般病房，許淳惟醫師', '上限4張'), '1/25 F:一般病房 許淳惟');
  ok(!has(cov(26, '許瑞廷'), '幫忙會診'), '1/26 沒有 F');
  m = cov(29, '郭坤宙');
  ok(has(m, '代查', 'A班', '王麒翔') && has(m, '代查', 'B班', '傅崇銘'), '1/29 郭坤宙代查 A班王麒翔 + B班傅崇銘');
  ok(!has(cov(4, '許瑞廷'), '代查') && has(cov(4, '郭坤宙'), '代查', 'B班', '林均叡'), '1/4 代查是郭坤宙,不是許瑞廷');
  ok(has(cov(6, '曾珮禎'), 'Cover顏于竣(PM Off)的普會'), '1/6 曾珮禎 Cover 顏于竣的普會');
  ok(has(cov(15, '張愷文'), 'Cover葉峻銘(特休)、雅夙(Off)'), '1/15 張愷文 Cover 兩位');

  console.log('\n[臨床工作頁]');
  w = work([2027, 1, 18, 10]);
  console.log('    1/18:', tiles(w).join(' | '), '|', txt(w.document.getElementById('w-echo')));
  ok(tiles(w).join('|') === '🩺 病房會診:劉庭均/王振宇*|🌙 值班:賴弘強|🫁 ICU:王劭璿/王振宇*|🛏 LICU:李隆志', '1/18 會診/值班/ICU/LICU(沒有 B 班 → A 班賴弘強)');
  ok(txt(w.document.getElementById('w-echo')).includes('上午賴弘強') && txt(w.document.getElementById('w-echo')).includes('下午王麒翔'), '1/18 腎超');
  ok(tiles(work([2027, 1, 26, 10]))[3] === '🛏 LICU:李隆志' && tiles(work([2027, 1, 27, 10]))[3] === '🛏 LICU:周嘉安', 'LICU:1/26 李隆志 → 1/27 周嘉安');
  ok(!/—|undefined/.test(txt(work([2027, 1, 27, 10]).document.getElementById('w-licu'))), 'LICU 周嘉安 有代號與電話');
  ok(tiles(work([2026, 12, 20, 10]))[3] === '🛏 LICU:李隆志', '12月 LICU(整月一人)不受影響');

  console.log('\n[班表頁]');
  w = sched([2027, 1, 12, 10], {});
  const zone = txt(w.document.querySelector('.work-card'));
  ok(zone.includes('〈A1238〉') && zone.includes('〈A5679〉') && zone.includes('代查'), '1/12 C班 A1238 王劭璿 / A5679 吳建興、代查標記');
  const r8 = w.ScheduleData.months['2027-01'].vsDuty.rounds[8].filter((r) => r.shift === 'A').map((r) => r.region.slice(0, 2) + r.doctor).join(',');
  ok(r8 === 'A1王振宇,A3蔡凱帆,B5邱千華,H3陳德全', '1/8 A班每區剛好一位:' + r8);
  w = sched([2027, 1, 12, 10], { realName: '郭坤宙' });
  w.document.getElementById('rz-month').click(); await sleep(10);
  console.log('    郭坤宙 代:', tagDays(w, 't-proxy'), ' 換:', tagDays(w, 't-swap'));
  ok(tagDays(w, 't-proxy') === '4,7,11,12,14,15,18,19,21,25,27,29' && tagDays(w, 't-swap') === '5,13', '郭坤宙 1月代查日與交換日');
  w = sched([2027, 1, 12, 10], { realName: '許瑞廷' });
  w.document.getElementById('rz-month').click(); await sleep(10);
  ok(tagDays(w, 't-proxy') === '' && tagDays(w, 't-swap') === '5,13', '許瑞廷 1月沒有代查,5、13 交換');
  const SD = w.ScheduleData;
  const refs = SD.cloud.flatMap((c) => [c.file, ...c.pages]);
  ok(refs.every((f) => fs.existsSync(D + f)), '雲端班表檔案都存在:' + refs.length + ' 個');
  ok(!refs.some((f) => f.includes('2026-11')) && !fs.existsSync(D + 'files/schedule-2026-11'), '11月檔案已移除');
  ok(!!SD.months['2026-11'] && !!SD.months['2026-12'], '過去月份資料保留');

  console.log('\n[整個月逐日]');
  let bad = [];
  for (let d = 1; d <= 31; d++) {
    const t = tiles(work([2027, 1, d, 10])).join('|'); const z = txt(sched([2027, 1, d, 10], { realName: '許瑞廷' }).document.getElementById('root'));
    if (/undefined|NaN|—/.test(t) || /undefined|NaN/.test(z)) bad.push(d);
  }
  ok(!bad.length, '1/1~1/31 臨床工作頁與班表頁都正常' + (bad.length ? ':' + bad : ''));

  console.log('\n[VS Duty]');
  w = win([2027, 1, 4, 10], { realName: '賴弘強', role: 'vs' }, ['js/store.js', 'js/schedule-data.js', 'js/pages/vsduty.js']);
  w.Pages.vsduty.init(w.document.getElementById('root'), { titleEl: w.document.getElementById('t') }); w.Pages.vsduty.show();
  const vt = txt(w.document.getElementById('root'));
  console.log('    ' + vt.slice(0, 200));
  ok(vt.length > 50 && !/undefined|NaN/.test(vt), 'VS Duty 1月正常顯示');
  console.log(fails ? `\n❌ ${fails} 項失敗` : '\n✅ 全部通過');
  process.exit(fails ? 1 : 0);
})().catch((e) => { console.error('ERR', e); process.exit(1); });

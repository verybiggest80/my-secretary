/* 12月班表的 jsdom 測試範例:假造日期與使用者姓名,檢查首頁提醒、Cover、臨床工作頁、班表頁、VS Duty。
   用法(repo 根目錄):npm i --no-save jsdom --prefix tools/schedule && node tools/schedule/test_2026_12.js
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
(async () => {
  console.log('\n[首頁 明日會議提醒]');
  let w = home([2026, 11, 30, 21], '黃富誠');
  const mts = [...w.document.querySelectorAll('.mt-item')].map(txt);
  console.log('    明日會議:', mts.join(' | '));
  ok(mts.length === 1 && mts[0].includes('晨會:Orientation'), '11/30 晚上看明天(12/1):Orientation');
  const crs = [...w.document.querySelectorAll('.mt-cr-t')].map(txt);
  ok(JSON.stringify(crs) === JSON.stringify(['📣 提醒 腎臟科Orientation']), '12月病房CR 黃富誠 看到 Orientation 提醒:' + crs.join(','));
  w.document.querySelector('.cr-copy').click(); await sleep(10);
  ok(w.getCopied().includes('12/1(二)晨會') && w.getCopied().includes('主講者: 黃富誠醫師'), '複製內容正確');
  w = home([2026, 11, 30, 21], '曾珮禎');
  ok(w.document.querySelectorAll('.mt-cr').length === 0, '曾珮禎(11月病房CR)12/1 不再出現提醒');
  w = home([2026, 12, 8, 20], '黃富誠');
  ok([...w.document.querySelectorAll('.mt-cr-t')].map(txt).join(',') === '📣 提醒 南區病理討論會預報', '12/8 晚上看 12/9:南區病理討論會預報 提醒');
  w.document.querySelector('.cr-copy').click(); await sleep(10);
  console.log('    ' + w.getCopied().replace(/\n/g, ' ⏎ '));

  console.log('\n[首頁 Cover]');
  w = home([2026, 12, 7, 10], '許瑞廷');
  console.log('    許瑞廷 12/7:', coverMsgs(w).join(' | '));
  ok(coverMsgs(w).some((m) => m.includes('代查') && m.includes('B班') && m.includes('邱鼎育')), '許瑞廷 12/7 代查 B班 邱鼎育');
  w = home([2026, 12, 3, 10], '許瑞廷');
  ok(!coverMsgs(w).some((m) => m.includes('代查')), '12/3 由郭坤宙代查,許瑞廷沒有');
  w = home([2026, 12, 4, 10], '許瑞廷');
  console.log('    許瑞廷 12/4:', coverMsgs(w).join(' | '));
  ok(coverMsgs(w).some((m) => m.includes('代查') && m.includes('A班') && m.includes('H3') && m.includes('賴育城')), '許瑞廷 12/4 代查 A班 H區 賴育城(由 12/18 改過來)');
  w = home([2026, 12, 18, 10], '許瑞廷');
  console.log('    許瑞廷 12/18:', coverMsgs(w).join(' | '));
  ok(!coverMsgs(w).some((m) => m.includes('代查')), '12/18 不用代查');
  w = home([2026, 12, 11, 10], '許瑞廷');
  console.log('    許瑞廷 12/11:', coverMsgs(w).join(' | '));
  const m11 = coverMsgs(w).filter((m) => m.includes('代查'));
  ok(m11.length === 2 && m11.some((m) => m.includes('A班') && m.includes('H3') && m.includes('王劭璿')) && m11.some((m) => m.includes('B班') && m.includes('B5') && m.includes('傅崇銘')), '許瑞廷 12/11 代查 A班 H區 王劭璿 + B班 B區 傅崇銘');
  for (const d of [21, 29]) {
    w = home([2026, 12, d, 10], '許瑞廷');
    ok(!coverMsgs(w).some((m) => m.includes('代查')), `12/${d} 不用代查`);
  }
  w = home([2026, 12, 3, 10], '郭坤宙');
  console.log('    郭坤宙 12/3:', coverMsgs(w).join(' | '));
  ok(coverMsgs(w).some((m) => m.includes('代查') && m.includes('劉庭均')) && coverMsgs(w).some((m) => m.includes('幫忙會診') && m.includes('一般病房，賴弘強醫師')), '郭坤宙 12/3 代查 + 幫忙會診');
  w = home([2026, 12, 16, 10], '郭坤宙');
  ok(!coverMsgs(w).some((m) => m.includes('幫忙會診')), '12/16 之後沒有幫忙會診');
  w = home([2026, 12, 16, 10], '黃富誠');
  console.log('    黃富誠 12/16:', coverMsgs(w).join(' | '));
  ok(coverMsgs(w).some((m) => m.includes('楊舜如(PM)的普會')), '黃富誠 12/16 Cover 楊舜如(PM)的普會');
  w = home([2026, 12, 1, 9], '林以恒');
  ok(coverMsgs(w).some((m) => m.includes('Cover吳映竺')), '林以恒 12/1 Cover 吳映竺');

  console.log('\n[臨床工作頁]');
  const work = (dt) => { const ww = win(dt, {}, WORK); ww.Pages.work.init(ww.document.getElementById('root')); ww.Pages.work.show(); return ww; };
  const tiles = (ww) => [...ww.document.querySelectorAll('.doc-tile')].map((t) => txt(t.querySelector('h3')) + ':' + txt(t.querySelector('.doc-name')) + (t.querySelector('.doc-note') ? '(' + txt(t.querySelector('.doc-note')) + ')' : ''));
  w = work([2026, 11, 30, 21]); w.document.getElementById('w-day').click();
  console.log('    11/30 看明日:', tiles(w).join(' | '), '|', txt(w.document.getElementById('w-echo')));
  ok(tiles(w).join('|') === '🩺 病房會診:王劭璿|🌙 值班:傅崇銘|🫁 ICU:傅崇銘|🛏 LICU:李隆志', '12/1 會診/值班/ICU/LICU');
  ok(txt(w.document.getElementById('w-echo')).includes('上午許淳惟') && txt(w.document.getElementById('w-echo')).includes('下午王韋婷'), '12/1 腎超 上午許淳惟/下午王韋婷');
  w = work([2026, 12, 1, 6]);
  console.log('    12/1 06:00:', tiles(w).join(' | '));
  ok(tiles(w)[1] === '🌙 值班:王麒翔(11/30 值班・07:30 交接)', '12/1 清晨值班仍是 11/30 王麒翔');
  w = work([2026, 12, 25, 10]);
  console.log('    12/25:', tiles(w).join(' | '), '|', txt(w.document.getElementById('w-echo')));
  ok(tiles(w)[0].startsWith('🩺 病房會診:王振宇(假日') && tiles(w)[2].startsWith('🫁 ICU:王振宇(假日'), '12/25 假日 會診/ICU 改值班醫師王振宇');
  w = work([2026, 12, 10, 10]);
  ok(tiles(w)[1] === '🌙 值班:賴弘強', '12/10 沒有 B 班 → A 班賴弘強');
  const order = [...w.document.querySelectorAll('.tile-grid > .tile')].map((t) => t.id + (t.classList.contains('bar') ? ':長條' : t.classList.contains('square') ? ':方' : ':?'));
  console.log('    卡片順序:', order.join(' '));
  ok(order.join(' ') === 'w-consult:方 w-oncall:方 w-icu:方 w-licu:方 w-echo:長條 w-schedule:長條 w-helper:方 w-dir:方', '排版:腎超/班表長條形,臨床幫手/通訊錄正方形在下面');
  w.document.getElementById('w-schedule').click(); await sleep(10);
  ok(txt(w.document.getElementById('root')).includes('復大分區'), '點班表長條卡片會打開班表頁');

  console.log('\n[班表頁 復大分區 / 雲端]');
  w = win([2026, 12, 8, 10], {}, WORK); w.Pages.work.init(w.document.getElementById('root')); w.Pages.work.show('schedule');
  const zone = txt(w.document.querySelector('.work-card'));
  console.log('    12/8:', zone.slice(0, 260));
  ok(zone.includes('〈A1238〉') && zone.includes('〈A5679〉') && zone.includes('代查'), '12/8 C班 A1238/A5679 與 代查標記');
  const clouds = [...w.document.querySelectorAll('.work-card h2')].map(txt).filter((t) => t.includes('☁️'));
  ok(clouds[0] === '☁️ 腎臟科班表' && txt(w.document.querySelector('.cloud-open').closest('.work-card')).includes('12月腎臟科6合1班表'), '雲端班表 12月在最前面;' + clouds.join('/'));
  ok(!txt(w.document.getElementById('root')).includes('11月腎臟科6合1班表'), '12/8 已不顯示 11月卡片');

  console.log('\n[雲端班表 單頁浮出]');
  w.document.querySelector('.cloud-open').click(); await sleep(10);
  const pimgs = [...w.document.querySelectorAll('.zoom-inner img')];
  ok(pimgs.length > 1, '開啟後列出各頁:' + pimgs.length + ' 頁');
  pimgs[2].click(); await sleep(10);
  let lb = w.document.querySelector('.lb');
  ok(lb && lb.querySelector('.lb-img').getAttribute('src') === pimgs[2].getAttribute('src') && txt(lb.querySelector('.lb-info')) === `第 3 / ${pimgs.length} 頁`, '點第3頁 → 只有第3頁浮出');
  ok(!w.document.querySelector('.zoom-inner').style.width, '整份班表沒有跟著放大');
  w.document.dispatchEvent(new w.KeyboardEvent('keydown', { key: 'ArrowRight' }));
  ok(txt(lb.querySelector('.lb-info')) === `第 4 / ${pimgs.length} 頁`, '可換到下一頁');
  lb.querySelector('.lb-close').click();
  ok(!w.document.querySelector('.lb'), '按 ✕ 關閉');

  console.log('\n[復大分區 看整月]');
  const sched = (dt, ls2) => { const ww = win(dt, ls2, WORK); ww.Pages.work.init(ww.document.getElementById('root')); ww.Pages.work.show('schedule'); return ww; };
  const btns = (ww) => [...ww.document.querySelectorAll('.rz-btns .cover-btn')].map(txt);
  const tagDays = (ww, cls) => [...ww.document.querySelectorAll(`#rz-month-card .cal-cell .${cls}`)].map((i) => +i.closest('.cal-cell').dataset.day);
  const proxyDays = (ww) => tagDays(ww, 't-proxy');
  const swapDays = (ww) => tagDays(ww, 't-swap');
  w = sched([2026, 12, 9, 10], { realName: '許瑞廷' });
  ok(btns(w).join(',') === '看看明天,看看帳密,看整月', '住院醫師版按鈕:看看明天、看看帳密、看整月(最右邊)');
  ok(!w.document.getElementById('rz-month-card'), '按之前沒有月曆');
  w.document.getElementById('rz-month').click(); await sleep(10);
  console.log('    許瑞廷 代查日:', proxyDays(w).join(','));
  ok(proxyDays(w).join(',') === '4,7,8,10,11,14,16,23', '許瑞廷 12月代查日 4,7,8,10,11,14,16,23(3/22/28 是郭坤宙;18/21/29 已改走)');
  ok(swapDays(w).join(',') === '3,22,28', '許瑞廷 12月交換日 3,22,28(和郭坤宙交換)');
  const det = [...w.document.querySelectorAll('#rz-month-card .rz-row')].map(txt);
  console.log('    明細:', det.slice(0, 5).join(' | '));
  ok(det.length === 12 && det.some((t) => t.startsWith('12/11(五) A班 王劭璿')) && det.some((t) => t.startsWith('12/11(五) B班 傅崇銘')), '明細 12 筆(代查 9 + 交換 3),含 12/11 A班王劭璿、B班傅崇銘');
  ok(det[0] === '12/3(四) 換 與 郭坤宙 交換復健大樓', '交換明細:12/3 與郭坤宙交換');
  ok(w.document.querySelectorAll('#rz-month-card .pm-past').length === 4, '12/9 以前的 4 筆(3換、4、7、8)變淡');
  ok(btns(w)[2] === '收起整月', '展開後按鈕變「收起整月」');
  w.document.getElementById('rz-month').click(); await sleep(10);
  ok(!w.document.getElementById('rz-month-card'), '再按一次收起');
  w = sched([2026, 12, 9, 10], { realName: '郭坤宙' });
  w.document.getElementById('rz-month').click(); await sleep(10);
  ok(proxyDays(w).join(',') === '3,28', '郭坤宙 12月代查日 3,28');
  ok(swapDays(w).join(',') === '3,22,28', '郭坤宙 12月交換日 3,22,28');
  ok([...w.document.querySelectorAll('#rz-month-card .rz-row')].map(txt).some((t) => t === '12/22(二) 換 與 許瑞廷 交換復健大樓'), '郭坤宙 交換明細寫「與 許瑞廷」');
  w = sched([2026, 12, 9, 10], { realName: '黃富誠' });
  w.document.getElementById('rz-month').click(); await sleep(10);
  ok(proxyDays(w).length === 0 && swapDays(w).length === 0, '黃富誠(不在復健大樓)沒有代也沒有換');
  w = sched([2026, 11, 20, 10], { realName: '郭坤宙' });
  w.document.getElementById('rz-month').click(); await sleep(10);
  ok(swapDays(w).join(',') === '24,27', '11月 郭坤宙全月,24、27 與許瑞廷交換');
  w = sched([2026, 12, 9, 10], { realName: '賴弘強', role: 'vs' });
  ok(!w.document.getElementById('rz-month') && btns(w).join(',') === '看看明天', '主治醫師版沒有看整月');

  console.log('\n[點醫師名字 → 帳密疊層顯示代號]');
  w = sched([2026, 12, 9, 10], { realName: '許瑞廷' });
  [...w.document.querySelectorAll('button.rz-name')].find((b) => b.dataset.doc === '賴弘強').click(); await sleep(50);
  const cvh = txt(w.document.querySelector('.cv-box h3'));
  console.log('    疊層標題:', cvh);
  ok(cvh.startsWith('賴弘強') && cvh.includes('代號 9916'), '賴弘強 旁邊顯示代號 9916(同醫師通訊錄)');

  console.log('\n[VS Duty]');
  w = win([2026, 12, 1, 10], { realName: '賴弘強', role: 'vs' }, ['js/store.js', 'js/schedule-data.js', 'js/pages/vsduty.js']);
  w.Pages.vsduty.init(w.document.getElementById('root'), { titleEl: w.document.getElementById('t') }); w.Pages.vsduty.show();
  const vt = txt(w.document.getElementById('root'));
  console.log('    ' + vt.slice(0, 220));
  ok(vt.length > 50 && !/undefined|NaN/.test(vt), 'VS Duty 12月正常顯示');
  console.log(fails ? `\n❌ ${fails} 項失敗` : '\n✅ 全部通過');
})().catch((e) => { console.error('ERR', e); process.exit(1); });

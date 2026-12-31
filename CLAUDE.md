# 個人秘書 App(my-secretary)— 給 Claude Code 的工作說明

使用者是許瑞廷(Jeffrey),高雄長庚腎臟科 Fellow。請用繁體中文回覆,說明簡短。

## 專案概要

- iOS 加到主畫面使用的 PWA,部署在 GitHub Pages:https://verybiggest80.github.io/my-secretary/
- repo 是公開的。純 HTML/CSS/JS,沒有建置步驟,也不用 ES modules。
- 各頁面是 IIFE,註冊在 `window.Pages`,由 `js/app.js` 在點分頁時才載入。

| 檔案 | 內容 |
| - | - |
| `index.html`、`css/app.css` | 外殼與樣式 |
| `js/app.js` | 分頁路由;分頁名稱在 `TITLES` |
| `js/store.js` | localStorage(鍵名前綴 `sec_`)與 IndexedDB 檔案儲存 |
| `js/pages/home.js` | 首頁:日期、To Do、Cover、明日會議提醒、病房CR 複製提醒(晨會Seminar 提醒由會議表自動產生) |
| `js/pages/work.js` | 臨床工作頁:今日/明日切換、會診/值班/ICU/LICU/腎超、通訊錄、臨床幫手、班表頁(復大分區、雲端班表)、帳密 |
| `js/pages/todo.js` | To Do(文字、語音、修改)與復大查房備忘 |
| `js/pages/vsduty.js` | 主治醫師版的 VS Duty |
| `js/schedule-data.js` | 班表資料,每月更新 |
| `js/vault.js` | 帳密:只存在手機,免 PIN(裝置金鑰) |
| `js/*-data.js` | 臨床幫手的診斷流程與工具資料 |
| `sw.js` | Service worker;每次部署都要把 `const VERSION` 加一版 |
| `files/` | 雲端班表 PDF 與逐頁圖 |
| `tools/schedule/` | 班表解析工具(見下方) |

## 部署流程

1. 改完的 JS 先跑 `node --check <檔案>`。
2. `sw.js` 的 `const VERSION` 加一版(小修改 v1.91.0 → v1.91.1;新功能或新月份 v1.91.x → v1.92.0)。手機 App 靠這個自動更新。
3. 測試:用 jsdom 假造日期與使用者姓名,實際跑頁面(範例:`tools/schedule/test_2027_01.js`)。
4. `git add -A`、`git commit -m "中文說明 (vX.Y.Z)"`、`git push`。
5. 約 1 分鐘後打開 https://verybiggest80.github.io/my-secretary/sw.js 確認版本號已更新。

## 安全規則

- repo 與網站是公開的:不能 commit token、密碼、帳密、TimeTree 行事曆網址或任何病人資料。
- 帳密功能只存在手機的 localStorage,不能改成上傳,也不能寫進 repo。
- `tools/schedule/work/` 與 `node_modules/` 不要 commit(已在 `.gitignore`)。

## 每月更新班表

使用者會說「我放了 X 月腎臟科6合1班表.pdf,幫我更新」,檔案通常在 `C:\Claude\APP\`。使用者常在同一天多次更新 PDF:開始前和推送前都要確認檔案修改時間,以最新一份為準,完成時告訴使用者用的是哪個時間的版本。只新增新月份,過去月份的 `months` 資料保留。

### 步驟

1. 第一次使用先安裝套件:`pip install -r tools/schedule/requirements.txt`
2. 產生頁面圖並逐頁看過,確認每頁是什麼表。頁序每個月不同(12 月:p1 晨會及科務活動、p2 腎超/會診/健診/備註、p3 復大查房、p4 值班表、p5 休假工作分配、p6 教學活動紀錄與教學門診名單;1 月同 11 月共 8 頁:p1 晨會、p2 注意事項、p3 腎超/會診/健診、p4 備註與休假、p5 復大查房、p6 值班表、p7 Cover 表、p8 教學活動紀錄)。
   ```
   python tools/schedule/render_pages.py "C:\Claude\APP\01月腎臟科6合1班表.pdf" 2027-01
   ```
3. 值班表、查房表、Cover 表抽出來是亂碼時(11 月、1 月都是),先跑 `python tools/schedule/fix_fonts.py <pdf> tools/schedule/work/fixed.pdf`,之後的解析改用 `fixed.pdf`。
   解析(輸出放 `tools/schedule/work/`):
   ```
   python tools/schedule/p4_oncall.py <pdf> <值班頁> 2027 1 tools/schedule/work/oncall.json
   python tools/schedule/p3_rounds.py <pdf> <查房頁> 2027 1 tools/schedule/work/rounds.json
   python tools/schedule/p2_tables.py <pdf> <腎超會診頁> <休假工作分配頁> 2027 1 tools/schedule/work/tables.json
   ```
   每支程式最後都會印「問題:」。不是「無」就對照頁面圖處理,不要硬寫。
4. 複製 `tools/schedule/months/2026-12.py` 成新月份(例 `months/2027-01.py`),依會議表、教學門診名單、p2 備註改寫 `MEETINGS`、`NOTICES`、`CONSULT_HELPER`、`ROUND_HELPER`、`WARD_CR`。
5. 寫入資料(同月份可重跑,會整段取代):`python tools/schedule/gen_month.py 2027-01 tools/schedule/work`
   使用者有給大內科班表 xlsx 時,先跑 `python tools/schedule/render_medicine.py <xlsx> 2027-01`,`gen_month.py` 會一起加上大內科卡片。
6. 測試(複製 `test_2027_01.js` 改預期值)、`sw.js` 加版、commit、push。
7. 雲端班表卡片:上個月的卡片在 1 號 07:30 後會自動隱藏。再上一個月以前的卡片和 `files/` 檔案,在下次更新時從 `cloud` 與 `files/` 移除。
8. 遇到沒看過的代號或不確定的規則,先問使用者。例:12 月值班表出現 A/A1、A/A2、A/S,使用者確認都算 A 班。

### 欄位規則(`months["YYYY-MM"]`)

- `meetings`:`{日: [{time, title, speaker, host, place}]}`,取自晨會及科務活動表。
  - 排除 CR teaching、教學門診、教學住診、病歷迴診。
  - 內科晨會全部要列,不論在 6F 或 12F。科務會議、資料庫會議、全院演講、重症照護進階課程、Seminar、3F 的 M&M、Journal reading、病理討論會都要列。
  - 標題去掉 `< >`。「超長期、14天再入院」與「輪訓醫師座談會」合併成一筆 11:30-12:30。主持人「學術CR-某某」照寫。
- `crNotices`:`{日: [{label, text}]}`,給病房CR(`wardCR`)在前一天的首頁「明日」看到,每則有複製鈕。
  - 範本全部在 `tools/schedule/schedule_lib.py`,逐字照使用者給的格式,空白也不要改。
  - 有範本的:CR teaching、Orientation、大內科晨會(每場內科晨會都要)、教學門診(參加人員只寫名字)、科務會議、Journal reading/M&M/Case conference 與其他 3F 晨會、超長期座談會。
  - 晨會Seminar 不要寫進來,首頁會依會議表自動產生。
- `vsDuty.echoAM`、`echoPM`、`health`:`{日: 姓名}`。`vsDuty.rounds`:`{日: [{shift, region, doctor, f?}]}`。
- `consult`(一般病房)、`consultICU`(全 ICU)、`licu`(整月一人是字串;月中換人是 `[{from, to, name}]`,例 1 月)。兩位醫師的格子寫「A/B*」。假日沒排的日子 App 會自動改顯示值班醫師。舊格式月份(內ICU/外ICU 依期間)改用 `icuMed`/`icuSurg` 的 `[{from, to, name}]`,不放 `consultICU`。
- `oncallB`:`{日: 姓名}`,取 B 班;沒有 B 班的日子取 A 班。值班卡片以每天 07:30 交接。
- `consultFx`:會診欄日期前有 F 的日子,`{日: [{where: "一般病房" 或 "ICU", vs}]}`。`consultHelper`:p2 備註「普通照會…(F2 某某 協助)」的期間。沒有 F 標記的月份給 `{}` 與 `[]`。
- `biopsy2`:p2 備註「切片 Renal Biopsy … (二線 某某)」的 `[{from, to, name}]`(months 檔 `BIOPSY2`)。`consultResident`:p2 備註「普通照會:R3 某某 (期間)」的住院醫師(months 檔 `CONSULT_RESIDENT`,沒有就給 `[]`)。`consultResidentOff`:`{日: [{name, type}]}`,gen_month 從 `cover` 的「某某(…)的普會」自動產生,type 是括號內文字(PM/Day/補休…,沒有括號算 Day)。
- `roundHelper`:p2 備註「復健大樓」。只負責特定日期的人用 `{days: [...]}` 寫在前面,整個月的用 `{from, to}`。查房日期前有 F 的那天由他代查。使用者口頭告知、PDF 還沒改的代查異動寫在 months 檔的 `ROUND_F_FIX`(重跑 gen_month 會套用);同一格印了兩位醫師、使用者確認後要拿掉的寫在 `ROUND_DROP`。
- `wardCR`:p2 備註「病房CR/PD/Portable Renal Echo」的人。
- `cover`:`{日: [{off, by}]}`。休假人員與 COVER 依順序一對一,保留 (Day)、(PM)、(補休)。HD/R3(或 HD/普會)列的「X→Y」寫成 off「X(…)的洗腎室」或「X(…)的普會」;「X→Y / Z」是 Y、Z 各一筆。Procedure 列不用,HD 標記不用管。
- `directory`:沿用上個月,並與值班表的代號、GSM 核對。許瑞廷的 GSM 在 PDF 上常印成「`0683」,正確是 10683。

### PDF 解析注意事項

- 文字層通常可以直接用。若抽出來是亂碼(CID 字型,例如 11 月和 1 月的值班表、查房表),用 `fix_fonts.py` 依 `font_map.json`(字型 → CID → 字)補回文字;它會印出還沒對照的 CID,看頁面圖認出後加進 `font_map.json`。沒看過的字型才手動整理。最後都要用「星期要對得上」「每班 4 區剛好各一位」「每天一位值班」和頁面圖交叉檢查。
- 合併儲存格要看框線判斷,`p3_rounds.py` 已處理。
- 兩格文字黏在一起(例如 12/1 的「多B+C」),`p4_oncall.py` 會用逐字元座標分開。

## 使用者定好的 UI 規則(修改時不要改壞)

- 下方分頁:首頁、To Do、臨床工作,主治醫師版多一個 VS Duty。
- 首頁 Cover 卡片(住院醫師版):
  - 「你今天要Cover某某喔! 辛苦了!」;同一人有多筆相同的休假只顯示一次。
  - 代查:「你今天要代查喔! 區域是 A班〈區域〉 醫師名」,醫師名可以點開帳密。
  - 幫忙會診(切片二線的總醫師;`consultHelper` 優先,否則 `biopsy2`;復健大樓交換日 `roundHelper` 兩人連切片二線一起對調):
    - 當期有普通照會住院醫師(`consultResident`):她休假那天「你今天要幫忙會診喔! (普通照會，楊舜如 Day off) 7張」;PM off(值班隔天)4張。
    - 當期沒有住院醫師:會診欄日期前有 F 那天「你今天要幫忙會診喔! (區域: ICU，傅崇銘醫師) 上限4張」(括號前半形空格、全形逗號、兩位醫師取第一位)。
- 臨床工作頁:最上方有今日/明日切換;順序是會診/值班/ICU/LICU(正方形)→ 腎超、班表(長條形,腎超上午/下午左右並排)→ 臨床幫手、醫師通訊錄(正方形)。
- 班表頁的復大分區:區域依字首上色(A 藍綠、B 琥珀、H 紫),醫師名用 `var(--text)`;F 顯示「代查」標籤;有 X 顯示「解釋CXR」;按鈕列依序「看看明天」「看看帳密」「看整月」。「看看帳密」「看整月」與點名字看帳密只在住院醫師版;點名字跳出的帳密視窗,名字旁顯示醫師代號(取自通訊錄)。「看整月」在下方展開當月月曆,用「代」標出自己要代查的日子(規則同首頁 Cover),用「換」標出復健大樓負責醫師交換的日子(`roundHelper` 的 `days` 那位與當期 `from/to` 那位不同人時,兩人都顯示),下面列明細。
- 臨床工作頁的「班表」長條卡片:標題文字置中。
- To Do:每筆有修改按鈕。復大查房快捷鈕兩列:第一列用「、」接(改DW to、L-Carnitine、Vena+LPR2U、鈣片),第二列用空格接(一盒、兩盒、1PC、2PC、TID)。
- 首頁最下方:「AI可能會犯錯，請依正式班表為準」與「Developed by Fellow 瑞廷」。

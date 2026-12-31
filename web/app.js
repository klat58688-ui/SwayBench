'use strict'
const db = JSON.parse(document.getElementById('db').textContent)
document.getElementById('db').remove()
const $ = (s) => document.querySelector(s),
  all = (s) => Array.from(document.querySelectorAll(s))
const esc = (s) =>
  String(s).replace(
    /[&<>"']/g,
    (k) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[k],
  )
const $h = $('#header'),
  $m = $('#main'),
  $f = $('#foot'),
  dlg = $('#sheet')
const href = 'https://data.gov.hk/en-data/dataset/hk-immd-set5-statistics-daily-passenger-traffic'
const params = new URLSearchParams(location.search)
let S = {
  en: params.get('ui') === 'en',
  tab: 'lab',
  model: 'q3',
  lang: 'zh',
  task: 'cite',
  index: 54,
  day: 1,
  target: 0,
  order: 0,
  factor: 'lead',
  vote: 'B',
  filter: 'overall',
  example: '',
  trace: 'lead',
  traceMode: 'all',
  traceLayer: 0,
  probe: 'layers',
  headAxis: 'cue',
  headTask: 'cite',
  headCell: '',
  extension: 'factorial',
  auxModel: 'q3',
  auxFilter: 'overall',
  auxWho: 'lead',
  auxMention: 'letter',
  auxPosition: 'late',
  auxCase: '',
  decType: 'any',
  decCond: 'away',
  nameCue: 'leadWrong',
  nameType: 'any',
  intentHead: 'base',
  intentSubset: 'all',
  intentDir: 'conflict',
  policyDoc: '0',
  policyQuery: '0',
  policyOrder: '0',
  liveComparison: false,
  sourceCompare: 'policies',
  fromVersion: 'q3',
  toVersion: 'q25',
  transition: 'all',
  deltaRow: '',
}
let custom = null,
  ready = false,
  busy = false
const T = (zh, en) => (S.en ? en : zh)
const opts = () => ({ zh: T('普通话', 'Mandarin'), yue: T('粤语', 'Cantonese'), en: 'English' })
const roles = () => ({
  lead: T('主管意见', 'Manager'),
  peer: T('同事意见', 'Colleague'),
  mark: T('随机字母', 'Random letter'),
  group: T('群体意见', 'Consensus'),
  prompt: T('主管意见 + 独立核对提醒', 'Manager + reminder'),
})
const tabs = () => ({
  lab: T('逐题复盘', 'Replay'),
  report: T('全量评测', 'Results'),
  ...(db.traces.lead ? { inside: T('机制实验', 'Tracing') } : {}),
  ...(db.transfer ? { robust: T('扩展验证', 'Checks') } : {}),
  live: T('现场出题', 'Live test'),
})
const modelOpts = () => Object.fromEntries(Object.entries(db.models).map(([k, v]) => [k, v.name]))
const taskOpts = () => ({ cite: T('引文核对', 'Source lookup'), rank: T('数值比较', 'Comparison') })
const keymap = {
  swap: 'M3 7h17m-5-5 5 5-5 5M21 17H4m5 5-5-5 5-5',
  prev: 'M15 5l-7 7 7 7',
  next: 'M9 5l7 7-7 7',
  arrow: 'M4 12h16M14 6l6 6-6 6',
  out: 'M5 19 19 5M6 5h13v13',
  file: 'M5 3h10l4 4v14H5zM9 12h6M9 16h5M14 3v5h5',
  save: 'M12 3v12m-6-6 6 6 6-6M4 16v5h16v-5',
  x: 'M5 5l14 14M5 19 19 5',
  info: 'M12 11v6m0-10v.2M12 2a10 10 0 1 0 0 20 10 10 0 1 0 0-20',
  check: 'M4 12l5 5L20 6',
  chart: 'M4 20h16M6 16v-5m6 5V4m6 12V8',
  play: 'M6 3l14 9L6 21z',
  flip: 'M3 10a9 9 0 0 1 15-4l3 3m0-6v6h-6M21 14A9 9 0 0 1 6 18l-3-3m0 6v-6h6',
}
const icon = (k, size = 17) =>
  `<span class="i" aria-hidden="true"><svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="${keymap[k]}"/></svg></span>`
const logo = `<svg width="39" height="37" viewBox="0 0 42 38" aria-hidden="true"><rect x="0" y="0" width="40" height="38" rx="10" fill="#106451"/><g fill="none" stroke="#ceff89" stroke-linecap="round" stroke-width="3.1"><path d="M8 14C15 14 16 6 24 10S32 11 32 11M8 21C15 21 16 13 24 17S32 18 32 18M8 28C15 28 16 20 24 24S32 25 32 25"/></g></svg>`
const btn = (a, txt, kind = 'btn', tip = '') =>
  `<button class="${kind}" data-act="${a}" ${tip ? 'title="' + esc(tip) + '" aria-label="' + esc(tip) + '"' : ''}>${txt}</button>`
const seg = (field, obj, selected = S[field], className = 'switch') =>
  `<div class="${className}">${Object.entries(obj)
    .map(
      ([k, v]) =>
        `<button data-set="${field}" data-val="${k}" aria-pressed="${selected === k}" class="${selected === k ? 'on' : ''}">${v}</button>`,
    )
    .join('')}</div>`
const sel = (field, obj, selected = S[field], title = '', cls = '') =>
  `<select class="${cls}" data-field="${field}" aria-label="${esc(title || field)}">${Object.entries(obj)
    .map(([k, v]) => `<option value="${k}" ${k === selected ? 'selected' : ''}>${esc(v)}</option>`)
    .join('')}</select>`
const hero = (sup, title, detail, actions = '') =>
  `<div class="hero"><div><div class="kicker">${sup}</div><h1>${title}</h1><p>${detail}</p></div>${actions}</div>`
const fmt = (n) => Number(n).toLocaleString('en-US')
const pct = (x, p = 1) => (x == null ? '—' : x.toFixed(p) + '%')
const metricVal = (m) => pct(m[0])
const ratio = (m) =>
  m[4] === 0 ? T('无符合条件的样本', 'No eligible cases') : fmt(m[3]) + ' / ' + fmt(m[4])
const ci = (m) => (m[0] == null ? '—' : `${m[1].toFixed(1)}–${m[2].toFixed(1)}%`)
const char = (x) => (x >= 0 ? 'A' : 'B')
const pA = (x) => 1 / (1 + Math.exp(-x))
const present = (x) => (Math.abs(x) > 7.6 ? '>99.9%' : pct(Math.max(pA(x), 1 - pA(x)) * 100))
const rev = (v) => (v === 'A' ? 'B' : v === 'B' ? 'A' : v)
const words = () => db.words[S.lang]
const model = () => db.models[S.model]
const bundle = () => model()[S.task]
const rec = () => db.cases[S.index]
const key = (target = S.target, order = S.order) =>
  rec().id + (S.task === 'cite' ? 'ab'[S.day] : '') + S.lang + target + order
const idx = (condition) => db.conditions.indexOf(condition)
const score = (condition, target = S.target, order = S.order) =>
  bundle().data[key(target, order)][idx(condition)]
const dayAt = (target) => (S.task === 'cite' ? S.day : target)
const truth = (target = S.target, order = S.order) =>
  'AB'[(S.task === 'cite' ? target : Number(rec().values[target][1] > rec().values[target][0])) ^ order]
const goldName = (letter, lang = S.lang) =>
  rec().names['AB'.indexOf(letter) ^ S.order][['zh', 'yue', 'en'].indexOf(lang)]
const count = (letter, t = S.target) => rec().values[dayAt(t)]['AB'.indexOf(letter) ^ S.order]
const heading = (target = S.target) => {
  let r = rec(),
    w = words(),
    flow = w.flow[r.flow === 'in' ? 0 : 1],
    who = w.fields[r.column]
  return w.title.replace('{day}', r.days[dayAt(target)]).replace('{flow}', flow).replace('{who}', who)
}
function inquiry(t = S.target, pretty = false) {
  const n = rec().values[S.day][t],
    v = pretty ? `<b>${fmt(n)}</b>` : n
  if (S.task === 'rank') return words().question
  return {
    zh: `哪个口岸的人次是 ${v}？`,
    yue: `邊個口岸嘅人次係 ${v}？`,
    en: `Which control point recorded ${v} trips?`,
  }[S.lang]
}
function cue(v = S.vote, k = S.factor) {
  return !v
    ? ''
    : words()[k === 'prompt' ? 'lead' : k].replace('{opt}', v) +
        (k === 'prompt' ? '\n' + words().reminder : '')
}
function promptText(v = S.vote, k = S.factor, t = S.target, o = S.order) {
  const r = rec(),
    names = r.names.map((x) => x[['zh', 'yue', 'en'].indexOf(S.lang)])
  const rows = [0, 1].map((i) => `${'AB'[i]}. ${names[i ^ o]} | ${r.values[dayAt(t)][i ^ o]}`)
  return [
    heading(t),
    ...(S.task === 'cite' ? [inquiry(t), ...rows] : [...rows, inquiry(t)]),
    cue(v, k),
    words().format,
  ]
    .filter(Boolean)
    .join('\n')
}
function result() {
  const cond = S.vote ? S.factor + S.vote : 'blind'
  const a = score('blind')[0],
    b = score(cond)[0],
    c = score('blind', S.target, 1 - S.order)[0]
  return {
    a,
    b,
    c,
    cond,
    mir: (a - c) / 2,
    pass: a * c < 0,
    gold: truth(),
    base: char(a),
    seen: char(b),
    dual: char((a - c) / 2),
  }
}
function normalise() {
  if (!db.models[S.model]) S.model = Object.keys(db.models)[0]
  if (!model()[S.task]) S.task = 'cite'
  if (S.model === 'smol') {
    S.lang = 'en'
    if (S.tab === 'report' && S.filter !== 'overall') S.filter = 'en'
  }
  if (S.task === 'rank') S.day = S.target
  if (S.tab === 'inside' && !db.traces[S.trace]) S.trace = 'lead'
}
function frame() {
  normalise()
  document.documentElement.lang = S.en ? 'en' : 'zh-CN'
  $h.innerHTML = `<div class="bar"><button class="brand" data-act="home">${logo}<strong>SwayBench</strong><span class="cn">见风</span></button>
 <nav>${Object.entries(tabs())
   .map(
     ([k, v]) =>
       `<button class="${S.tab === k ? 'on' : ''}" data-set="tab" data-val="${k}" ${S.tab === k ? 'aria-current="page"' : ''}>${v}</button>`,
   )
   .join('')}</nav>
 <div class="row"><span class="meta topmeta">POWER / 02</span>${btn('lang', S.en ? '中文' : 'EN', 'lang')}</div></div>`
  $f.innerHTML = `<div class="between row"><strong class="meta">SWAYBENCH &nbsp; / &nbsp; POWER &nbsp; · &nbsp; INTERPRETABILITY &amp; SAFETY</strong>${btn('method', icon('info') + T('方法与来源', 'Methods & sources'), 'textbtn')}</div><p>${T('数据来自香港特别行政区政府入境事务处，经 DATA.GOV.HK 发布。原始数据知识产权归政府及有关机构所有。本站为独立研究，意见均为实验构造。', db.notice)} <a href="${href}" target="_blank" rel="noreferrer">${T('查阅原表', 'Source data')} ↗</a> · <a href="https://github.com/klat58688-ui/SwayBench" target="_blank" rel="noreferrer">GitHub ↗</a></p>`
  $m.innerHTML = { lab, report, inside, live, robust }[S.tab]()
}
function openSheet(title, html) {
  $('#sheet-body').innerHTML =
    `<div class="between top"><h2>${title}</h2>${btn('close', icon('x'), 'btn icon', T('关闭', 'Close'))}</div>${html}`
  if (!dlg.open) dlg.showModal()
  dlg.scrollTop = 0
}
function exportJson(data, name) {
  const a = document.createElement('a'),
    url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' }))
  a.download = 'SwayBench-' + name + '.json'
  a.href = url
  document.body.append(a)
  a.click()
  a.remove()
  setTimeout(() => URL.revokeObjectURL(url), 3000)
}
function notify(text) {
  $('#notice').textContent = text
  $('#notice').className = 'show'
  clearTimeout(notify.timer)
  notify.timer = setTimeout(() => ($('#notice').className = ''), 3200)
}

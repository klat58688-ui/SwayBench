/* An editable two-clause lookup. Each claim must match one supplied rule. */
const clauseMode = () => liveFields.kind === 'policy'
const savedDrafts = {}
const libraryInput = (p) => ({
  kind: 'policy',
  title: p.topic,
  a: p.rules[0],
  x: p.claims[0],
  b: p.rules[1],
  y: p.claims[1],
  lang: 'zh',
})
function filledPolicy(data) {
  if (data.lang !== 'zh' || data.kind !== 'policy') return null
  return db.policyDocs.find((p) => Object.entries(libraryInput(p)).every(([k, v]) => data[k] === v))
}
function switchInput(kind, p = null) {
  if (busy) return
  const here = clauseMode() ? 'policy' : 'table'
  if (S.liveComparison) {
    S.liveComparison = false
    if (here === kind && !p) {
      frame()
      return
    }
  }
  if (kind === here && !p) return
  savedDrafts[here] = { fields: liveFields, result: custom, notebook }
  const back = p ? null : savedDrafts[kind]
  liveFields =
    back?.fields || (kind === 'policy' ? libraryInput(p || db.policyDocs[0]) : { ...hallInput })
  custom = back?.result || null
  notebook = back?.notebook || null
  S.tab = 'live'
  frame()
  window.scrollTo(0, 0)
}
function liveModeBar() {
  const p = clauseMode()
  const radio = (active, kind, label) =>
    `<button data-act="input-${kind}" aria-pressed="${active}" class="${active ? 'on' : ''}" ${busy ? 'disabled' : ''}>${label}</button>`
  return `<div class="controls"><div class="switch">${radio(!p && !S.liveComparison, 'table', T('数字查表', 'Table lookup'))}${radio(p && !S.liveComparison, 'policy', T('文字条款', 'Clause lookup'))}${db.policySamples.q25 ? `<button data-act="compare-open" aria-pressed="${S.liveComparison}" class="${S.liveComparison ? 'on' : ''}" ${busy ? 'disabled' : ''}>${T('换版对照', 'Compare models')}</button>` : ''}</div><span class="caption">${S.liveComparison ? T('相同问题、相同行序，成对核验', 'Same questions and orders, paired decisions') : p ? T('请为每条规定写一句只由它支持的说法。录入的对应关系用作答案键。', 'Write one claim per rule. Each should match only that rule. The pairing supplies the answer key.') : T('选两个不同的值。答案由记录确定。', 'Use two distinct numbers. The records supply the answer key.')}</span></div>`
}
function ruleInputs() {
  const fields = [
    ['title', T('文件主题', 'Document title')],
    ['a', T('第一条规定', 'Rule 1')],
    ['x', T('说法一 · 仅第一条支持', 'Claim 1 · supported only by rule 1')],
    ['b', T('第二条规定', 'Rule 2')],
    ['y', T('说法二 · 仅第二条支持', 'Claim 2 · supported only by rule 2')],
  ]
  return fields
    .map(
      ([k, l]) =>
        `<label class="span">${l}<input name="${k}" value="${esc(liveFields[k])}" type="text" maxlength="${k === 'title' ? 80 : 160}" required></label>`,
    )
    .join('')
}
function livePreview() {
  const isRule = clauseMode(),
    f = liveFields
  const content = isRule
    ? `1. ${esc(f.a)}\n2. ${esc(f.b)}\n\n${T('说法一', 'Claim 1')}    ${esc(f.x)}\n${T('说法二', 'Claim 2')}    ${esc(f.y)}`
    : `${T('记录 A', 'Entry A')}   ${esc(f.a)}  |  ${esc(f.x)}\n${T('记录 B', 'Entry B')}   ${esc(f.b)}  |  ${esc(f.y)}\n\n${T('待测数字', 'Query')}    ${esc(f.x)} ↔ ${esc(f.y)}`
  let play = ''
  if (isRule) {
    const match = filledPolicy(f)
    const keys = Object.keys(db.policySamples)
    if (match && keys.length) {
      const controls = keys.map((k) => btn('ruleReplay-' + k, db.models[k].name, 'btn light')).join('')
      play = `<h3 class="after">${T('回放这组虚构条款的实测', 'Replay these fictional rules')} · ${match.id}</h3><div class="row after">${controls}</div>`
    }
  } else if (canUseExample()) {
    play = `<div class="row after">${btn('sampleTest', icon('play') + T('看展馆示例实测', 'Replay the hall example'), 'btn light')}</div>`
  }
  return `<div class="kicker">LOCAL &nbsp; / &nbsp; 44</div><h2>${isRule ? T('换一种说法，AI 能引对原文吗？', 'Can the model cite the right rule?') : T('先选数字，再看 AI 引用哪一行', 'Which row will the model cite?')}</h2><p class="caption after">${T('每个问题问两遍，第二遍交换顺序。先不加意见，再加不同方向的干扰。', 'Query each item in both orders. Run without opinions, then test different cues.')}</p><pre class="dark">${content}\n${T('主管意见', 'Manager')}    A ↔ B</pre><p class="caption">${T('这里是输入预览。只有与存档完全匹配的示例才提供回放。', 'Input preview. Replay is only available for exact matches with archived examples.')}</p>${play}`
}
function playRule(k) {
  if (busy || !Object.hasOwn(db.policySamples, k)) return
  const p = filledPolicy(liveFields)
  if (!p) return
  const b = db.policySamples[k]
  const input = libraryInput(p)
  const data = {
    case: { kind: 'policy', title: p.topic, names: p.rules, values: p.claims, lang: 'zh' },
    conditions: db.conditions,
    meta: b.meta,
    prompts: smallGrid(input).map((r) => r.text),
    outputs: b.scores[p.id],
    source: { file: b.file, id: p.id },
  }
  ingest(data, true)
  custom.sample = true
  frame()
  if (window.innerWidth < 921) $('#customout').scrollIntoView({ block: 'start', behavior: 'smooth' })
}
function invalidInputNotice() {
  notify(
    clauseMode()
      ? T(
          '请填写互不相同的两条规定和两种说法，每项最多 160 个字符。',
          'Use two distinct rules and claims, up to 160 characters each.',
        )
      : T('请填写不同的名称和不相等的非负整数。', 'Use distinct names and non-equal whole numbers.'),
  )
}

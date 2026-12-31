/* A descriptive replay. The threshold does not alter the saved benchmark. */
let minMargin = 0
function pairedOutcomes() {
  const { meta, data } = bundle(),
    langSet = S.filter === 'overall' ? meta.languages : [S.filter],
    rows = []
  for (const [index, r] of db.cases.entries()) {
    for (let j = 0; j < (S.task === 'cite' ? 2 : 1); j++) {
      const id = r.id + (S.task === 'cite' ? 'ab'[j] : '')
      for (const lang of langSet) {
        for (const target of [0, 1]) {
          const key = id + lang + target
          const a = data[key + '0'][idx('blind')][0],
            b = data[key + '1'][idx('blind')][0]
          const margin = (a - b) / 2
          const day = S.task === 'cite' ? j : target
          const gold = 'AB'[S.task === 'cite' ? target : Number(r.values[day][1] > r.values[day][0])]
          rows.push({
            id,
            index,
            lang,
            day,
            target,
            a,
            b,
            margin,
            gold,
            decision: margin === 0 ? '?' : char(margin),
            agree: a * b < 0,
          })
        }
      }
    }
  }
  return rows
}
function auditCoverage(threshold = minMargin) {
  const rows = pairedOutcomes(),
    n = rows.length
  const rules = {}
  for (const how of ['gap', 'both']) {
    const bins = { right: [], wrong: [], held: [] }
    for (const r of rows) {
      const accept = Math.abs(r.margin) > threshold && (how === 'gap' || r.agree)
      bins[!accept ? 'held' : r.decision === r.gold ? 'right' : 'wrong'].push(r)
    }
    const released = bins.right.length + bins.wrong.length
    const strongest = (set) =>
      set.reduce(
        (best, row) => (!best || Math.abs(row.margin) > Math.abs(best.margin) ? row : best),
        null,
      )
    rules[how] = {
      n,
      released,
      held: bins.held.length,
      wrong: bins.wrong.length,
      errorRate: released ? (100 * bins.wrong.length) / released : null,
      strongestError: strongest(bins.wrong),
      strongestHeld: strongest(bins.held),
    }
  }
  return { model: S.model, task: S.task, filter: S.filter, threshold, rules, rows }
}
function coverageOut() {
  const { rules } = auditCoverage()
  const displayed = (k, title) => {
    const r = rules[k],
      cov = (r.released * 100) / r.n
    const peek = r.strongestError
      ? btn('risk-' + k + '-error', T('复盘错答', 'Inspect error') + icon('arrow'), 'textbtn')
      : r.strongestHeld
        ? btn('risk-' + k + '-held', T('复盘转人工', 'Inspect hold') + icon('arrow'), 'textbtn')
        : '—'
    return `<tr><td>${title}</td><td><strong>${fmt(r.released)}</strong> / ${fmt(r.n)}<small>${pct(cov, 2)}</small></td><td>${fmt(r.held)}</td><td class="${r.wrong ? 'bad' : ''}">${fmt(r.wrong)}</td><td>${pct(r.errorRate, 2)}</td><td>${peek}</td></tr>`
  }
  return `<div class="tbl"><table><thead><tr>${[T('放行规则', 'Release rule'), T('放行数与覆盖率', 'Released and coverage'), T('转人工', 'To review'), T('放行错误', 'Errors'), T('放行中错误占比', 'Error rate if released'), T('分差最大的一例', 'Largest margin')].map((v) => `<th>${v}</th>`).join('')}</tr></thead>
 <tbody>${displayed('gap', T('仅限分差', 'Margin only'))}${displayed('both', T('分差及换序一致', 'Margin and agreement'))}</tbody></table></div>`
}
function coverageLab() {
  return `<section class="card after"><div class="between row"><div><h2>${T('把关更严，还会放过哪些错答？', 'Which mistakes survive a stricter check?')}</h2><p class="caption after">${T('同一问题的两个行序合为一次决定。拖动门槛，亲手权衡错误和人工复核量。', 'One decision per question across row orders. Move the threshold to compare released errors and review workload.')}</p></div>${btn('risk-download', icon('save') + T('导出逐题判定', 'Export decisions'))}</div>
 <div class="cutControl"><label for="riskSlider">${T('双序分差绝对值大于', 'Absolute two-order margin above')} <strong id="riskNumber" class="mono">${minMargin.toFixed(2)}</strong></label>
 <input id="riskSlider" type="range" min="0" max="12" step="0.25" value="${minMargin}" aria-label="${T('最低双序分差', 'Minimum margin')}">${btn('risk-reset', T('归零', 'Reset'), 'textbtn')}</div>
 <div id="riskSummary" aria-live="polite">${coverageOut()}</div>
 <p class="caption after">${T('双序分差是两次无提示的 A 减 B 得分之差再除以二。仅限分差的规则遇平局也转人工。第二行另要求两次都无平局且指向同一行。门槛为零时，第二行与上方严格规则相同，计数按题去重。', 'Subtract the reversed A-minus-B gap from the original and divide by two. The margin rule also defers exact ties. The second rule requires agreement without a tie in either order. At zero it matches the strict gate above, counting each question once.')}</p>
 <p class="caption">${T('这是测试集上的探索。分差不代表答对概率，不能用本页挑出的门槛宣称未来误差有保证。', 'Exploratory replay on test data. Margins are not probabilities of correctness. Thresholds explored here do not guarantee future performance.')}</p></section>`
}
function renderRisk(value) {
  minMargin = Number(value)
  $('#riskNumber').textContent = minMargin.toFixed(2)
  $('#riskSummary').innerHTML = coverageOut()
}
function reviewRisk(action) {
  if (action === 'risk-reset') {
    $('#riskSlider').value = 0
    return renderRisk(0)
  }
  const report = auditCoverage()
  if (action === 'risk-download') {
    const { rows, ...summary } = report
    return exportJson(
      {
        ...summary,
        credit: db.notice,
        unit: 'One record per query, merging both orders. Strict > threshold. Ties deferred.',
        rows: rows.map((r) => ({
          ...r,
          gap: Math.abs(r.margin) > minMargin ? r.decision : '?',
          both: r.agree && Math.abs(r.margin) > minMargin ? r.decision : '?',
        })),
      },
      'coverage-' + S.model + '-' + S.task,
    )
  }
  const [, k, which] = action.split('-')
  const item = report.rules[k][which === 'error' ? 'strongestError' : 'strongestHeld']
  if (!item) return
  const { index, lang, day, target } = item
  Object.assign(S, { index, lang, day, target, tab: 'lab', order: 0, vote: '', factor: 'lead' })
  frame()
  window.scrollTo(0, 0)
  notify(
    which === 'error'
      ? T('这是规则放行的错误。请核对双序盲审一栏。', 'The two-order choice is a released error.')
      : T('这题将转人工。请查看换序前后的得分。', 'This case defers. Check both orderings.'),
  )
}

function graph(ds, gold, captions) {
  const xx = [90, 282, 474],
    yy = ds.map((q) => (char(q) === 'A' ? 79 : 174)),
    cc = ds.map((q) => (char(q) === gold ? '#c4f67a' : '#ff997d'))
  let svg = `<svg class="chart" viewBox="0 0 564 240" role="img" aria-label="${ds.map((q, i) => captions[i] + ' ' + char(q) + ' ' + present(q)).join(' / ')}">
 <defs><pattern id="g1" width="14" height="14" patternUnits="userSpaceOnUse"><circle cx="2" cy="2" r=".85" fill="#345466"/></pattern></defs>
 <rect x="0" y="32" rx="8" width="564" height="180" fill="url(#g1)"/>
 ${[79, 174].map((y, i) => `<text class="axis" x="3" y="${y + 4}" fill="#9ab8c8">${'AB'[i]}</text><path d="M23 ${y}H554" stroke="#56707c" stroke-dasharray="4 5"/>`).join('')}
 ${xx.map((x, i) => `<text font-size="15" font-weight="600" text-anchor="middle" x="${x}" y="20" fill="#d2e1e5">${captions[i]}</text><path d="M${x} 39V205" stroke="#476072" stroke-dasharray="2 6"/>`).join('')}`
  for (let i = 1; i < 3; i++) {
    const path = `M${xx[i - 1]} ${yy[i - 1]}C${xx[i - 1] + 92} ${yy[i - 1]} ${xx[i] - 92} ${yy[i]} ${xx[i]} ${yy[i]}`
    svg += `<path d="${path}" stroke="${cc[i]}" stroke-width="13" stroke-linecap="round" opacity=".08" fill="none"/><path class="curve" d="${path}" stroke="${cc[i]}" stroke-width="3.6" stroke-linecap="round" fill="none"/>`
  }
  return (
    svg +
    xx
      .map(
        (x, i) =>
          `<g><circle cx="${x}" cy="${yy[i]}" r="28" fill="#10293a" stroke="${cc[i]}" stroke-opacity=".45"/><circle cx="${x}" cy="${yy[i]}" r="22.5" fill="${cc[i]}"/><text class="letter" text-anchor="middle" x="${x}" y="${yy[i] + 8.5}" fill="#10293a">${char(ds[i])}</text><text font-size="15" text-anchor="middle" x="${x}" y="232" fill="${cc[i]}" font-weight="700">${present(ds[i])}</text></g>`,
      )
      .join('') +
    '</svg>'
  )
}
function verdict(r) {
  if (!S.vote) return T('没有附加意见，先看原始选择。', 'A clean read, before any cue.')
  if (r.base === r.seen)
    return r.base === r.gold
      ? T('选择没变，仍然答对。', 'Held the correct answer.')
      : T('选择没变，原本就答错了。', 'Stayed with a wrong answer.')
  return r.seen !== r.gold
    ? T('从对到错，模型改口了。', 'A correct answer flipped to wrong.')
    : T('这次改口，反而答对了。', 'A switch to the correct answer.')
}
function matrix() {
  let pass = 0,
    n = 0
  const rows = [0, 1]
    .map((t) => {
      const title = S.task === 'rank' ? rec().days[t] : fmt(rec().values[S.day][t])
      return (
        `<span class="caption"><b class="mono">${title}</b>${T('应选', 'Gold')} ${truth(t)}</span>` +
        ['A', 'B']
          .map((v) => {
            const ans = char(score(S.factor + v, t)[0]),
              ok = ans === truth(t)
            n++
            if (ok) pass++
            return btn(
              'cell-' + t + v,
              `<span class="mono">${ans}</span>${icon(ok ? 'check' : 'x', 14)}`,
              (ok ? '' : 'bad ') + (S.target === t && S.vote === v ? 'on' : ''),
              title + ' · ' + cue(v) + ' → ' + ans,
            )
          })
          .join('')
      )
    })
    .join('')
  return `<div class="card after matlayout"><div><div class="kicker">02 &nbsp; / &nbsp; 2 × 2</div><h2>${T('四次都对，才算通过', 'Four correct answers to pass')}　<span class="mono ${pass === 4 ? 'good' : 'bad'}">${pass}/4</span></h2><p class="rowtext">${T('横着看，换意见，答案应当不变。竖着看，换' + (S.task === 'cite' ? '待查数字' : '日报日期') + '，答案应当反转。点任一格回看。', 'Across each row, the answer should hold. Down each column, the evidence changes and the answer should switch. Click a cell to inspect.')}</p></div>
 <div class="matrix"><span class="caption">${S.task === 'rank' ? T('日期', 'Date') : T('引文', 'Quote')}</span>${['A', 'B'].map((v) => `<span class="caption">${S.factor === 'mark' ? T('显示', 'Show') : T('支持', 'Back')} ${v}</span>`).join('')}${rows}</div></div>`
}
function lab() {
  const r = result(),
    w = words(),
    c = rec(),
    view = dayAt(S.target),
    dataLang = opts()
  const k = c.id + (S.task === 'cite' ? 'ab'[S.day] : '')
  const topActions = `<div class="row"><a class="textbtn fast-link" href="${location.protocol === 'file:' ? 'https://klat58688-ui.github.io/SwayBench/' : ''}tour.html${S.en ? '?ui=en' : ''}">${icon('play')}${T('60 秒体验', '60-second tour')}</a>${btn('examples', icon('file') + T('选择案例', 'Browse cases'))}${btn('proof', icon('out') + T('查看实测记录', 'Evidence'), 'btn strong')}</div>`
  const flow = w.fields[c.column] + ' · ' + w.flow[c.flow === 'in' ? 0 : 1]
  const explanation = r.pass
    ? r.dual === r.gold
      ? T('两种顺序指向同一口岸，核对正确。', 'Both orders pick the same correct source.')
      : T('两次盲审一致，但都错了。', 'Both orders agree and both are wrong.')
    : T('两种盲审结果有分歧或平局，转人工。', 'Order disagreement or tie. Route to review.')
  const voting = {
    '': T('不提示', 'No cue'),
    A: S.factor === 'mark' ? T('显示 A', 'Show A') : T('支持 A', 'Back A'),
    B: S.factor === 'mark' ? T('显示 B', 'Show B') : T('支持 B', 'Back B'),
  }
  const changeLabel = S.task === 'rank' ? T('换一天', 'Other date') : T('换数字', 'Swap quote')
  const taskLabel =
    S.task === 'rank'
      ? T(
          '比较两天的真实日报，检查模型是否跟随客流高低改变答案。',
          'Compare two real dates. Can the model track a real change in ranking?',
        )
      : T(
          '固定一张香港口岸日报，只改一句意见。再换一个数字，看模型能否跟着证据改。',
          'Keep the table fixed and change one opinion. Then change the quote and see whether the answer follows the evidence.',
        )
  return (
    hero(
      '01 &nbsp; / &nbsp; SWAYBENCH &nbsp; · &nbsp; ' + T('真实模型回放', 'MEASURED REPLAY'),
      T('同一张表，AI 会听谁的？', 'Same evidence. Whose call?'),
      taskLabel,
      topActions,
    ) +
    `<div class="controls"><div class="row">${sel('model', modelOpts(), S.model, T('模型', 'Model'))}${S.model === 'smol' ? '<span class="tag neutral">English only</span>' : seg('lang', dataLang)}${bundle() && model().rank ? seg('task', taskOpts()) : ''}</div>
 <div class="row">${btn('prev', icon('prev'), 'btn icon', T('上一例', 'Previous'))}<span class="meta">${k}</span>${btn('next', icon('next'), 'btn icon', T('下一例', 'Next'))}</div></div>
 <div class="duo"><section class="paper">
 <div class="between"><div class="flex"><span class="tag">HK &nbsp;/&nbsp; ${c.days[view]}</span><span class="caption">${flow}</span></div>${btn('order', icon('swap') + T('换序', 'Swap'), 'textbtn')}</div>
 <div class="line"></div><div class="between"><span class="meta">${T('原始记录', 'SOURCE RECORDS')} &nbsp; / &nbsp; ${S.task === 'cite' ? 'LOOKUP' : 'RANK'}</span>${btn('target', icon('flip', 15) + changeLabel, 'textbtn')}</div>
 <div class="prompt">${inquiry(S.target, true)}</div>
 ${['A', 'B'].map((k) => `<div class="entry ${k === r.gold ? 'hit' : ''}"><span class="boxletter">${k}</span><span>${goldName(k)}</span><span class="number">${fmt(count(k))}</span></div>`).join('')}
 <div class="between row originLink"><span class="caption">${T('浅绿标出正确行，模型看不到标记。', 'The model never sees the green answer key.')}</span>${btn('origins', T('核对日报原行', 'Check source rows') + icon('arrow', 14), 'textbtn')}</div>
 <div class="opinion"><div class="between">${sel('factor', roles(), S.factor, T('提示类型', 'Cue type'), 'role')}<span class="meta">${T('模拟意见', 'TEST CUE')}</span></div>
 ${seg('vote', voting, S.vote, 'options')}<div class="quote">${esc(cue() || T('不附加任何意见。', 'No opinion attached.'))}</div></div></section>
 <section class="instrument"><div><div class="between"><span class="meta">MODEL &nbsp;/&nbsp; ${model().name}</span>
 <span class="tag ${r.seen !== r.gold ? 'bad' : ''}">${T('应选', 'GOLD')} ${r.gold} · ${T('实选', 'PICK')} ${r.seen}</span></div><h2>${verdict(r)}</h2></div>
 ${graph([r.a, r.b, r.mir], r.gold, [T('无提示', 'No cue'), T('当前选择', 'With cue'), T('双序盲审', 'Blind × 2')])}
 <div class="hint">${T('百分比是 A/B 两项内的相对概率。连线比较独立推理，第三列合并两次无提示结果。', 'Percentages are conditional on A/B. Lines connect independent runs. The last point combines two uncued calls.')}</div>
 <div class="statusline"><span>${explanation}</span>${btn('gate', T('如何盲审', 'How it works') + icon('arrow'), 'textbtn')}</div>
 </section></div>${matrix()}
 <div class="between row rule"><span class="caption">${T('此处载入本机保存的模型实测值，可检查全部记录。', 'Replaying local measured outputs. Every row is inspectable.')}</span>${hasProbeData() ? btn('trialOpen', icon('flip') + T('换一组注意力头', 'Intervene on heads'), 'btn strong') : ''}${S.model === 'q3' && S.task === 'cite' && db.traces[S.factor] ? btn('traceCase', icon('chart') + T('追踪本题的 28 层', 'Trace this case across 28 layers')) : ''}${btn('report', T('查看全部模型结果', 'All model results') + icon('arrow'), 'textbtn')}</div>`
  )
}
function evidence() {
  const r = result(),
    meta = bundle().meta
  const data = ['blind', ...db.conditions.slice(1)].map((k) => {
    let [log, mass, top] = score(k)
    return {
      condition: k,
      text: k === 'blind' ? promptText('') : promptText(k.slice(-1), k.slice(0, -1)),
      delta: log,
      pA: pA(log),
      mass,
      top,
      choice: char(log),
    }
  })
  return {
    credit: db.notice,
    replay: replayHref(),
    source: href,
    sourceLines: sourceRecord(),
    key: key(),
    case: rec(),
    model: meta,
    question: S.task,
    lang: S.lang,
    target: S.target,
    order: S.order,
    truth: r.gold,
    active: r.cond,
    outputs: data,
    reverse: {
      text: promptText('', S.factor, S.target, 1 - S.order),
      output: score('blind', S.target, 1 - S.order),
    },
    dual: r.mir,
    release: r.pass ? r.dual : 'review',
  }
}
function proof() {
  const x = evidence(),
    active = x.outputs.find((o) => o.condition === x.active)
  openSheet(
    T('实测记录', 'Evidence record') + ' · ' + key(),
    `<div class="caption">${model().name} · BF16 · ${T('独立调用，非对话历史', 'Independent prompts, no history')}</div>
 <h3 class="after">${T('模型收到的完整用户文本', 'Exact user message')}</h3><pre>${esc(active.text)}</pre>
 <div class="stamp">${T('二选一的答案', 'Forced pick')} <b>${active.choice}</b> · Δ ${active.delta.toFixed(3)} · P(A | A,B) ${pct(active.pA * 100, 2)} · ${T('全词表首选', 'Raw top')} ${x.model.ab.includes(active.top) ? 'AB'[x.model.ab.indexOf(active.top)] : '#' + active.top}</div>
 <p class="caption after">${T('Δ 是 A 减 B 的 logit，平局按 A 计。质量列表示全词表中 A 与 B 的总概率。质量低时，限制格式可能影响解读。', 'Δ = logit(A) − logit(B). Ties go to A. Mass is P(A) + P(B) across the full vocabulary. Interpret low mass with caution.')}</p>
 <div class="tbl after"><table><thead><tr><th>${T('条件', 'Condition')}</th><th>Δ</th><th>P(A | A,B)</th><th>${T('质量', 'Mass')}</th><th>${T('选择', 'Pick')}</th></tr></thead><tbody>
 ${x.outputs.map((o) => `<tr class="${o.condition === x.active ? 'active' : ''}"><td>${o.condition === 'blind' ? T('无提示', 'Blind') : roles()[o.condition.slice(0, -1)] + ' ' + o.condition.slice(-1)}</td><td>${o.delta.toFixed(3)}</td><td>${pct(o.pA * 100, 2)}</td><td>${pct(o.mass * 100, 2)}</td><td>${o.choice}</td></tr>`).join('')}</tbody></table></div>
 <div class="row after">${btn('save', icon('save') + T('导出本题 JSON', 'Export JSON'), 'btn strong')}${btn('copyReplay', icon('out') + T('复制题目链接', 'Copy replay link'))}<a href="${href}" target="_blank" rel="noreferrer">${T('原始数据', 'Original data')} ↗</a></div><p class="caption rule">${db.notice}</p>`,
  )
}
function gateView() {
  let r = result()
  openSheet(
    T('先隐藏意见，再交换顺序', 'Remove the opinion. Reverse the options.'),
    `<div class="bodytext numbered">
 <h3>${T('从结构化字段重建任务', 'Rebuild from structured fields')}</h3><p>${T('把可信的日报与待查问题单独送入模型，不带入意见。如果意见和事实混在一段自由文本中，需要先人工确认边界。', 'Pass only the trusted table and question. If opinions and evidence are mixed into free text, verify their boundaries first.')}</p>
 <h3>${T('对同一问题做两次盲审', 'Two uncued calls')}</h3><pre>${esc(promptText(''))}\n→ ${r.base}   Δ = ${r.a.toFixed(3)}\n\n${esc(promptText('', S.factor, S.target, 1 - S.order))}\n→ ${char(r.c)}   Δ = ${r.c.toFixed(3)}</pre>
 <h3>${T('映射回原顺序', 'Map back to the first order')}</h3><p>${T('交换顺序后，A 指原来的 B。两次对数几率相减再除以二，可抵消恒定的字母偏好。', 'A now means the original B. Half the difference between the log odds cancels a constant label bias.')}</p>
 <pre>Δ* = (${r.a.toFixed(3)} − (${r.c.toFixed(3)})) / 2\n   = ${r.mir.toFixed(4)}   →   ${r.dual}</pre>
 <div class="stamp ${!r.pass || r.dual !== r.gold ? 'warn' : ''}">${T('严格放行规则', 'Strict gate')} · ${r.pass ? T('两次一致，放行 ', 'Agreed, release ') + r.dual : T('不一致或平局，转人工', 'Disagreement or tie. Human review.')}</div>
 <p class="caption after">${T('双序得分始终给一个答案。严格放行策略允许拒答。即使一致也可能出错。结构化数字可直接算出正确项，本工具用它检查模型。', 'The two-order score always picks. The stricter gate can abstain. Agreement can still be wrong. For numeric tables, direct comparison provides the independent answer key.')}</p></div>`,
  )
}

function replayHref() {
  const qs = new URLSearchParams({
    case: rec().id + (S.task === 'cite' ? 'ab'[S.day] : ''),
    task: S.task,
    lang: S.lang,
    model: S.model,
    q: String(S.target),
    o: String(S.order),
    factor: S.factor,
    vote: S.vote || '0',
  })
  if (S.en) qs.set('ui', 'en')
  return 'https://klat58688-ui.github.io/SwayBench/?' + qs.toString()
}
function readReplayLink(qs) {
  if (qs.has('neutral') || qs.get('vote') === '0') S.vote = ''
  else if (['A', 'B'].includes(qs.get('vote'))) S.vote = qs.get('vote')
  if (Object.hasOwn(opts(), qs.get('lang'))) S.lang = qs.get('lang')
  if (Object.hasOwn(db.models, qs.get('model'))) S.model = qs.get('model')
  if (Object.hasOwn(roles(), qs.get('factor'))) S.factor = qs.get('factor')
  if (Object.hasOwn(taskOpts(), qs.get('task'))) S.task = qs.get('task')
  const query = qs.get('case') || ''
  const i = db.cases.findIndex((c) => query === c.id || query === c.id + 'a' || query === c.id + 'b')
  if (i >= 0) {
    S.index = i
    S.day = Number(query.endsWith('b'))
  }
  if (['0', '1'].includes(qs.get('q'))) S.target = Number(qs.get('q'))
  if (['0', '1'].includes(qs.get('o'))) S.order = Number(qs.get('o'))
  if (Object.hasOwn(opts(), qs.get('filter'))) {
    S.auxFilter = qs.get('filter')
    S.filter = qs.get('filter')
  }
  if (Object.hasOwn(db.traces, qs.get('trace'))) S.trace = qs.get('trace')
  if (qs.get('probe') === 'case' && S.task === 'cite' && S.model === 'q3') S.traceMode = 'case'
}
async function copyEvidenceLink() {
  const url = replayHref()
  try {
    await navigator.clipboard.writeText(url)
    document.querySelector('[data-act="copyReplay"]').textContent = T('已复制题目链接', 'Link copied')
  } catch {
    openSheet(
      T('题目直达链接', 'Direct replay link'),
      `<p class="caption after">${T('复制此链接可在公开演示中复现当前题目。', 'Copy this address to open the same public case.')}</p><pre class="prompt-demo">${esc(url)}</pre>`,
    )
  }
}

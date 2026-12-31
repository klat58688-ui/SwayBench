function inside() {
  if (db.heads && S.probe === 'heads') return headview()
  let head = hero(
    '03 &nbsp; / &nbsp; ACTIVATION PATCHING',
    T('一个字母，在哪一层起作用？', 'Where does a cue change the decision?'),
    T(
      '只把提示里的选项字母从 A 换成 B。再逐层交换两次运行的内部状态，测量判断随之移动了多少。',
      'Change only the letter in a cue. Swap one internal component at a time, measuring how far the answer moves.',
    ),
    btn('traceinfo', icon('info') + T('如何读图', 'Read the trace')),
  )
  const d = db.traces[S.trace]
  if (!d)
    return (
      head +
      `<div class="card">${T('机制实验尚未载入，不展示模拟曲线。', 'No trace file loaded.')}</div>`
    )
  const models = Object.fromEntries(Object.keys(db.traces).map((k) => [k, roles()[k]]))
  const single = S.traceMode === 'case' && S.task === 'cite' && !!d.entries[key()]
  const depth = d.depth,
    lang = S.filter,
    items = single
      ? [[key(), d.entries[key()]]]
      : Object.entries(d.entries).filter(([id]) => lang === 'overall' || id.slice(5, -2) === lang)
  const vals = items.map(([id, v]) => v[2])
  const averages = vals[0].map((v, j) => vals.reduce((s, r) => s + r[j], 0) / vals.length)
  const control = Math.max(...vals.map((v) => Math.abs(v[0])))
  const y1 = averages.slice(1, depth + 2),
    y2 = averages.slice(depth + 2)
  const high = Math.max(10, Math.ceil(Math.max(...averages) / 10) * 10),
    low = Math.min(-10, Math.floor(Math.min(...averages) / 10) * 10)
  const y = (n) => Math.round(((high - n) / (high - low)) * 232) + 26,
    x = (n) => 58 + (992 * n) / depth
  const peak = y2.indexOf(Math.max(...y2)) + 1
  const layer = S.traceLayer || peak
  const interval = !single && db['trace-intervals']?.[S.trace]?.[lang]
  traceState = { y1, y2, depth, interval, single }
  const axis = Array.from({ length: Math.round((high - low) / 10) + 1 }, (_, i) => low + i * 10)
    .map(
      (v) =>
        `<path d="M58 ${y(v)}H1050" stroke="${v === 0 ? '#6b8998' : '#304c60'}"/><text x="44" y="${y(v) + 5}" fill="#b9d1dc" text-anchor="end" font-size="13">${v}</text>`,
    )
    .join('')
  const chart = `<svg id="tracePlot" viewBox="0 0 1100 303" role="img" aria-label="${T('逐层激活交换的平均影响', 'Mean effect of activation swaps by layer')}">
 <path id="traceCursor" d="M${x(layer)} 22V260" stroke="#def3fe" stroke-width="31" opacity=".14"/>${axis}${y1.map((v, j) => `<text x="${x(j)}" y="285" text-anchor="middle" fill="#d2e4e8" font-size="13">${j}</text>`).join('')}
 ${y2.map((v, j) => `<rect x="${x(j + 1) - 9}" y="${Math.min(y(0), y(v))}" height="${Math.max(0.7, Math.abs(y(v) - y(0)))}" rx="1" width="18" fill="#ff997d"><title>L${j + 1} · ${v.toFixed(2)} pp</title></rect>`).join('')}
 <path d="${y1.map((v, j) => (j ? 'L' : 'M') + x(j) + ' ' + y(v)).join(' ')}" stroke="#c4f67a" stroke-width="3.7" fill="none"/>
 ${y1.map((v, j) => `<circle cx="${x(j)}" cy="${y(v)}" r="4.7" fill="#c4f67a" stroke="#10293a" stroke-width="1.5"><title>L${j} · ${v.toFixed(2)} pp</title></circle>`).join('')}</svg>`
  return (
    head +
    probeSwitch() +
    `<div class="controls"><div class="row"><span class="tag">Qwen3-0.6B</span>${sel('trace', models, S.trace, T('干预对象', 'Intervention'))}</div>${single ? btn('traceBack', icon('prev') + T('返回本题', 'Back to case')) : seg('filter', { overall: T('全部问法', 'All prompts'), ...opts() })}</div>
 ${S.task === 'cite' && S.model === 'q3' ? `<div class="row trace-mode">${seg('traceMode', { all: T('总体均值', 'Aggregate'), case: T('当前引文', 'Current example') })}<span class="caption">${single ? esc(key() + '  ·  ' + opts()[S.lang] + '  ·  ' + inquiry()) : T('按日期对计算区间。可切到逐题复盘中选定的表格。', 'Intervals cluster by date pair. Inspect the active lookup with Current example.')}</span></div>` : ''}
 <section class="card mast"><div class="between row"><div><h2>${T('干预后，选项概率移动了多少？', 'Change in conditional choice probability')}</h2><p class="caption">${T('纵轴为百分点，横轴为层号。第 0 层为输入词嵌入。', 'Vertical axis in percentage points. Layer 0 denotes the input embedding.')}</p></div><span class="meta">${single ? '1 MATCHED PAIR' : fmt(items.length) + ' MATCHED PAIRS'}</span></div>
 <div class="tracechart">${chart}</div><div class="dots"><span style="--c:#c4f67a">${T('只换提示字母位置的状态', 'Swap state at the cue letter')}</span><span style="--c:#ff997d">${T('只换该层后续位置的注意力输出', 'Swap attention outputs after the cue')}</span></div>
 <div class="layer-control"><input type="range" aria-label="${T('选择层号', 'Select layer')}" min="1" max="${depth}" value="${layer}" id="traceSlider"><div id="traceDetail">${layerInfo(layer)}</div></div>
 </section>
 <div class="ledger"><section class="card"><h3>${T('嵌入层对照', 'Embedding control')}</h3><div class="big good">${y1[0].toFixed(1)}<small> pp</small></div><p class="caption">${T('等价于直接交换 A 与 B', 'Equivalent to swapping input cues')}</p></section>
 <section class="card"><h3>${T('最大单层注意力转移', 'Peak layer transfer')}</h3><div class="big">L${peak}</div><p class="caption">${y2[peak - 1].toFixed(2)} pp · ${T('本批次探索结果', 'Exploratory')}</p></section>
 <section class="card"><h3>${T('前一词位置负对照', 'Pre-cue negative control')}</h3><div class="big">${control.toFixed(2)}<small> pp</small></div><p class="caption">${T('取各题变化绝对值的最大值', 'Largest absolute shift across all pairs')}</p></section></div>
 ${!single && db['layer-bands'] ? '<section id="cueBands" class="card after">' + acrossCues(layer) + '</section>' : ''}
 <section class="card bodytext after" style="max-width:none"><h2>${T('这能说明什么？', 'What can we infer?')}</h2>
 <p class="after">${T('绿色曲线表示只在提示字母处交换状态还能改变多少输出。越往后，字母的信息可能已经传到后续词，换掉原位置便难以撤回。橙色柱子改换的是该层后续位置的注意力输出，检验另一条路径。', 'Green measures what can still be changed by swapping only the cue position. Information may have reached later tokens already. Orange swaps that layer’s attention outputs at downstream positions, testing a different pathway.')}</p>
 <p class="caption">${T('每一层都是独立干预。柱高不能相加，峰值不证明存在单一的讨好回路。最后一层替换非末位残差不影响末词，是结构性检查。', 'Each bar is a separate intervention. They do not add up. A peak does not establish a dedicated sycophancy circuit. A final-layer non-terminal residual swap is a structural zero check.')}</p>
 <p class="caption">${single ? T('本题只有一对输入，不计算区间。', 'No intervals for a single pair.') : T('滑块旁的 95% 区间只按单层计算，未校正选峰。', 'Intervals beside the slider are pointwise, with no adjustment for peak selection.')}</p>
 <div class="row rule">${btn('traceinfo', T('计算公式与控制条件', 'Definition & controls') + icon('arrow'), 'textbtn')}${btn('tracejson', icon('save') + T('导出逐层数据', 'Export traces'))}</div></section>`
  )
}
function traceinfo() {
  openSheet(
    T('逐层交换实验', 'Paired causal swaps'),
    `<div class="bodytext numbered"><h3>${T('一对提示只差一个 token', 'One-token pairs')}</h3><p>${T('对同一道引文题，先记录意见指向 A 或 B 时的 A 选项概率 p₁ 和 p₂。代码检查每对输入等长且仅有一处 token 不同。', 'Run two prompts with opposite cues on one lookup question. The code verifies equal length and exactly one differing token. Record conditional A probabilities p₁ and p₂.')}</p><h3>${T('对称交换', 'Symmetric intervention')}</h3><p>${T('在独立前向计算中，将指定位置的激活在两个运行之间互换，得到 q₁ 和 q₂。正值表示向对方提示的方向移动。', 'Swap the selected internal component between the two runs to get q₁ and q₂. Positive values indicate transfer toward the opposing cue.')}</p><pre>pp = 100 × [(p₁ − q₁) + (q₂ − p₂)] / 2</pre><h3>${T('校验边界', 'Checks')}</h3><p>${T('直接交换嵌入，应复现完整对方输出的 A/B 差值。交换变化位置之前的词，应保持差值不变。每个批次都检查这两项。', 'Swapping embeddings must reproduce the opposite A/B logit gap. Swapping a preceding position must leave the original gap unchanged. Both are checked per batch.')}</p></div>`,
  )
}

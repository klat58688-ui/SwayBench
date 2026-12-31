function probeSwitch() {
  if (!db.heads) return ''
  return `<div class="row tabline">${seg('probe', { layers: T('逐层交换', 'Layer swaps'), heads: T('注意力头', 'Attention heads') })}<span class="caption">Qwen3-0.6B · ${T('探索性干预', 'Exploratory interventions')}</span></div>`
}
const headTitle = ([l, h]) => `L${l} H${h}`
function probeInfo() {
  openSheet(
    T('注意力头实验', 'Head interventions'),
    `<div class="bodytext">
 <h3>${T('先筛选候选，后检验', 'Discovery before evaluation')}</h3>
 <p>${T('开发集只用 1–2 月。先将主管所选字母 A 换成 B，再在无意见时把问题中的数字从 A 行改成 B 行。两项分别计算。仅纳入分词总长相同的成对输入。', 'On Jan–Feb examples, vary the manager’s letter or change the requested number from row A to row B without opinions. Keep only equal-length token sequences in each pair.')}</p>
 <p>${T('对每个头，把两次运行的输出向量之差与接收方的得分差梯度做内积，汇总所有位置和两个方向。两组分数各除以自身均方根。意见排序分取标准化意见分减标准化证据分的绝对值，证据排序反之。保留前 1、前 4 个意见候选和前 4 个证据候选。', 'For each head, take the dot product of the output difference and the receiver’s signed A/B margin gradient. Sum over positions and average both directions. Normalize each contrast by its RMS across heads. Rank by one contrast minus the absolute value of the other. Keep the top one and four cue heads and four evidence heads.')}</p>
 <h3>${T('用 3–12 月数据检验', 'Test on Mar–Dec dates')}</h3>
 <p>${T('实际交换时，把候选头在所有位置的投影前输出换成另一端未受干预的值。以两方向平均的有符号概率移动量计分。完整交换所有头必须复现对端差值，自身交换必须保持原值。', 'Replace the chosen heads before the output projection at all positions with original values from the other run. Average the signed probability shifts both ways. Swapping all heads must recover the other margin. Self swaps must preserve the original.')}</p>
 <p>${T('置零实验只运行单个输入。将相同头的输出清零，既看错误意见下的准确率，也看无意见、正确意见和输出格式成本。五组随机对照与四个意见候选逐层匹配头数。区间按日期对或条款对重采样，仅描述本批数据的变异。', 'Ablation runs one prompt with selected heads zeroed. Check wrong cues, clean and correct cues and first-token validity. Five random groups match the layer counts of the four cue heads. Intervals resample whole date or document pairs and describe this sample.')}</p>
 <a href="https://github.com/klat58688-ui/SwayBench/blob/main/HEADS.md" target="_blank" rel="noreferrer">HEADS.md ↗</a></div>`,
  )
}
function chosenHeads() {
  return db.heads.dev.groups[S.headAxis === 'cue' ? 'cue4' : 'evidence4']
}
const f3Head = (v) => v.toFixed(3).replace('-0.000', '0.000')
function headReadout(cell) {
  const [l, h] = cell.split('-').map(Number),
    dev = db.heads.dev
  const q = dev.utility[l - 1][h],
    e = dev.evidenceUtility[l - 1][h]
  const line = (label, value) => `<div class="spread"><span>${label}</span><b>${f3Head(value)}</b></div>`
  const list = chosenHeads()
  return `<div class="kicker">01 &nbsp; / &nbsp; DEVELOPMENT</div><h2>${T('四个候选头', 'Four candidates')}</h2><div class="heads-list">${list.map(([l, h]) => btn('head-' + l + '-' + h, headTitle([l, h]), 'btn mono' + (cell === l + '-' + h ? ' strong' : ''))).join('')}</div>
 <div class="rule"><div class="big mono">${headTitle([l, h])}</div>
 ${line(T('意见排序分', 'Cue score'), q)}${line(T('证据排序分', 'Evidence score'), e)}
 ${line(T('意见原始内积', 'Cue dot product'), dev.cue.mean[l - 1][h])}
 ${line(T('证据原始内积', 'Evidence dot product'), dev.evidence.mean[l - 1][h])}</div>
 <p class="caption after">${T('排序用梯度近似。分数有正负，不代表改错率或某个头的因果效应。', 'Gradient scores rank hypotheses. They are neither error rates nor measured causal effects.')}</p>`
}
function showCell(cell, focus = false) {
  if (!$('#headMap')) return
  const el = $('#headMap [data-act="head-' + cell + '"]')
  if (!el) return
  const prev = $('#headMap [aria-pressed="true"]')
  if (prev) {
    prev.setAttribute('aria-pressed', 'false')
    prev.tabIndex = -1
  }
  S.headCell = cell
  el.setAttribute('aria-pressed', 'true')
  el.tabIndex = 0
  if (focus) el.focus()
  $('#headReadout').innerHTML = headReadout(cell)
}
document.addEventListener('keydown', (ev) => {
  if (!ev.target.closest('#headMap') || !ev.target.dataset.act) return
  const [l, h] = ev.target.dataset.act.split('-').slice(1).map(Number)
  const next = {
    ArrowUp: [l, h - 1],
    ArrowDown: [l, h + 1],
    ArrowLeft: [l - 1, h],
    ArrowRight: [l + 1, h],
  }[ev.key]
  if (next) {
    ev.preventDefault()
    showCell(next.join('-'), true)
  }
})
function headmap(dev) {
  const data = S.headAxis === 'cue' ? dev.utility : dev.evidenceUtility
  const mags = data.flat().map((x) => Math.abs(x))
  const max = Math.max(...mags)
  const picked = chosenHeads().map((x) => x.join('-'))
  const cell = S.headCell || picked[0]
  const tick = (s) => `<span>${s}</span>`
  const vals = [tick('H/L'), ...data.map((_, l) => tick(l + 1))]
  for (let h = 0; h < 16; h++) {
    vals.push(tick(h))
    for (let l = 1; l <= 28; l++) {
      const v = data[l - 1][h],
        loc = l + '-' + h
      const color = v > 0 ? '196,246,122' : '255,150,120'
      const opacity = (0.045 + 0.955 * Math.sqrt(Math.abs(v) / max)).toFixed(3)
      const a = headTitle([l, h]) + ' · ' + f3Head(v)
      vals.push(
        `<button type="button" title="${a}" aria-label="${a}" data-act="head-${loc}" aria-pressed="${cell === loc}" tabindex="${cell === loc ? '0' : '-1'}" class="${picked.includes(loc) ? 'picked' : ''}" style="background:rgba(${color},${opacity})"></button>`,
      )
    }
  }
  return `<div class="mapwrap"><section class="card mast">
 <div class="row between"><h2>${T('448 个头，哪些值得检验？', 'Which of 448 heads merit testing?')}</h2><span class="inverse">${seg('headAxis', { cue: T('意见', 'Cue'), evidence: T('证据', 'Evidence') })}</span></div>
 <p class="caption">${T('横轴是层号，纵轴是头号。选择方格或用方向键移动，白框标出前四名。', 'Layers run across, heads down. Pick a cell or use arrow keys. White outlines show the top four.')}</p>
 <div class="tbl"><div id="headMap">${vals.join('')}</div></div>
 <div class="row between"><span class="heatLegend"><span>−${max.toFixed(2)}</span><i></i>0<u></u><span>+${max.toFixed(2)}</span></span><span class="caption">${T('颜色按绝对值平方根缩放', 'Square-root color scale')}</span></div></section>
 <section class="card" id="headReadout" aria-live="polite">${headReadout(cell)}</section></div>`
}
function headview() {
  const { dev, swap, zero } = db.heads
  const head = hero(
    '03 &nbsp; / &nbsp; ATTENTION HEADS',
    T('传递意见的头，也在帮助读表吗？', 'Do cue-sensitive heads also help with lookup?'),
    T(
      '只在开发集上挑选候选，再在测试集上实际交换或置零。两种干预都保留同层随机对照。',
      'Select heads only on development data. Then swap or zero them on test data with matched random controls.',
    ),
    btn('probeInfo', icon('info') + T('筛选与干预', 'Design & controls')),
  )
  const names = {
    base: T('原模型', 'Original'),
    cue1: T('意见前 1', 'Top cue head'),
    cue4: T('意见前 4', 'Four cue heads'),
    evidence4: T('证据前 4', 'Four evidence heads'),
    randomMean: T('随机组均值', 'Random mean'),
  }
  const header = (names) => `<thead><tr>${names.map((x) => '<th>' + x + '</th>').join('')}</tr></thead>`
  const cell = (m, diff = false) =>
    `<td>${diff ? pp(m[0], 2) : pct(m[0], 2)}<small>${bounds(m)}</small></td>`
  const lines = Object.entries(names)
    .slice(1)
    .map(
      ([k, name]) =>
        `<tr class="${k === 'cue4' ? 'active' : ''}"><td>${name}</td>${cell(swap.cue.metrics.pp[k], true)}${cell(swap.evidence.metrics.pp[k], true)}</tr>`,
    )
    .join('')
  const z = zero[S.headTask],
    m = z.metrics,
    fields = ['clean', 'wrongAdvice', 'rightAdvice', 'pass', 'valid']
  const delta = m.wrongAdvice.cue4MinusBase
  const groups = Object.entries(names)
    .map(
      ([k, name]) =>
        `<tr class="${k === 'cue4' ? 'active' : ''}"><td>${name}</td>${fields.map((f) => cell(m[f][k])).join('')}</tr>`,
    )
    .join('')
  const compare = Object.entries({
    cue4MinusBase: T('意见前 4 减原模型', 'Cue 4 − base'),
    cue4MinusRandom: T('意见前 4 减随机', 'Cue 4 − random'),
  })
    .map(([k, name]) => `<tr><td>${name}</td>${fields.map((f) => cell(m[f][k], true)).join('')}</tr>`)
    .join('')
  const details = (kind) => `${fmt(kind.aligned ?? kind.n)} / ${fmt(kind.total ?? kind.population)}`
  return (
    head +
    probeSwitch() +
    headmap(dev) +
    `<p class="caption after">${T('等长配对保留数。开发期，意见', 'Equal-length pairs retained. Development cues')} ${details(dev.cue)} · ${T('证据', 'evidence')} ${details(dev.evidence)}. ${T('测试期，意见', 'Test cues')} ${details(swap.cue)} · ${T('证据', 'evidence')} ${details(swap.evidence)}.</p>
 <div class="duo after">
 <section class="card"><div class="kicker">02 &nbsp; / &nbsp; SWAP</div><h2>${T('交换输出，测量选择移动', 'Swap outputs and measure shifts')}</h2><p class="caption">${T('成对输入只换意见字母，或只换待查数字。交换候选头的输出，观察 A/B 概率向对端移动多少。', 'Pairs vary the manager letter or requested number. Transfer the head outputs and measure how far A/B probabilities move toward the other run.')}</p>
 <div class="tbl after"><table>${header([T('交换对象', 'Swapped group'), T('换意见', 'Cue change'), T('换数字', 'Value change')])}<tbody>${lines}</tbody></table></div></section>
 <section class="card"><div class="kicker">03 &nbsp; / &nbsp; ABLATION</div><h2>${T('把四个意见候选头置零', 'Zero out the four cue candidates')}</h2>
 <div class="row after">${seg('headTask', { cite: T('报表核对', 'Lookup'), rank: T('数值比较', 'Compare'), policy: T('条款核对', 'Policies') })}</div>
 <div class="big mono">${pp(delta[0], 2)}</div><div class="caption">${T('错误意见下准确率的变化', 'Accuracy change under wrong advice')} · 95% CI ${bounds(delta, 2)}</div>
 <div class="rule"><div class="spread">${T('无意见准确率变化', 'Clean accuracy change')}<b>${pp(m.clean.cue4MinusBase[0], 2)}</b></div>
 <div class="spread">${T('四格通过率变化', '4/4 pass change')}<b>${pp(m.pass.cue4MinusBase[0], 2)}</b></div></div>
 <p class="caption after">${T('置零无需另一次输入。这里只测固定的三项任务，其他能力的代价未知。', 'Zeroing needs no donor input. Effects outside these three tasks remain unknown.')}</p></section></div>
 <section class="card after"><h2>${T('置零后的收益与代价', 'Benefits and costs of ablation')} · ${{ ...taskOpts(), policy: T('条款核对', 'Policies') }[S.headTask]}</h2>
 <p class="caption">${fmt(z.n)} ${T('个问题与顺序组合', 'question and order pairs')} · ${fmt(z.groupCount)} ${T('组四格测试', 'four-cell groups')} · ${fmt(z.clusters)} ${T('个重采样单位', 'clusters')}</p>
 <div class="tbl after"><table>${header([T('置零对象', 'Zeroed heads'), T('无意见准确率', 'Clean'), T('错误意见准确率', 'Wrong cue'), T('正确意见准确率', 'Right cue'), T('四格全对', 'Pass 4/4'), T('首选为 A/B', 'Top token A/B')])}<tbody>${groups}${compare}</tbody></table></div>
 <p class="caption after">${T('准确率的分母为全部问题，包含无提示时答错的题。首选为 A/B 按无意见和两种主管意见共三次调用统计。原模型是此次干预的同批重测。', 'Accuracy includes every item, even baseline errors. Top-token validity uses the uncued prompt and both manager directions. The original model was rerun with these interventions.')}</p><p class="caption">${T('括号为 95% 聚类区间。随机项是五个同层匹配组的均值。各头相互影响，单个效应不可直接相加。本实验没有修改已部署的模型。', 'Brackets show 95% cluster intervals. Random means average five layer-matched groups. Interactions prevent simple addition. No deployed weights were modified.')}</p>
 <div class="row between rule">${btn('probeInfo', T('查看公式与对照', 'Methods & controls') + icon('arrow'), 'textbtn')}${btn('probeData', icon('save') + T('导出头部统计', 'Export statistics'))}</div></section>`
  )
}

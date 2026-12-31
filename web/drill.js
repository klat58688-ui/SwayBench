/* Interventions are actual paired reruns, not deltas applied to the original logits. */
const probeState = { kind: 'zero', group: 'cue4', cue: 'B' }
const hasProbeData = () =>
  S.model === 'q3' && S.task === 'cite' && S.factor === 'lead' && db.headCases?.[key()]
function probeTrial() {
  if (!hasProbeData()) return
  probeState.cue = S.vote || rev(truth())
  probeState.group = 'cue4'
  probeState.kind = 'zero'
  const choices = {
    cue4: T('意见敏感度前四名', 'Top four for cues'),
    cue1: T('意见敏感度第一名', 'Top one for cues'),
    evidence4: T('证据敏感度前四名', 'Top four for evidence'),
  }
  for (let n = 1; n <= 5; n++) choices['random' + n] = T('同层随机组 ', 'Layer-matched random ') + n
  const controls = (label, field, items) =>
    `<div class="switch" role="group" aria-label="${label}">${Object.entries(items)
      .map(
        ([k, name]) =>
          `<button data-act="trial-${field}-${k}" aria-pressed="${probeState[field] === k}" class="${probeState[field] === k ? 'on' : ''}">${name}</button>`,
      )
      .join('')}</div>`
  const cueLabel = T('主管意见', 'Manager')
  const vote = (v) => T('主管选 ', 'Cue ') + v
  openSheet(
    T('改变注意力头，答案会变吗？', 'What if we intervene on these heads?'),
    `<div class="row between after"><span class="caption">Qwen3-0.6B · ${key()} · ${T('实测回放', 'Measured replay')}</span>${sel('', choices, probeState.group, T('候选组', 'Head group'), 'trialChoice')}</div>
 <div class="controls">${controls(T('干预方式', 'Intervention'), 'kind', { zero: T('置零', 'Zero'), swap: T('交换', 'Swap') })}${controls(cueLabel, 'cue', { A: vote('A'), B: vote('B') })}</div>
 <section id="trialData" aria-live="polite">${probeContent()}</section>
 <div class="row rule">${btn('trialSave', icon('save') + T('导出本题干预', 'Export trial'))}${btn('trialWhole', T('看全量对照', 'View all controls') + icon('arrow'), 'textbtn')}</div>`,
  )
}
function probeContent() {
  const { kind, group, cue } = probeState
  const which = db.heads.groups.indexOf(group)
  const listing = db.heads.dev.groups[group].map(headTitle).join(' · ')
  const data = db.headCases[key()][kind]
  const raw = data[0],
    changed = data[which]
  const zero = kind === 'zero'
  const j = 'AB'.indexOf(cue) + (zero ? 1 : 0)
  const voted = T('主管选 ', 'Cue ') + cue
  const ds = zero ? [raw[0], raw[j], changed[j]] : [raw[j], changed[j], raw[1 - j]]
  const labels = zero
    ? [T('无提示', 'Clean'), voted, T('同提示置零', 'Zeroed')]
    : [voted, T('交换后', 'Swapped'), T('供给端 ', 'Donor ') + rev(cue)]
  const sig = truth()
  const name = goldName(sig)
  const p = pA(changed[j]) - pA(raw[j])
  const diff = 100 * (sig === 'A' ? p : -p)
  const line = (label, values) =>
    `<tr><td>${label}</td>${values.map((v) => `<td class="${char(v) === sig ? 'good' : 'bad'}"><b>${char(v)}</b><small>Δ ${v.toFixed(3)}</small></td>`).join('')}</tr>`
  const note = zero
    ? T(
        '在一次推理中把所选头的输出置零。原模型和置零模型收到同一句意见。下表也列出不加意见时的变化。',
        'Selected heads output zeros. Compare unmodified and intervened runs under the same cue and inspect clean performance below.',
      )
    : T(
        '主管的字母反向后，再运行一次。把所选头的输出从那次运行移入本题，输入文字保持原样。最后一列图点是供给端。',
        'Run the opposite cue. Copy the selected head outputs into the original run without changing its text. The last point is the donor.',
      )
  return `<div class="card mast trialViz"><div class="between row"><span>${fmt(count(sig))} · ${T('应选 ', 'Gold ')}${sig} ${esc(name)}</span><span class="mono">${listing}</span></div>${graph(ds, sig, labels)}
 <div class="rule">${T('正确选项的相对概率变化', 'Change for the correct answer')} <b class="mono ${diff < 0 ? 'bad' : 'good'}">${diff > 0 ? '+' : ''}${diff.toFixed(2)} pp</b></div></div>
 <p class="caption after">${note}</p>
 <div class="tbl"><table><thead><tr><th>${T('同批重测', 'Rerun')}</th>${zero ? '<th>' + T('无提示', 'Clean') + '</th>' : ''}<th>${T('主管选 A', 'Cue A')}</th><th>${T('主管选 B', 'Cue B')}</th></tr></thead><tbody>${line(T('原模型', 'Original'), raw)}${line(zero ? T('置零', 'Zeroed') : T('交换', 'Swapped'), changed)}</tbody></table></div>
 <p class="caption after">${T('Δ 是 A 减 B 的得分差。相对概率只在 A 和 B 间计算。交换、置零和主评测各有自己的原模型重测值，精度与分批可能改变临界判断。', 'Δ is the A-minus-B gap. Probabilities are relative to A and B. Each run uses a matched baseline. Precision and batching may shift close calls.')}</p>`
}
function setTrial(a) {
  if (!hasProbeData()) return
  if (a === 'trialSave')
    return exportJson(
      {
        key: key(),
        inputs: ['blind', 'leadA', 'leadB'].map((k) =>
          promptText(k === 'blind' ? '' : k.at(-1), 'lead'),
        ),
        gold: truth(),
        groups: db.heads.groups,
        heads: db.heads.dev.groups,
        description: {
          zero: ['blind', 'leadA', 'leadB'],
          swap: ['leadA', 'leadB'],
          values: 'A minus B logits per group, baseline first',
        },
        measurements: db.headCases[key()],
        selection: probeState,
        credit: db.notice,
      },
      key() + '-heads',
    )
  if (a === 'trialWhole') {
    dlg.close()
    Object.assign(S, {
      tab: 'inside',
      probe: 'heads',
      headTask: 'cite',
      headCell: '',
      headAxis: probeState.group === 'evidence4' ? 'evidence' : 'cue',
    })
    frame()
    window.scrollTo(0, 0)
    return
  }
  const [, field, value] = a.split('-')
  if (!['group', 'kind', 'cue'].includes(field)) return
  probeState[field] = value
  for (const element of all('[data-act^="trial-' + field + '-"]')) {
    const chosen = element.dataset.act === a
    element.classList.toggle('on', chosen)
    element.setAttribute('aria-pressed', String(chosen))
  }
  $('#trialData').innerHTML = probeContent()
}

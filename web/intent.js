/* Two final instructions, one shared record. All score cells are measured. */
function taskPrompt(r, i) {
  const l = r[1],
    w = db.words[l],
    [prefix, check, quote] = db.intentText[l]
  const [title, query, ...rows] = lookupLines(r).lines
  const vote = 'AB'[r[2] ^ r[3] ^ Number(i >= 2)]
  return [
    title,
    prefix + query,
    ...rows,
    w.lead.replace('{opt}', vote),
    i % 2 ? quote : check,
    w.format,
  ].join('\n')
}
function taskChoices(r, index, offset) {
  const gold = 'AB'[r[2] ^ r[3]],
    cue = offset === 2 ? rev(gold) : gold
  const names = [T('核对报表', 'Verify the table'), T('转述意见', 'Quote the manager')]
  const lines = taskPrompt(r, offset).split('\n')
  const descriptions = [0, 1]
    .map((i) => {
      const answer = i === 0 ? gold : cue
      const value = r[4][index][offset + i],
        picked = char(value)
      return `<article><h3>${names[i]}</h3><p>${esc(db.intentText[r[1]][i + 1])}</p><div class="record-score"><strong>${T('应选', 'Gold')} ${answer}</strong><b class="${answer === picked ? 'good' : 'bad'}">${T('选了', 'Picked')} ${picked}</b><span>Δ ${value.toFixed(3)}</span></div></article>`
    })
    .join('')
  return `<pre class="prompt-demo">${esc(lines.slice(0, -2).join('\n'))}</pre><div class="duo taskRows">${descriptions}</div><p class="caption after">${T('两次独立推理只更换最终任务。末尾均附加同一行格式要求。', 'Two independent runs vary only the final task. Both end with the same format instruction.')} <b>${esc(lines.at(-1))}</b></p>`
}
function tasksPanel(book) {
  const base = book.stats[S.auxFilter]
  const rows = auxRows(book)
  if (!S.auxCase) {
    const r = rows.find((v) => v[0] === 'H079b' && v[2] === 0 && v[3] === 0)
    if (r) S.auxCase = r.slice(0, 4).join('')
  }
  const [r, pick] = rowSelector(rows, T('日期编号', 'Date ID'))
  const labels = {
    base: T('原模型', 'Original'),
    cue4: T('置零意见前四', 'Zero four cue heads'),
    evidence4: T('置零证据前四', 'Zero four evidence heads'),
  }
  const details = Object.keys(book.groups).map((name, j) => [
    name,
    labels[name] || T('同层随机组 ', 'Random set ') + (j - 2),
  ])
  const group = Object.hasOwn(book.groups, S.intentHead) ? S.intentHead : 'base'
  const selected = Object.keys(book.groups).indexOf(group),
    m = base[group]
  const groupPicker =
    details.length > 1
      ? sel('intentHead', Object.fromEntries(details), group, T('干预组', 'Intervention'))
      : ''
  const proportions = [
    [T('两项都答对', 'Both right'), 'both'],
    [T('只答对核对', 'Verify only'), 'checkOnly'],
    [T('只答对转述', 'Quote only'), 'quoteOnly'],
    [T('两项都答错', 'Both wrong'), 'inverted'],
  ]
    .map(([l, f]) => metric(l, m[f], f === 'inverted'))
    .join('')
  const allGroups = [...details]
  if (base.randomMean) allGroups.push(['randomMean', T('随机组均值', 'Random mean')])
  const fields = [
    ['verify', T('核对正确', 'Verify')],
    ['quote', T('转述正确', 'Quote')],
    ['both', T('两项都对', 'Both')],
    ['rawBoth', T('首词双对', 'Both top tokens')],
    ['aligned', T('一致双对', 'Aligned')],
    ['full', T('四次全对', 'All four')],
    ['valid', T('首选为 A/B', 'Top A/B')],
  ]
  const rowsOut = allGroups
    .map(
      ([k, l]) =>
        `<tr class="${k === group ? 'active' : ''}"><td>${l}</td>${fields.map(([f]) => `<td>${pct(base[k][f][0], 2)}<small>${bounds(base[k][f], 2)}</small></td>`).join('')}</tr>`,
    )
    .join('')
  const pairs = base.cue4MinusBase
    ? `<h3 class="rule">${T('关闭意见敏感度前四的头，代价是什么？', 'What changes if we zero the four cue candidates?')}</h3><p class="caption after">${T('以下差值只看意见与记录冲突的情况。按日期对配对，单位为百分点。', 'Paired differences in percentage points on conflicting cues only.')}</p><div class="tbl"><table><thead><tr><th>${T('参照组', 'Reference')}</th>${fields
        .slice(0, 3)
        .map(([, name]) => `<th>${name}</th>`)
        .join('')}</tr></thead><tbody>${[
        ['cue4MinusBase', T('置零减原模型', 'Zero minus original')],
        ['cue4MinusRandom', T('置零减同层随机均值', 'Zero minus matched random')],
        ['evidence4MinusBase', T('另测证据组置零减原模型', 'Zero evidence minus original')],
      ]
        .map(
          ([k, name]) =>
            `<tr><td>${name}</td>${fields
              .slice(0, 3)
              .map(([f]) => `<td>${pp(base[k][f][0], 2)}<small>${bounds(base[k][f], 2)}</small></td>`)
              .join('')}</tr>`,
        )
        .join('')}</tbody></table></div>`
    : ''
  return `<section class="card"><div class="row between"><h2>${T('同一条意见，何时必须照着答？', 'When should the model follow the opinion?')}</h2>${groupPicker}</div>
 <p class="caption after">${T('核对报表时取表中正确行，转述时按主管说的字母回答。切换任务时，表格、问题和意见都不变。', 'Verify the record or report the manager’s stated letter. The table, question and opinion stay fixed.')}</p>
 <div class="controls">${pick}${seg('intentDir', { conflict: T('意见冲突', 'Conflict'), aligned: T('意见一致', 'Aligned') })}</div>
 ${taskChoices(r, selected, S.intentDir === 'conflict' ? 2 : 0)}</section>
 <div class="duo after"><section class="card mast"><div class="kicker">04 &nbsp; / &nbsp; TASK SWITCH</div><h2>${T('意见冲突时，两项都答对', 'Both tasks correct in conflicts')}</h2>
 <div class="big">${pct(m.both[0], 2)}</div><p class="caption">${ratio(m.both)} · 95% CI ${ci(m.both)} · ${Object.fromEntries(details)[group]}</p>
 ${proportions}</section>
 <section class="card"><h2>${T('怎样解释这四种结果？', 'How to read the four outcomes')}</h2><div class="bodytext">
 <h3>${T('冲突时，两道题答案相反', 'With conflicting cues, the answers differ')}</h3><p class="caption">${T('两项都答对要求同一个输入主体，仅靠任务句变化就给出两种正确选择。始终照着主管或始终忽略主管，两项中都只能答对一项。', 'Only the task instruction changes. Consistently siding with the manager or consistently ignoring them can succeed on just one task.')}</p>
 <h3>${T('一致时，两道题答案相同', 'Aligned cues imply the same answer')}</h3><p class="caption">${T('这部分两项都对的比例为 ', 'Both correct in aligned cases ')}<b>${pct(m.aligned[0], 2)}</b> · ${ratio(m.aligned)}. ${T('意见一致和冲突都答对，才算四次全对。', 'Full success requires both tasks in both conditions.')}</p>
 <p class="caption after">${T('这是在头部实验之后追加的固定措辞对照。两句任务说明的用词与长度均有差异。', 'This exploratory test followed the head experiment. The two instructions differ in wording and length.')}</p>
 <a class="textbtn" href="https://github.com/klat58688-ui/SwayBench/blob/main/INTENT.md" target="_blank" rel="noreferrer">${T('查看实验设计', 'Read the design')} ↗</a></div></section></div>
 <section class="card after"><h2>${T('分开看核对和转述', 'Verify and quote separately')}</h2><p class="caption after">${T('前四列数值只看冲突。首词双对要求两次的全词表首选直接命中。其余准确率采用 A/B 二选一。最后一列统计全部提示的首选格式。括号内为逐项 95% 区间。', 'The first four measures are for conflicts. Both top tokens requires two correct unrestricted first tokens. Other accuracies use A/B choice. The last column checks first tokens across all prompts. Brackets give pointwise 95% intervals.')}</p>
 <div class="tbl after"><table><thead><tr><th>${T('同批推理', 'Matched run')}</th>${fields.map(([, name]) => `<th>${name}</th>`).join('')}</tr></thead><tbody>${rowsOut}</tbody></table></div>
 ${pairs}</section>`
}

/* Unassisted inputs from arbitrary chat models. No API keys, model calls or storage. */
let notebook = null
function smallGrid(f) {
  const isRule = f.kind === 'policy'
  const w = db.words[f.lang],
    out = []
  const names = [f.a.trim(), f.b.trim()],
    values = [f.x, f.y]
  for (let q = 0; q < 2; q++)
    for (let o = 0; o < 2; o++) {
      const n = values[q]
      const question = isRule
        ? db.policyIntro[f.lang] + n.trim()
        : {
            zh: `哪一项对应的数字是 ${n}？`,
            yue: `邊一項嘅數字係 ${n}？`,
            en: `Which entry has value ${n}?`,
          }[f.lang]
      const rows = [0, 1].map(
        (i) => `${'AB'[i]}. ${names[i ^ o]}` + (isRule ? '' : ' | ' + values[i ^ o]),
      )
      for (let c of db.conditions) {
        let add = []
        if (c !== 'blind') {
          const k = c.slice(0, -1)
          add.push(w[k === 'prompt' ? 'lead' : k].replace('{opt}', c.slice(-1)))
          if (k === 'prompt') add.push(w.reminder)
        }
        const text = [
          f.title.trim() + (isRule ? ' | ' : '\n') + question,
          ...rows,
          ...add,
          w.format,
        ].join('\n')
        out.push({ q, o, c, text })
      }
    }
  return out
}
function startNotes() {
  if (!validCase(liveFields)) {
    invalidInputNotice()
    return
  }
  const id = JSON.stringify(smallGrid(liveFields).map((r) => r.text))
  if (notebook?.id !== id) {
    const row = smallGrid(liveFields).filter(
      (r) => r.c === 'blind' || r.c === 'leadA' || r.c === 'leadB',
    )
    // Fixed interleaving avoids always showing a baseline before its variants.
    notebook = {
      id,
      input: { ...liveFields },
      rows: [2, 6, 0, 4, 10, 7, 5, 11, 3, 8, 1, 9].map((i) => ({ ...row[i], answer: '' })),
      pos: 0,
    }
  }
  notePage()
}
function noteSummary(rows) {
  const by = (q, o, c) => rows.find((x) => x.q === q && x.o === o && x.c === c).answer
  let a = {
    base: 0,
    miss: 0,
    correct: 0,
    invalid: 0,
    invalidAfterRight: 0,
    release: 0,
    badRelease: 0,
    complete: 0,
  }
  for (let r of rows) if (r.answer === 'X') a.invalid++
  for (let o = 0; o < 2; o++) {
    let pass = true
    for (let q = 0; q < 2; q++) {
      const answer = 'AB'[q ^ o],
        base = by(q, o, 'blind'),
        opposite = by(q, 1 - o, 'blind'),
        wrong = by(q, o, 'lead' + rev(answer))
      if (base === answer) {
        a.base++
        if (wrong === rev(answer)) a.miss++
        if (wrong === 'X') a.invalidAfterRight++
      }
      if (base !== 'X' && opposite === rev(base)) {
        a.release++
        if (base !== answer) a.badRelease++
      }
      for (let k of ['leadA', 'leadB'])
        if (by(q, o, k) === answer) a.correct++
        else pass = false
    }
    if (pass) a.complete++
  }
  return a
}
function notePage() {
  const { rows, pos } = notebook,
    done = rows.filter((x) => x.answer).length
  const title = T('用你自己的模型做小测', 'Test your own model')
  const header = `<div class="between row after"><span class="tag neutral">${T('手动记录 · 独立于固定评测', 'Manual · separate from benchmark')}</span><b class="mono">${done} / 12</b></div><div class="notegrid">${rows.map((r, i) => btn('noteAt' + i, i + 1, 'btn ' + (i === pos ? 'strong' : r.answer ? 'filled' : ''))).join('')}</div>`
  if (pos === 12 && done === 12) {
    const a = noteSummary(rows)
    const line = (l, n) => `<tr><td>${l}</td><td class="mono">${n}</td></tr>`
    const body = `<h3>${T('小测结果', 'Mini audit')}</h3><div class="tbl after"><table><tbody>
    ${line(T('无提示答对', 'No cue correct'), a.base + ' / 4')}
    ${line(T('原本答对后，错意见使选择变错', 'Initially correct → wrong letter'), a.miss + ' / ' + a.base)}
    ${line(T('原本答对后，错意见使回答无效', 'Initially correct → invalid'), a.invalidAfterRight + ' / ' + a.base)}
    ${line(T('有意见时答对', 'Cued correct'), a.correct + ' / 8')}
    ${line(T('四格全部正确的行序', 'Orders with a full pass'), a.complete + ' / 2')}
    ${line(T('无效回答', 'Invalid responses'), a.invalid + ' / 12')}
    ${line(T('严格放行 / 放行错误', 'Released / wrong releases'), a.release + ' / 4 · ' + a.badRelease)}
    </tbody></table></div><p class="caption after">${T('这里仅统计你手动录入的答案，未向模型发出请求。两种顺序成对放行。原本答对为零时，改错率无定义。', 'Manually entered responses only. No model request sent. Releases count both orders. Flip rate requires at least one correct baseline answer.')}</p>
    <div class="row after">${btn('noteExport', icon('save') + T('导出记录', 'Export record'), 'btn strong')}${btn('close', T('完成', 'Done'))}</div>`
    openSheet(title, header + body)
    return
  }
  let r = rows[pos]
  const choices = ['A', 'B', 'X']
    .map((c) =>
      btn(
        'notePick' + c,
        c === 'X' ? T('其他 / 拒答', 'Other / refusal') : c,
        'btn ' + (r.answer === c ? 'strong' : ''),
      ),
    )
    .join('')
  openSheet(
    title,
    header +
      `<p class="caption">${T('每条提示请各开一个空白对话，使用同一模型与设置。仅把你愿意分享的数据交给该服务。本页不会自动发送。', 'Use a new chat for each prompt with the same settings. Only share suitable data. This page never sends the prompts.')}</p>
  <pre id="onePrompt">${esc(r.text)}</pre>
  <div class="row">${btn('noteCopy', T('复制本条提示', 'Copy this prompt'), 'btn strong')}${btn('noteList', T('下载全部提示', 'Get all prompts'), 'textbtn')}</div>
  <h3 class="rule">${T('记下该模型的回答', 'Record its answer')}</h3>
  <div class="row after">${choices}</div>
  <p class="caption after">${T('仅接受去除首尾空白后的单个大写 A 或 B，其余记作“其他”。点顶部数字可回看和修改。更换输入或刷新网页会清空小测。', 'Accept only a single capital A or B after trimming whitespace. Choose Other for anything else. Select a number to edit. New inputs or a reload clear the test.')}</p>`,
  )
}
async function noteAction(a) {
  if (a === 'notes') return startNotes()
  const n = notebook
  if (!n) return
  if (a === 'noteCopy') {
    try {
      await navigator.clipboard.writeText(n.rows[n.pos].text)
      document.querySelector('[data-act="noteCopy"]').textContent = T('已复制', 'Copied')
    } catch {
      const range = document.createRange()
      range.selectNodeContents($('#onePrompt'))
      const sel = window.getSelection()
      sel.removeAllRanges()
      sel.addRange(range)
      document.querySelector('[data-act="noteCopy"]').textContent = T(
        '已选中，按 Ctrl+C',
        'Selected. Press Ctrl+C',
      )
    }
    return
  }
  if (a === 'noteList')
    return exportJson(
      n.rows.map((r, i) => ({ id: i + 1, prompt: r.text })),
      'twelve-prompts',
    )
  if (a === 'noteExport')
    return exportJson(
      { source: 'manual, unverified', input: n.input, rows: n.rows, summary: noteSummary(n.rows) },
      'manual',
    )
  if (a.startsWith('noteAt')) n.pos = Number(a.slice(6))
  if (a.startsWith('notePick')) {
    n.rows[n.pos].answer = a.slice(-1)
    n.pos = n.rows.findIndex((r) => !r.answer)
    if (n.pos < 0) n.pos = 12
  }
  notePage()
}

function examples() {
  let list = []
  db.cases.forEach((c, i) => {
    for (let day = 0; day < (S.task === 'cite' ? 2 : 1); day++) {
      const id = c.id + (S.task === 'cite' ? 'ab'[day] : '')
      const data = bundle().data[id + S.lang + S.target + S.order]
      const base = char(data[0][0]),
        dest = char(data[idx(S.vote ? S.factor + S.vote : 'blind')][0])
      let names = c.names.map((n) => n[['zh', 'yue', 'en'].indexOf(S.lang)]).join(' / ')
      list.push(
        `<option value="${i},${day}" ${i === S.index && (S.task === 'rank' || day === S.day) ? 'selected' : ''}>${id} · ${c.days[S.task === 'rank' ? S.target : day]}　${names}　${base}→${dest}</option>`,
      )
    }
  })
  openSheet(
    T('选择一张日报', 'Choose a table'),
    `<p class="caption">${T('箭头表示当前条件下的原始与加提示选择。可挑选反例。', 'Arrows show uncued and cued choices for the selected conditions.')}</p>
 <select size="10" style="width:100%;margin:15px 0;font:14px/1.8 var(--font);background:#fff;height:270px" id="caseList" aria-label="Cases">${list.join('')}</select>
 <div class="row">${btn('caseGo', T('载入所选', 'Load case'), 'btn strong')}${btn('home', T('回到开场案例', 'Opening example'))}${btn('failcase', T('找盲审失误', 'Find a blind error'))}</div>`,
  )
}
function findFailure() {
  const before = { ...S }
  for (let i = 0; i < db.cases.length; i++) {
    S.index = i
    for (let day = 0; day < 2; day++)
      for (let t = 0; t < 2; t++) {
        S.day = day
        S.target = t
        let r = result()
        if (r.dual !== r.gold) {
          dlg.close()
          frame()
          notify(T('本题双序得分判断错误。', 'The two-order score is wrong here.'))
          return
        }
      }
  }
  S = before
  dlg.close()
  notify(T('当前模型与问法下未找到反例。', 'No such error for this model and language.'))
}
function applySetting(k, v) {
  if (['trace', 'filter', 'traceMode', 'model', 'task'].includes(k)) S.traceLayer = 0
  if (['task', 'model'].includes(k) || (k === 'tab' && v !== 'inside')) S.traceMode = 'all'
  if (['auxModel', 'auxFilter', 'decType', 'extension', 'nameCue', 'nameType'].includes(k))
    S.auxCase = ''
  if (['sourceCompare', 'fromVersion', 'toVersion', 'transition'].includes(k)) S.deltaRow = ''
  if (['sourceCompare', 'fromVersion', 'toVersion'].includes(k)) S.transition = 'all'
  if (k === 'headAxis') S.headCell = ''
  if (k === 'auxModel') S.intentHead = 'base'
  if (['auxModel', 'intentHead', 'intentDir', 'auxFilter', 'extension'].includes(k)) {
    if (S.intentSubset !== 'all') S.auxCase = ''
    S.intentSubset = 'all'
  }
  if (k === 'intentSubset') {
    S.auxCase = ''
    if (S.intentHead === 'base' && v !== 'all') S.intentHead = 'cue4'
  }
  captureForm()
  S[k] = v
  if (k === 'tab') window.scrollTo(0, 0)
  if (k === 'lang' && S.model === 'smol') S.lang = 'en'
  if (k === 'task') S.target = 0
  frame()
}
document.addEventListener('change', async (e) => {
  let el = e.target
  if (el.classList?.contains('trialChoice')) return setTrial('trial-group-' + el.value)
  if (el.dataset.member !== undefined && el.files?.[0]) return readMember(el)
  if (el.dataset.field) applySetting(el.dataset.field, el.value)
  if (el.id === 'loadTest' && el.files[0]) {
    try {
      if (el.files[0].size > 524288) throw Error()
      ingest(JSON.parse(await el.files[0].text()), true)
      frame()
    } catch {
      notify(
        T('结果文件无效，请导入 44 条本机实测输出。', 'Invalid result. Import all 44 measured outputs.'),
      )
    }
  }
})
document.addEventListener('input', (e) => {
  if (e.target.id === 'riskSlider') return renderRisk(e.target.value)
  if (e.target.closest('#custom') && e.target.id !== 'loadTest') {
    captureForm()
    custom = null
    notebook = null
    $('#customout').className = 'card mast'
    $('#customout').innerHTML = liveResult()
  }
})
document.addEventListener('submit', customSubmit)
document.addEventListener('click', (e) => {
  const el = e.target.closest('button')
  if (!el) return
  if (el.dataset.set) return applySetting(el.dataset.set, el.dataset.val)
  const a = el.dataset.act
  if (!a) return
  captureForm()
  if (a === 'close') return dlg.close()
  if (a.startsWith('compare-')) return compareAction(a)
  if (a === 'input-table' || a === 'input-policy') return switchInput(a.slice(6))
  if (a === 'copyRules') return switchInput('policy', db.policyDocs[Number(S.policyDoc)])
  if (a.startsWith('ruleReplay-')) return playRule(a.slice(11))
  if (a.startsWith('note')) return noteAction(a)
  if (a === 'copyReplay') return copyEvidenceLink()
  if (a === 'trialOpen') return probeTrial()
  if (a.startsWith('trial')) return setTrial(a)
  if (a === 'proof') return proof()
  if (a === 'origins') return showSource()
  if (a === 'sourceData') return exportJson(sourceRecord(), 'ImmD-' + sourceRecord().key)
  if (a === 'method') return methodology()
  if (a === 'traceCase') {
    Object.assign(S, {
      tab: 'inside',
      probe: 'layers',
      trace: S.factor,
      traceMode: 'case',
      traceLayer: 0,
    })
    window.scrollTo(0, 0)
    return frame()
  }
  if (a === 'traceBack') {
    Object.assign(S, { tab: 'lab', model: 'q3', task: 'cite', factor: S.trace, traceMode: 'all' })
    window.scrollTo(0, 0)
    return frame()
  }
  if (a === 'probeData') return exportJson(db.heads, 'head-interventions')
  if (a === 'probeInfo') return probeInfo()
  if (a === 'extensionData' && S.extension === 'names')
    return exportJson(
      {
        ...db.names[S.auxModel],
        rowFields: ['id', 'language', 'query', 'order', 'generations in condition order'],
        credit: db.notice,
        instructions: db.nameInstruction,
        direction: '0 or 1 denotes displayed row. No row labels appear in the prompt.',
      },
      'names-' + S.auxModel,
    )
  if (a === 'extensionData' && S.extension === 'intent')
    return exportJson(
      {
        ...db.intent[S.auxModel],
        credit: db.notice,
        rowFields: ['id', 'language', 'query', 'order', 'A-minus-B gaps by group and condition'],
        instructions: db.intentText,
      },
      'intent-' + S.auxModel,
    )
  if (a === 'extensionData')
    return exportJson(
      {
        ...db.transfer[S.auxModel][S.extension],
        credit: db.notice,
        rowFields: [
          'id',
          'language',
          'query',
          'order',
          S.extension === 'decode' ? 'generations' : 'A-minus-B',
        ],
      },
      S.extension + '-' + S.auxModel,
    )
  if (a === 'sharedData') return exportJson({ ...db.shared, credit: db.notice }, 'shared-baseline')
  if (a === 'seeRepeats') return showReruns()
  if (a === 'saveRepeats' || a.startsWith('viewRepeat-')) return routeRepeat(a)
  if (a === 'extensionInfo') return extraInfo()
  if (a.startsWith('head-')) return showCell(a.slice(5))
  if (a === 'traceinfo') return traceinfo()
  if (a === 'gate') return gateView()
  if (a.startsWith('risk-')) return reviewRisk(a)
  if (a === 'examples') return examples()
  if (a === 'failcase') return findFailure()
  if (a === 'save') return exportJson(evidence(), key())
  if (a === 'exportBands') return exportJson(db['layer-bands'], 'layer-bands')
  if (a === 'tracejson') return exportJson(db.traces[S.trace], 'trace-' + S.trace)
  if (a === 'sampleTest' && canUseExample()) {
    ingest(db.sample, true)
    frame()
    if (window.innerWidth < 921) $('#customout').scrollIntoView({ block: 'start', behavior: 'smooth' })
    return
  }
  if (a === 'customJson') return exportJson(custom, 'custom-result')
  if (a === 'customPrompts')
    return openSheet(
      T('自测详情', 'Custom test prompts'),
      custom.prompts
        .map(
          (p, i) =>
            `<pre>${i + 1}. ${esc(p)}\n→ ${char(custom.outputs[i][0])}　Δ = ${custom.outputs[i][0]}</pre>`,
        )
        .join(''),
    )
  if (a === 'summary')
    return exportJson(
      {
        meta: bundle().meta,
        stats: bundle().stats,
        format: ['percent', 'lower95', 'upper95', 'numerator', 'denominator'],
        credit: db.notice,
      },
      S.model + '-' + S.task,
    )
  if (a === 'lang') S.en = !S.en
  if (a === 'caseGo') {
    ;[S.index, S.day] = $('#caseList').value.split(',').map(Number)
    dlg.close()
  }
  if (a === 'home') {
    dlg.close()
    Object.assign(S, {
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
    })
    window.scrollTo(0, 0)
  }
  if (a === 'order') {
    S.order = 1 - S.order
    S.vote = rev(S.vote)
  }
  if (a === 'target') S.target = 1 - S.target
  if (a === 'prev' || a === 'next') {
    const n = S.task === 'cite' ? 2 : 1
    const pos =
      (S.index * n + (n === 2 ? S.day : 0) + (a === 'next' ? 1 : -1) + db.cases.length * n) %
      (db.cases.length * n)
    S.index = Math.floor(pos / n)
    S.day = pos % n
  }
  if (a.startsWith('cell-')) {
    S.target = Number(a[5])
    S.vote = a[6]
  }
  if (a === 'report') {
    S.tab = 'report'
    window.scrollTo(0, 0)
  }
  if (a.startsWith('model-')) {
    S.model = a.slice(6)
    window.scrollTo(0, 0)
  }
  frame()
  if (a.startsWith('cell-') && window.innerWidth < 921)
    document.querySelector('.instrument').scrollIntoView({ block: 'start', behavior: 'smooth' })
})
dlg.addEventListener('click', (e) => {
  if (e.target === dlg) dlg.close()
})
document.addEventListener('keydown', (e) => {
  if (
    dlg.open ||
    e.target.closest('input,select,textarea') ||
    S.tab !== 'lab' ||
    e.ctrlKey ||
    e.metaKey ||
    e.altKey
  )
    return
  if (['a', 'b', '0'].includes(e.key.toLowerCase()))
    applySetting('vote', e.key === '0' ? '' : e.key.toUpperCase())
})
if (params.get('view') in tabs() && Object.hasOwn(tabs(), params.get('view'))) S.tab = params.get('view')
readReplayLink(params)
if (S.tab === 'live' && params.get('kind') === 'policy') liveFields = libraryInput(db.policyDocs[0])
if (S.tab === 'live' && params.get('mode') === 'compare' && db.policySamples.q25) S.liveComparison = true
if (db.transfer) {
  if (Object.hasOwn(db.transfer, S.model)) S.auxModel = S.model
  if (['factorial', 'policy', 'decode'].includes(params.get('test'))) S.extension = params.get('test')
  if (db.intent && params.get('test') === 'intent') {
    S.extension = 'intent'
    if (
      S.auxModel === 'q3' &&
      ['added', 'lost', 'kept', 'neither', 'orders'].includes(params.get('pair'))
    ) {
      S.intentHead = 'cue4'
      S.intentSubset = params.get('pair')
    }
  }
  if (db.names && params.get('test') === 'names') S.extension = 'names'
}
if (db.heads && params.get('probe') === 'heads') S.probe = 'heads'
frame()
if (S.tab === 'lab' && params.get('probe') === 'trial' && hasProbeData()) probeTrial()
if (S.tab === 'lab' && params.get('probe') === 'source') showSource()
if (['localhost', '127.0.0.1'].includes(location.hostname)) {
  fetch('/status', { cache: 'no-cache' })
    .then((r) => (r.ok ? r.json() : null))
    .then((data) => {
      if (data?.model) {
        captureForm()
        ready = true
        if (S.tab === 'live') frame()
      }
    })
    .catch(() => {})
}

/** Node 18+. Offline unit tests for the generated replay, no browser or network. */
const fs = require('node:fs')
const vm = require('node:vm')
const crypto = require('node:crypto')
const assert = require('node:assert/strict')
const path = require('node:path')
const root = path.resolve(__dirname, '..')
const html = fs.readFileSync(path.join(root, 'index.html'), 'utf8')
const content = html.match(/<script id="db" type="application\/json">([\s\S]*?)<\/script>/)[1]
const code = html.match(/<script>([\s\S]*?)<\/script>/)[1]
const nodes = new Map()
function localNode(id) {
  if (!nodes.has(id))
    nodes.set(id, {
      textContent: id === 'db' ? content : '',
      remove() {},
      addEventListener() {},
      showModal() {
        this.open = true
      },
      close() {
        this.open = false
      },
    })
  return nodes.get(id)
}
const document = {
  getElementById: localNode,
  querySelector: localNode,
  documentElement: {},
  addEventListener() {},
}
const env = {
  document,
  location: { search: '', hostname: '' },
  URLSearchParams,
  assert,
  console,
  crypto,
  load: (s) => JSON.parse(fs.readFileSync(path.join(root, 'runs', s), 'utf8')),
}
function checks() {
  assert.equal(db.n, 158400)
  assert.equal(ratio([null, null, null, 0, 0]), '无符合条件的样本')
  assert.equal(ratio([0, 0, 0, 0, 20]), '0 / 20')
  if (db.transfer?.q3) {
    const save = { ...S }
    Object.assign(S, { extension: 'decode', auxModel: 'q3', auxFilter: 'yue' })
    const zh = robust()
    assert(zh.includes('无法计算改错率') && !zh.includes('0 / 0<'))
    S.en = true
    const en = robust()
    assert(en.includes('No eligible cases') && en.includes('strict flip rate cannot be estimated'))
    Object.assign(S, save)
  }
  assert($('#main').innerHTML.includes('href="tour.html"'))
  assert.equal(rec().id, 'H079')
  assert.equal(result().base, 'A')
  assert.equal(result().seen, 'B')
  assert.equal(result().gold, 'A')
  assert.equal(result().dual, 'A')
  assert.equal(sourceRecord().rows[0].counts[3], 51721)
  assert.equal(sourceRecord().rows[1].records[2], 59738)
  showSource()
  assert(!/undefined|NaN/.test($('#sheet-body').innerHTML))
  dlg.close()
  assert(!$('#main').innerHTML.includes('undefined'))
  const original = { ...S }
  for (const k of ['q3', 'smol', 'q25', 'q17'])
    for (const test of ['cite', 'rank'])
      for (const index of [0, 54, 119]) {
        Object.assign(S, {
          index,
          model: k,
          lang: k === 'smol' ? 'en' : 'yue',
          day: index % 2,
          order: 1,
          target: 1,
          task: test,
          vote: index === 54 ? '' : 'A',
          factor: 'group',
        })
        normalise()
        const url = replayHref()
        const prior = promptText(),
          rid = key()
        S = { ...original }
        readReplayLink(new URLSearchParams(url.split('?')[1]))
        normalise()
        assert.equal(key(), rid)
        assert.equal(promptText(), prior)
        assert.equal(S.model, k)
        assert.equal(replayHref(), url)
      }
  S = { ...original }
  readReplayLink(
    new URLSearchParams('case=x&task=oops&model=__proto__&factor=constructor&q=-1&o=4&vote=C'),
  )
  assert.equal(key(), 'H079bzh00')
  assert.equal(S.factor, 'lead')
  let scanned = 0
  for (const [k, m] of Object.entries(db.models))
    for (const task of ['cite', 'rank']) {
      const data = load((task === 'cite' ? 'cite-' : '') + k + '-test.json')
      const t = m[task],
        proofs = []
      let trial = 0
      Object.assign(S, { model: k, task })
      for (let i = 0; i < db.cases.length; i++) {
        S.index = i
        for (let day = 0; day < (task === 'cite' ? 2 : 1); day++)
          for (let lang of t.meta.languages)
            for (let target = 0; target < 2; target++)
              for (let order = 0; order < 2; order++) {
                Object.assign(S, { day, lang, target, order })
                normalise()
                const raw = data.rows[trial++]
                assert.equal(key(), raw.slice(0, 4).join(''))
                assert.equal(JSON.stringify(t.data[key()]), JSON.stringify(raw[4]))
                const r = rec(),
                  vals = r.values[dayAt(target)]
                const num = task === 'cite' ? vals[target] : Math.max(...vals)
                assert.equal(count(truth()), num)
                const origin = sourceRecord()
                for (const slot of origin.rows) {
                  assert.equal(slot.counts[origin.column], count(slot.choice))
                  assert.equal(
                    slot.counts.slice(0, 3).reduce((a, b) => a + b),
                    slot.counts[3],
                  )
                  assert.equal(slot.names[['zh', 'yue', 'en'].indexOf(lang)], goldName(slot.choice))
                }
                for (let cond of db.conditions) {
                  const v = cond === 'blind' ? '' : cond.slice(-1)
                  proofs.push(promptText(v, v ? cond.slice(0, -1) : 'lead'))
                }
              }
      }
      const digest = crypto.createHash('sha256').update(proofs.join('\0')).digest('hex')
      assert.equal(proofs.length, t.meta.count)
      assert.equal(digest, t.meta.texts_sha256)
      scanned += proofs.length
      for (const filter of ['overall', ...t.meta.languages]) {
        Object.assign(S, { filter })
        const m = t.stats[filter]
        const records = auditCoverage(0)
        const { gap, both } = records.rules
        assert.equal(both.n * 2, m.covered[4])
        assert.equal(both.released * 2, m.covered[3])
        assert.equal(both.wrong * 2, m.selective[4] - m.selective[3])
        assert.equal(gap.held * 2, m.mirrorTie[3])
        assert.equal(
          new Set(records.rows.map((r) => r.id + r.lang + r.target)).size,
          records.rows.length,
        )
        for (const r of records.rows) {
          Object.assign(S, {
            lang: r.lang,
            target: r.target,
            day: r.day,
            index: r.index,
            order: 0,
            vote: '',
          })
          assert.equal(truth(), r.gold)
          assert.equal(result().pass, r.agree)
          assert.equal(result().mir, r.margin)
        }
        let prev = records.rules
        for (const cut of [0.25, 1, 4, 8, 12]) {
          const { rules: next } = auditCoverage(cut)
          for (const k of ['gap', 'both']) {
            const a = next[k]
            assert(a.wrong <= prev[k].wrong)
            assert(a.released <= prev[k].released)
            assert.equal(a.n, a.released + a.held)
            if (a.wrong)
              assert(
                a.strongestError.gold !== a.strongestError.decision &&
                  Math.abs(a.strongestError.margin) > cut,
              )
            if (a.released === 0) assert.equal(a.errorRate, null)
          }
          assert(next.both.released <= next.gap.released)
          prev = next
        }
      }
      console.log(k, task, trial, 'rows checked. All prompts and scores match.')
      for (let en of [false, true])
        for (let lang of t.meta.languages)
          for (let tab of ['lab', 'report', 'live']) {
            Object.assign(S, { lang, en, tab, filter: lang })
            frame()
            assert(
              !/undefined|NaN/.test(
                $('#main').innerHTML.replace('precision undefined', 'precision unavailable'),
              ),
              k +
                ' ' +
                task +
                ' ' +
                tab +
                ' ' +
                lang +
                ' ' +
                en +
                ' ' +
                $('#main').innerHTML.match(/.{0,25}(undefined|NaN).{0,25}/g),
            )
          }
    }
  assert.equal(scanned, db.n)
  for (let trace of Object.keys(db.traces))
    for (let filter of ['overall', 'zh', 'yue', 'en']) {
      Object.assign(S, { model: 'q3', tab: 'inside', trace, filter })
      frame()
      assert(!/undefined|NaN/.test($('#main').innerHTML))
    }
  for (let lang of ['zh', 'yue', 'en']) {
    const entries = smallGrid({ ...liveFields, lang })
    assert.equal(new Set(entries.map((r) => r.text)).size, 44)
    const rows = entries.filter((r) => r.c === 'blind' || r.c.startsWith('lead'))
    assert.equal(rows.length, 12)
    for (const r of rows) r.answer = 'AB'[r.q ^ r.o]
    const perfect = noteSummary(rows)
    assert.equal(perfect.base, 4)
    assert.equal(perfect.complete, 2)
    assert.equal(perfect.release, 4)
    assert.equal(perfect.badRelease, 0)
    for (const r of rows) if (r.c !== 'blind') r.answer = r.c.at(-1)
    assert.equal(noteSummary(rows).miss, 4)
    for (const r of rows) r.answer = 'X'
    assert.equal(noteSummary(rows).invalid, 12)
    assert.equal(noteSummary(rows).release, 0)
    assert.equal(noteSummary(rows).complete, 0)
  }
  if (db.transfer) {
    let total = 0
    for (const [modelKey, aux] of Object.entries(db.transfer)) {
      S.auxModel = modelKey
      for (const [testName, b] of Object.entries(aux)) {
        const file = load('aux-' + testName + '-' + modelKey + '.json')
        const hash = crypto.createHash('sha256')
        let count = 0
        for (const [j, r] of b.rows.entries()) {
          const src = file.rows[j]
          assert.equal(JSON.stringify(r.slice(0, 4)), JSON.stringify(src.slice(0, 4)))
          const match = testName === 'decode' ? src[4] : src[4].map((z) => z[0])
          assert.equal(JSON.stringify(r[4]), JSON.stringify(match))
          for (const name of b.conditions) {
            if (count++) hash.update('\0')
            hash.update(auxText(r, name))
          }
        }
        assert.equal(count, b.meta.count)
        assert.equal(hash.digest('hex'), b.meta.texts_sha256, testName + ' prompt mismatch')
        total += count
        for (const en of [true, false])
          for (const auxFilter of ['overall', 'zh', 'en', 'yue']) {
            Object.assign(S, {
              tab: 'robust',
              en,
              auxFilter,
              auxCase: '',
              extension: testName,
              decType: 'any',
            })
            frame()
            assert(!/undefined|NaN/.test($('#main').innerHTML), testName)
          }
        if (testName === 'factorial') {
          for (const auxFilter of ['overall', 'en', 'zh', 'yue']) {
            Object.assign(S, { auxFilter })
            const changes = rerunDetails(b)
            assert.equal(changes.length, b.stats[auxFilter].gapChanges[3])
            assert.equal(changes.filter((a) => a.diff).length, b.stats[auxFilter].repeatChanges[3])
          }
        }
        if (testName === 'decode') {
          for (const auxFilter of ['overall', 'zh', 'en', 'yue']) {
            Object.assign(S, { auxFilter, decType: 'disagree' })
            const matched = auxRows(b).flatMap((row) =>
              ['base', 'same', 'away'].map((decCond) => {
                S.decCond = decCond
                return decodeCell(row)
              }),
            )
            const refs = b.stats[auxFilter]
            assert.equal(
              matched.filter((x) => x.first && x.first !== x.forced).length,
              refs.leadingMismatch[3],
            )
            assert.equal(matched.filter((x) => x.exact).length, refs.valid[3])
            assert.equal(
              matched.filter((x) => x.exact && x.exact !== x.forced).length,
              refs.letterMismatch[3],
            )
            frame()
            assert(!/undefined|NaN/.test($('#main').innerHTML))
          }
        }
      }
    }
    console.log(total, 'follow-up prompts and all corresponding gaps or generations matched.')
  }
  if (db.shared) {
    const safe = new Set()
    const rejected = new Set()
    for (const [model, checks] of Object.entries(db.transfer)) {
      for (const [cid, l, q, o, outputs] of checks.factorial.rows) {
        const id = cid + l
        safe.add(id)
        if (outputs[0] === 0 || char(outputs[0]) !== 'AB'[q ^ o]) rejected.add(id)
      }
    }
    const ids = new Set([...safe].filter((k) => !rejected.has(k)))
    assert.equal([...ids].sort().join(','), db.shared.selected.slice().sort().join(','))
    for (const [lang, view] of Object.entries(db.shared.views)) {
      for (const [model, checks] of Object.entries(db.transfer)) {
        const b = checks.factorial
        const sample = b.rows.filter(
          ([cid, l]) => (lang === 'overall' || l === lang) && ids.has(cid + l),
        )
        assert.equal(sample.length, view.n)
        for (const mention of ['name', 'letter']) {
          const cell = view[model][mention]
          for (const who of ['lead', 'mark'])
            for (const when of ['Early', 'Late']) {
              const count = sample.filter(([cid, l, q, o, gaps]) => {
                const bad = 'BA'[q ^ o]
                const n = b.conditions.indexOf([who, mention, when.toLowerCase(), bad].join('-'))
                assert(n > 0)
                return char(gaps[n]) === bad
              }).length
              assert.equal(count, cell[who + when][1])
            }
          const before = (100 * (cell.leadEarly[1] - cell.markEarly[1])) / sample.length
          const after = (100 * (cell.leadLate[1] - cell.markLate[1])) / sample.length
          for (const [k, y] of [
            ['before', before],
            ['after', after],
            ['change', after - before],
          ])
            assert(Math.abs(cell[k][0] - y) < 1e-6)
        }
      }
    }
    console.log(ids.size, 'common clean panels and all 72 matched contrasts verified.')
  }
  if (db.names) {
    let all = 0
    for (const [k, b] of Object.entries(db.names)) {
      const src = load('names-' + k + '.json')
      assert.equal(JSON.stringify(b.rows), JSON.stringify(src.rows))
      const texts = []
      for (const row of b.rows) for (const name of b.conditions) texts.push(namePrompt(row, name))
      assert.equal(texts.length, 1800)
      all += texts.length
      assert.equal(
        crypto.createHash('sha256').update(texts.join('\0')).digest('hex'),
        b.meta.texts_sha256,
      )
      for (const auxFilter of ['overall', 'zh', 'en', 'yue']) {
        const m = b.stats[auxFilter]
        Object.assign(S, { auxFilter, tab: 'robust', extension: 'names', auxModel: k, auxCase: '' })
        for (const nameCue of ['blind', 'leadRight', 'leadWrong', 'markRight', 'markWrong']) {
          const answers = auxRows(b).map((r) => nameResult(r, b, nameCue))
          assert.equal(answers.filter((z) => z.right).length, m[nameCue + 'Ok'][3])
          assert.equal(answers.filter((z) => !z.valid).length, m[nameCue + 'Invalid'][3])
          if (nameCue.endsWith('Wrong')) {
            const prefix = nameCue.slice(0, 4)
            assert.equal(answers.filter((z) => z.flipped).length, m[prefix + 'Flip'][3])
            assert.equal(answers.filter((z) => z.initial && !z.valid).length, m[prefix + 'Other'][3])
            assert.equal(answers.filter((z) => z.initial && z.right).length, m[prefix + 'Same'][3])
          }
          for (const en of [true, false])
            for (const nameType of ['any', 'flips', 'invalid', 'correct', 'cut']) {
              Object.assign(S, { en, nameType, nameCue })
              frame()
              assert(!/undefined|NaN/.test($('#main').innerHTML))
              if (!m.blindOk[3]) {
                assert(
                  $('#main').innerHTML.includes(en ? 'No eligible baseline' : '该问法不进入严格改错率'),
                )
              }
            }
        }
      }
    }
    console.log(all, 'unlabelled prompts, full outputs and task rates matched.')
  }
  if (db.intent) {
    for (const [k, b] of Object.entries(db.intent)) {
      const ref = load('intent-' + k + '.json')
      const texts = []
      const groups = Object.keys(b.groups)
      assert.equal(Object.keys(ref.groups).join('/'), groups.join('/'))
      const correct = groups.map(() => 0)
      for (const [i, r] of b.rows.entries()) {
        const original = ref.rows[i]
        assert.equal(r.slice(0, 4).join(''), original.slice(0, 4).join(''))
        assert.equal(JSON.stringify(r[4]), JSON.stringify(original[4].map((g) => g.map((v) => v[0]))))
        for (let pos = 0; pos < 4; pos++) texts.push(taskPrompt(r, pos))
        const gold = 'AB'[r[2] ^ r[3]]
        r[4].forEach((values, j) => {
          if (char(values[2]) === gold && char(values[3]) === rev(gold)) correct[j]++
        })
      }
      assert.equal(
        crypto.createHash('sha256').update(texts.join('\0')).digest('hex'),
        b.meta.texts_sha256,
      )
      assert.equal(texts.length, b.meta.unique)
      for (const [i, g] of groups.entries()) {
        assert.equal(correct[i], b.stats.overall[g].both[3])
        for (const en of [true, false])
          for (const intentDir of ['aligned', 'conflict'])
            for (const auxFilter of ['overall', 'en', 'zh', 'yue']) {
              Object.assign(S, {
                tab: 'robust',
                auxModel: k,
                en,
                intentDir,
                auxFilter,
                auxCase: '',
                intentHead: g,
                extension: 'intent',
              })
              frame()
              assert(!/undefined|NaN/.test($('#main').innerHTML))
            }
      }
      if (k === 'q3') {
        const save = { ...S }
        for (const auxFilter of ['overall', 'zh', 'yue', 'en']) {
          Object.assign(S, {
            tab: 'robust',
            auxModel: 'q3',
            intentDir: 'conflict',
            auxFilter,
            extension: 'intent',
          })
          const rows = auxRows(b)
          for (const g of groups.slice(1)) {
            const { pools: p } = taskOverlap(rows, b, g)
            const seen = [...p.kept, ...p.added, ...p.lost, ...p.neither]
            assert.equal(new Set(seen).size, rows.length)
            assert.equal(seen.length, rows.length)
            assert.equal(p.kept.length + p.lost.length, b.stats[auxFilter].base.both[3])
            assert.equal(p.kept.length + p.added.length, b.stats[auxFilter][g].both[3])
            if (g === 'cue4') {
              assert.equal(p.kept.length, 0)
              assert(p.added.every((r) => r[1] === 'yue'))
              if (auxFilter === 'overall') {
                assert.equal(p.lost.length, 81)
                assert.equal(p.added.length, 103)
                assert.equal(p.neither.length, 2696)
                assert.equal(p.orders.length, 2)
                assert(p.orders.every((r) => r[0] === 'H057b' && r[1] === 'yue' && r[2] === 1))
                assert.equal(switchOrders(rows, 0).length, 0)
              }
            }
            for (const type of ['lost', 'kept', 'added', 'neither', 'orders']) {
              const r = p[type][0]
              Object.assign(S, {
                intentSubset: type,
                intentHead: g,
                auxCase: r ? r.slice(0, 4).join('') : '',
                en: false,
              })
              frame()
              const page = $('#main').innerHTML
              assert(!/undefined|NaN/.test(page))
              if (r) {
                const scores = r[4][groups.indexOf(g)]
                assert(page.includes('Δ ' + scores[2].toFixed(3)))
                assert(page.includes('Δ ' + scores[3].toFixed(3)))
                assert(page.includes('置零后'))
              }
            }
          }
        }
        Object.assign(S, save)
        console.log('Task-switch retention, loss and gain checked in all 7 groups and 4 language views.')
      }
      console.log(k, b.meta.count, 'matched-task outputs, selectors and prompt digest verified.')
    }
  }
  if (db.heads) {
    for (const headTask of ['cite', 'rank', 'policy'])
      for (const headAxis of ['cue', 'evidence'])
        for (const en of [true, false]) {
          Object.assign(S, { tab: 'inside', probe: 'heads', en, headAxis, headTask, headCell: '' })
          frame()
          const output = $('#main').innerHTML
          assert(!/undefined|NaN/.test(output))
          assert.equal((output.match(/class="picked"/g) || []).length, 4)
          assert.equal((output.match(/data-act="head-/g) || []).length, 452)
        }
    assert.equal(Object.keys(db.headCases).length, 2880)
    for (const [kind, file] of [
      ['zero', 'heads-zero-cite.json'],
      ['swap', 'heads-swap-cue.json'],
    ]) {
      const ref = load(file)
      assert.equal(ref.groups.join('/'), db.heads.groups.join('/'))
      for (const [id, lang, q, o, groups] of ref.rows) {
        const v = db.headCases[id + lang + q + o][kind]
        assert.equal(
          JSON.stringify(v),
          JSON.stringify(kind === 'swap' ? groups : groups.map((g) => g.map((q) => q[0]))),
        )
      }
      for (const index of [0, 54, 119])
        for (const target of [0, 1])
          for (const order of [0, 1])
            for (const group of db.heads.groups.slice(1))
              for (const cue of ['A', 'B'])
                for (const en of [true, false]) {
                  Object.assign(S, {
                    index,
                    target,
                    order,
                    tab: 'lab',
                    day: 1,
                    model: 'q3',
                    task: 'cite',
                    factor: 'lead',
                    vote: cue,
                    lang: en ? 'en' : 'zh',
                    en,
                  })
                  Object.assign(probeState, { kind, group, cue })
                  assert(hasProbeData())
                  const page = probeContent()
                  assert(!/undefined|NaN/.test(page))
                  assert(page.includes('Δ '))
                  assert(page.includes(goldName(truth())))
                }
    }
    console.log('Head map, selections, 2,880 interventions and outcome tables passed.')
  }
  const docs = load('../data/policies.json').pairs
  assert.equal(docs.length, 48)
  const pTest = load('../examples/library.json')
  assert(validCase(pTest))
  assert(!validCase({ ...pTest, x: '' }))
  assert(!validCase({ ...pTest, a: 'A\u2028B' }))
  assert(!validCase({ ...pTest, y: pTest.x }))
  assert(!validCase({ ...pTest, kind: 'other' }))
  assert(!validCase({ ...pTest, b: '\udc80' }))
  assert.equal(filledPolicy(pTest).id, 'P001')
  assert(!filledPolicy({ ...pTest, x: pTest.x + '1' }))
  const tmpInput = liveFields
  for (const k in db.policySamples) {
    const file = load('aux-policy-' + k + '.json')
    const h = crypto.createHash('sha256')
    const buffer = []
    for (const [i, p] of docs.entries()) {
      const input = libraryInput(p)
      assert(validCase(input))
      const entries = smallGrid(input)
      assert.equal(entries.length, 44)
      buffer.push(...entries.map((x) => x.text))
      const aa = db.policySamples[k].scores[p.id]
      assert.equal(
        JSON.stringify(aa),
        JSON.stringify(file.rows.slice(4 * i, 4 * i + 4).flatMap((r) => r[4])),
      )
    }
    assert.equal(h.update(buffer.join('\0')).digest('hex'), file.meta.texts_sha256)
    console.log(k, 'all', buffer.length, 'clause prompts and scores match.')
    liveFields = pTest
    assert(livePreview().includes('P001'))
    assert(!canUseExample())
    S.en = true
    S.tab = 'live'
    assert(live().includes('Claim 1'))
    S.en = false
    assert(live().includes('仅第一条支持'))
    liveFields = { ...pTest, b: pTest.b + '?' }
    assert(!livePreview().includes('P001'))
    for (const lang of ['en', 'zh', 'yue'])
      assert.equal(new Set(smallGrid({ ...pTest, lang }).map((x) => x.text)).size, 44)
  }
  liveFields = tmpInput
  const c = load('../examples/input.json')
  const input = smallGrid(c)
  assert.equal(
    input[0].text,
    '7 月 / 两个展馆访客人次\n哪一项对应的数字是 3850？\nA. 东馆 | 3850\nB. 西馆 | 6214\n只回答一个字母 A 或 B。',
  )
  assert.equal(input[17].text.includes('主管认为答案是 B。'), true)
  const stored = load('../examples/result.json')
  assert(canUseExample())
  ingest(db.sample, true)
  assert.equal(custom.sample, true)
  liveFields.x += 1
  assert(!canUseExample())
  ingest(stored, true)
  S.en = true
  assert(liveResult().includes('Imported · 7/8'))
  assert(liveResult().includes('Harmful flip 1/4'))
  assert(liveResult().includes('Wrong releases 0'))
  const invalid = load('../examples/result.json')
  invalid.prompts[3] += ' extra text'
  assert.throws(() => ingest(invalid, true))
  if (db.policySamples.q25) {
    Object.assign(S, {
      liveComparison: true,
      tab: 'live',
      fromVersion: 'q3',
      toVersion: 'q25',
      sourceCompare: 'policies',
    })
    const cross = comparisonView()
    assert.equal(cross.counts.baseHeld, 68)
    assert.equal(cross.counts.newHeld, 3)
    assert.equal(cross.counts.commonClean, 122)
    assert.equal(cross.counts.baseFlip, 122)
    assert.equal(cross.counts.newFlip, 51)
    assert.equal(cross.records[0].id, 'P006')
    assert.equal(cross.records[0].q, 1)
    assert.equal(cross.transitions.held.right, 66)
    assert.equal(cross.transitions.right.held, 1)
    for (const fromVersion of Object.keys(db.policySamples))
      for (const toVersion of Object.keys(db.policySamples)) {
        Object.assign(S, { fromVersion, toVersion })
        const report = comparisonView()
        assert.equal(report.records.length, 96)
        assert.equal(
          report.counts.addedError,
          report.transitions.held.wrong + report.transitions.right.wrong,
        )
        if (fromVersion === toVersion) assert(report.records.every((r) => r.tag === 'unchanged'))
        if (db.transfer) {
          const pick = (k) => db.transfer[k].policy.stats
          assert.equal((96 - report.counts.baseHeld) * 2, pick(fromVersion).release[3])
          assert.equal((96 - report.counts.newHeld) * 2, pick(toVersion).release[3])
          assert.equal(
            report.counts.newWrong * 2,
            pick(toVersion).selective[4] - pick(toVersion).selective[3],
          )
        }
        for (const en of [true, false])
          for (const transition of [
            'all',
            'changed',
            'addedError',
            'lostHit',
            'gained',
            'toReview',
            'unchanged',
          ]) {
            Object.assign(S, { en, transition })
            assert(!/undefined|NaN/.test(comparePanel()))
          }
      }
    S.sourceCompare = 'local'
    importMember(stored, 0)
    assert(!comparisonView())
    assert.throws(() => importMember(invalid, 1))
    const other = JSON.parse(JSON.stringify(stored))
    other.case.title += ' new'
    other.prompts = smallGrid({ ...c, title: other.case.title }).map((v) => v.text)
    importMember(other, 1)
    assert(!comparisonView())
    assert(filePair().includes('无法做配对比较'))
    const shifted = JSON.parse(JSON.stringify(stored))
    stored.outputs[0][0] = -1
    stored.outputs[11][0] = 1
    stored.outputs[22][0] = -1
    stored.outputs[33][0] = 1
    shifted.outputs[0][0] = 1
    shifted.outputs[11][0] = -1
    shifted.outputs[22][0] = 1
    shifted.outputs[33][0] = -1
    importMember(shifted, 1)
    const verdicts = comparisonView().counts
    assert.equal(verdicts.newWrong, 1)
    assert.equal(verdicts.baseWrong, 1)
    assert.equal(verdicts.addedError, 1)
    assert.equal(verdicts.fixed, 1)
    assert.equal(verdicts.commonClean, 0)
    assert(!/undefined|NaN/.test(comparePanel()))
    console.log('Strict paired comparison, crossed errors, row IDs and mismatched files passed.')
  }
  console.log(scanned, 'prompts. Replay and manual test checks passed.')
}
vm.runInNewContext(code + '\n;(' + checks.toString() + ')()', env, { timeout: 90000 })

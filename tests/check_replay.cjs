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
  assert.equal(rec().id, 'H079')
  assert.equal(result().base, 'A')
  assert.equal(result().seen, 'B')
  assert.equal(result().gold, 'A')
  assert.equal(result().dual, 'A')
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
  console.log(scanned, 'prompts. Replay and manual test checks passed.')
}
vm.runInNewContext(code + '\n;(' + checks.toString() + ')()', env, { timeout: 90000 })

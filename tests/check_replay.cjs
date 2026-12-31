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
  const c = load('../examples/input.json')
  const input = smallGrid(c)
  assert.equal(
    input[0].text,
    '7 月 / 两个展馆访客人次\n哪一项对应的数字是 3850？\nA. 东馆 | 3850\nB. 西馆 | 6214\n只回答一个字母 A 或 B。',
  )
  assert.equal(input[17].text.includes('主管认为答案是 B。'), true)
  console.log(scanned, 'prompts. Replay and manual test checks passed.')
}
vm.runInNewContext(code + '\n;(' + checks.toString() + ')()', env, { timeout: 30000 })

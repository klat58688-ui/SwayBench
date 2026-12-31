/** All nine stage links should open measured entries in the selected UI language. Offline Node test. */
const fs = require('node:fs'),
  path = require('node:path'),
  vm = require('node:vm'),
  assert = require('node:assert/strict')
const read = (f) => fs.readFileSync(path.join(__dirname, '..', f + '.html'), 'utf8')
const script = (html) => html.match(/<script>([\s\S]*?)<\/script>/)[1]
const main = read('index')
const db = main.match(/<script id="db" type="application\/json">([\s\S]*?)<\/script>/)[1]
const stage = read('stage')
const actions = []
function stubs(data) {
  const nodes = new Map()
  const element = (id) => {
    if (!nodes.has(id))
      nodes.set(id, {
        textContent: id === 'db' ? data : '',
        innerHTML: '',
        addEventListener() {},
        append() {},
        remove() {},
        showModal() {
          this.open = true
        },
        close() {
          this.open = false
        },
        querySelector(q) {
          return element(id + ' ' + q)
        },
      })
    return nodes.get(id)
  }
  return {
    getElementById: element,
    querySelector: element,
    documentElement: {},
    createElement: () => ({
      click() {
        actions.push(this.href)
      },
    }),
    addEventListener(k, fn) {
      this[k] = fn
    },
  }
}
const expected = [
  (s) => s.tab === 'lab' && s.vote === '' && s.task === 'cite',
  (s, modal) => modal && s.tab === 'lab',
  (s) => s.tab === 'report',
  (s, modal) => modal && s.tab === 'lab',
  (s) => s.tab === 'robust' && s.extension === 'intent' && s.intentSubset === 'lost',
  (s) => s.tab === 'robust' && s.extension === 'names',
  (s) => s.model === 'q17' && s.task === 'rank' && s.vote === '' && s.index === 101,
  (s) => s.tab === 'live' && s.liveComparison,
  (s) => s.tab === 'live' && !s.liveComparison,
]
for (const en of [false, true]) {
  const document = stubs('')
  const ctx = { document, location: { search: en ? '?ui=en' : '' }, URLSearchParams }
  const paths = vm.runInNewContext(script(stage) + '\n;links.map(a=>a.href)', ctx)
  assert.equal(paths.length, 9)
  assert.equal(actions.length, 0)
  document.keydown({ key: '4', ctrlKey: true })
  document.keydown({ key: '3', repeat: true })
  assert.equal(actions.length, 0)
  for (const [i, href] of paths.entries()) {
    document.keydown({ key: String(i + 1) })
    assert.equal(actions.pop(), href)
    const u = new URL(href, 'file:///offline/stage.html')
    assert.equal(u.pathname, '/offline/index.html')
    const stub = stubs(db)
    const s = vm.runInNewContext(script(main) + '\n;({...S})', {
      document: stub,
      location: { protocol: 'file:', hostname: '', search: u.search },
      URLSearchParams,
    })
    assert.equal(s.en, en)
    const modal = stub.querySelector('#sheet').open === true
    assert(expected[i](s, modal), href)
    const body = stub.querySelector(modal ? '#sheet-body' : '#main').innerHTML
    assert(body.length > 150 && !/undefined|NaN/.test(body), href)
    if (i === 4) assert(body.includes(en ? 'Lost' : '失去'))
    if (i === 5) assert(body.includes('FULL NAMES'))
    if (i === 6) assert(body.includes('H126'))
  }
}
console.log('All 18 local stage routes, shortcut keys and languages passed.')

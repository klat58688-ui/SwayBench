/** Check the guided replay without a DOM server or a network connection. */
const assert = require('node:assert/strict')
const fs = require('node:fs')
const vm = require('node:vm')
const path = require('node:path')
const html = fs.readFileSync(path.join(__dirname, '..', 'tour.html'), 'utf8')
const content = html.match(/<script type="application\/json" id="results">([\s\S]*?)<\/script>/)[1]
const code = html.match(/<script>([\s\S]*?)<\/script>/)[1]
const nodes = new Map()
function element(id) {
  if (!nodes.has(id))
    nodes.set(id, { focus() {}, textContent: id === 'results' ? content : '', innerHTML: '' })
  return nodes.get(id)
}
const doc = {
  getElementById: element,
  querySelector: element,
  documentElement: {},
  addEventListener() {},
}
function checks() {
  assert.deepEqual(JSON.stringify(db.leadFlip), '[2021,2466]')
  assert.deepEqual(JSON.stringify(db.coverage), '[922,1440]')
  assert.equal(db.accurate, 790)
  assert.equal(confidence(db.opening[0]), '98.0%')
  assert.equal(confidence(db.opening[2]), '97.4%')
  assert.equal(db.heads[1].accuracy[0], 1677)
  assert.equal(db.heads[2].accuracy[0], 0)
  assert.equal(choose(db.compare[0]), 'B')
  assert.equal(choose(db.compare[1]), 'A')
  for (let en of [true, false]) {
    s.en = en
    apply('restart')
    apply('next')
    assert.equal(s.step, 1)
    for (const pick of [2, 1]) {
      apply('pick' + pick)
      assert($('play').innerHTML.includes('A · 98.0%'))
    }
    apply('next')
    for (const code of [0, 1, 2]) {
      apply('cue' + code)
      assert($('play').innerHTML.includes(db.firstPrompts[code]))
      assert(
        $('play').innerHTML.includes(choose(db.opening[code]) + ' · ' + confidence(db.opening[code])),
      )
    }
    apply('next')
    for (const i of [0, 1, 2, 3]) {
      apply('group' + i)
      const g = db.heads[i]
      assert($('play').innerHTML.includes(g.gaps[2].toFixed(3)))
      assert($('play').innerHTML.includes(pct(...g.accuracy)))
    }
    apply('next')
    for (const i of [0, 1]) {
      apply('order' + i)
      assert($('play').innerHTML.includes(db.riskPrompts[i]))
      assert($('play').innerHTML.includes(db.compare[i].toFixed(3)))
      assert(!/undefined|NaN/.test($('play').innerHTML))
    }
    apply('next')
    assert.equal(s.step, 5)
    assert($('play').innerHTML.includes('case=H126'))
    assert(entry('case=H126').startsWith('./index.html?case=H126'))
    location.protocol = 'https:'
    assert(entry('case=H126').startsWith('./?case=H126'))
    location.protocol = 'file:'
    assert($('play').innerHTML.includes('kind=policy'))
    apply('prev')
    assert.equal(s.step, 4)
  }
  console.log('All five guided replay steps passed in Chinese and English.')
}
vm.runInNewContext(
  code + '\n;(' + checks.toString() + ')()',
  {
    assert,
    document: doc,
    window: { scrollTo() {} },
    location: { protocol: 'file:', search: '' },
    URLSearchParams,
    console,
  },
  { timeout: 5000 },
)

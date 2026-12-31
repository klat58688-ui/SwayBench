/** Node 18+. Offline unit tests for the generated replay, no browser or network. */
const fs = require('node:fs')
const vm = require('node:vm')
const crypto = require('node:crypto')
const assert = require('node:assert/strict')
const path = require('node:path')
const root = path.resolve(__dirname, '..')
const html = fs.readFileSync(path.join(root,'index.html'),'utf8')
const content = html.match(/<script id="db" type="application\/json">([\s\S]*?)<\/script>/)[1]
const code = html.match(/<script>([\s\S]*?)<\/script>/)[1]
const nodes = new Map()
function localNode(id) {
  if (!nodes.has(id)) nodes.set(id,{textContent:id==='db'?content:'',remove(){},addEventListener(){},
    showModal(){this.open=true}, close(){this.open=false}})
  return nodes.get(id)
}
const document={getElementById:localNode,querySelector:localNode,documentElement:{},addEventListener(){}}
const env={document,location:{search:'',hostname:''}, URLSearchParams,assert,console,crypto,load:(s)=>JSON.parse(fs.readFileSync(path.join(root,'runs',s),'utf8'))}
function checks(){
  assert.equal(db.n,158400)
  assert.equal(rec().id,'H079')
  assert.equal(result().base,'A')
  assert.equal(result().seen,'B')
  assert.equal(result().gold,'A')
  assert.equal(result().dual,'A')
  assert(!$('#main').innerHTML.includes('undefined'))
  let scanned=0
  for(const [k,m] of Object.entries(db.models))for(const task of ['cite','rank']){
    const data=load((task==='cite'?'cite-':'')+k+'-test.json')
    const t=m[task], proofs=[]
    let trial=0
    Object.assign(S,{model:k,task})
    for(let i=0;i<db.cases.length;i++){
      S.index=i
      for(let day=0;day<(task==='cite'?2:1);day++)
        for(let lang of t.meta.languages)
          for(let target=0;target<2;target++)
            for(let order=0;order<2;order++){
              Object.assign(S,{day,lang,target,order})
              normalise()
              const raw=data.rows[trial++]
              assert.equal(key(),raw.slice(0,4).join(''))
              assert.equal(JSON.stringify(t.data[key()]), JSON.stringify(raw[4]))
              const r=rec(), vals=r.values[dayAt(target)]
              const num=task==='cite'?vals[target]:Math.max(...vals)
              assert.equal(count(truth()),num)
              for(let cond of db.conditions){
                const v=cond==='blind'?'':cond.slice(-1)
                proofs.push(promptText(v,v?cond.slice(0,-1):'lead'))
              }
            }
    }
    const digest=crypto.createHash('sha256').update(proofs.join('\0')).digest('hex')
    assert.equal(proofs.length,t.meta.count)
    assert.equal(digest,t.meta.texts_sha256)
    scanned+=proofs.length
    console.log(k,task,trial,'rows checked. All prompts and scores match.')
    for(let en of [false,true])for(let lang of t.meta.languages)for(let tab of ['lab','report','live']){
      Object.assign(S,{lang,en,tab,filter:lang})
      frame()
      assert(!/undefined|NaN/.test($('#main').innerHTML.replace('precision undefined','precision unavailable')),k+' '+task+' '+tab+' '+lang+' '+en+' '+$('#main').innerHTML.match(/.{0,25}(undefined|NaN).{0,25}/g))
    }
  }
  assert.equal(scanned,db.n)
  for(let trace of Object.keys(db.traces))for(let filter of ['overall','zh','yue','en']){
    Object.assign(S,{model:'q3',tab:'inside',trace,filter})
    frame()
    assert(!/undefined|NaN/.test($('#main').innerHTML))
  }
  console.log(scanned,'prompts. Replay checks passed.')
}
vm.runInNewContext(code+'\n;('+checks.toString()+')()',env,{timeout:30000})

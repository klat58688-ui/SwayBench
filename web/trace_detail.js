let traceState = null
function layerInfo(k) {
  const { y1, y2, depth, interval } = traceState
  const detail = (v, pos) => {
    const v0 = v.toFixed(2) + ' pp'
    if (!interval) return v0
    const [, lo, hi] = interval[pos]
    return `${v0} <small>[${lo.toFixed(2)}, ${hi.toFixed(2)}]</small>`
  }
  return `<b>L${k}</b><span>${T('字母位置', 'Cue')}　${detail(y1[k], k + 1)}</span><span>${T('后续注意力', 'Attention')}　${detail(y2[k - 1], k + 1 + depth)}</span>`
}
function traceLayer(k) {
  if (!traceState || !$('#traceCursor')) return
  S.traceLayer = Math.max(1, Math.min(traceState.depth, Math.round(k)))
  $('#traceSlider').value = S.traceLayer
  $('#traceCursor').setAttribute('d', `M${58 + (992 * S.traceLayer) / traceState.depth} 22V260`)
  $('#traceDetail').innerHTML = layerInfo(S.traceLayer)
  if ($('#cueBands')) $('#cueBands').innerHTML = acrossCues(S.traceLayer)
}
document.addEventListener('input', (e) => {
  if (e.target.id === 'traceSlider') traceLayer(Number(e.target.value))
})
document.addEventListener('click', (e) => {
  const chart = e.target.closest('#tracePlot')
  if (!chart || !traceState) return
  const box = chart.getBoundingClientRect()
  traceLayer(((((e.clientX - box.left) * 1100) / box.width - 58) * traceState.depth) / 992)
})

function acrossCues(k) {
  const b = db['layer-bands']
  if (!b || traceState.single) return ''
  const group = b.views[S.filter]
  const label = { lead: roles().lead, peer: roles().peer, mark: roles().mark }
  const name = (key) =>
    key
      .split('-')
      .map((c) => label[c])
      .join(' − ')
  const caption = T('同一层，换三种提示来源', 'Compare sources at one layer')
  const rows = b.series
    .map((c) => {
      const r = group[c][k - 1]
      const peak = group[c].reduce((a, x, i) => (x[0] > group[c][a][0] ? i : a), 0)
      const freq = (100 * group[c][peak][3]) / b.draws
      return `<tr class="${S.trace === c ? 'active' : ''}"><td>${name(c)}</td><td>${pp(r[0], 2)}</td><td>${bounds(r, 2)}</td><td>L${peak + 1}</td><td>${pct(freq)}</td></tr>`
    })
    .join('')
  return `<div class="between row"><h2>${caption}</h2><span class="tag">L${k} · ${S.filter === 'overall' ? T('全部问法', 'All prompts') : opts()[S.filter]}</span></div>
 <p class="caption after">${T('上方滑块联动下表。仅比较提示字母之后的注意力输出。每个差值都使用同一批题。', 'Use the slider above to update this table. Each contrast compares post-cue attention on the same cases.')}</p>
 <div class="tbl after"><table><thead><tr>${[T('提示或配对差值', 'Source or paired difference'), 'L' + k, T('95% 同时区间，百分点', '95% simultaneous band, pp'), T('峰值层号', 'Peak layer'), T('重采样仍居首', 'Peak stability')].map((t) => '<th>' + t + '</th>').join('')}</tr></thead><tbody>${rows}</tbody></table></div>
 <p class="caption after">${T('每次按 120 对日期整组重采样，取全部 28 层、4 种语言汇总方式、6 行对照中最大的绝对偏差。用 5,000 次最大偏差的第 95 百分位构造近似同时区间。', 'Each draw resamples 120 date pairs and takes the largest absolute deviation over 28 layers, four language views and six series. Use the 95th percentile of 5,000 draws as the common half-width.')} ±${b.radius.toFixed(2)} pp.</p>
 <p class="caption">${T('最后一列是本批峰值层在重采样中仍排第一的频率。差值行取逐层差值的最大值。措辞与分词也随来源变化。', 'The last column counts how often the observed peak remained first. Contrast rows use the largest layer-wise difference. Wording and tokenization also vary by source.')}</p>
 <div class="row rule">${btn('exportBands', icon('save') + T('导出跨层对照', 'Export layer comparisons'), 'textbtn')}</div>`
}

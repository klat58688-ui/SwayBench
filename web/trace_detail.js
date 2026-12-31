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

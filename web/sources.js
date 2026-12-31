/* Independently recorded source positions. Derived subset, no endorsement. */
function sourceRecord() {
  const c = rec(),
    day = dayAt(S.target),
    key = c.id + 'ab'[day]
  const { rows, ...notice } = db.archive
  return {
    ...notice,
    key,
    date: c.days[day],
    column: c.column,
    selected: notice.columns[c.column],
    rows: [0, 1].map((i) => ({ ...rows[key][i ^ S.order], choice: 'AB'[i] })),
  }
}
function showSource() {
  const src = sourceRecord()
  const index = ['zh', 'yue', 'en'].indexOf(S.lang)
  const headings = S.en ? src.columns : db.words.zh.fields
  const rowHead = src.rows.map((r) => `<th>${r.choice} · ${esc(r.names[index])}</th>`).join('')
  const body = headings
    .map(
      (name, i) =>
        `<tr class="${i === src.column ? 'active' : ''}"><td>${esc(name)}${i === src.column ? ' ✓' : ''}</td>${src.rows.map((r) => `<td class="${i === src.column ? 'good' : ''}">${fmt(r.counts[i])}</td>`).join('')}</tr>`,
    )
    .join('')
  const sourceLabels = ['简体中文', '繁體中文', 'English']
  const files = src.sources
    .map(
      (url, j) => `<article class="sourceFact">
 <div class="row between"><strong>${sourceLabels[j]}</strong><a href="${esc(url)}" rel="noreferrer" target="_blank">${T('下载当日更新的 CSV', 'Current CSV')} ↗</a></div>
 ${src.rows.map((r) => `<div class="mono">${r.choice} · #${r.records[j]} &nbsp; ${esc(r.date)} · ${esc(r.names[j])} · ${esc(r.flows[j])}</div>`).join('')}
 <small class="mono">SHA-256 · ${src.sha256[j]}</small></article>`,
    )
    .join('')
  openSheet(
    T('核对日报原行', 'Check source records') + ' · ' + src.key,
    `<p class="caption">${src.date} · ${esc(src.rows[0].flows[S.en ? 2 : 0])} · ${T('单位为人次。勾选的是送入模型的字段。', 'Passenger trips. The check marks the field sent to the model.')}</p>
 <div class="tbl after"><table><thead><tr><th>${T('日报分项', 'Passenger type')}</th>${rowHead}</tr></thead><tbody>${body}</tbody></table></div>
 <p class="caption after">${T('每个口岸前三项之和等于总计。收集时按日期、方向和四项人次对齐三份数据。主管意见为实验构造。', 'For each port the three components sum to the total. We matched date, flow and four counts across the three files. Opinions are fictional.')}</p>
 <div class="row after">${btn('sourceData', icon('save') + T('导出两行及出处', 'Export both records'), 'btn strong')}<a target="_blank" rel="noreferrer" href="${href}">DATA.GOV.HK ↗</a>
 <a href="https://github.com/klat58688-ui/SwayBench/blob/main/data/SOURCES.md" target="_blank" rel="noreferrer">${T('复核方法', 'How to verify')} ↗</a></div>
 <h3 class="rule">${T('采集快照', 'Snapshot')} · ${src.fileDate}</h3>
 <p class="caption">${T('序号从 1 开始，包含表头。下方为采集时的行号和文件摘要。官方文件持续更新，请按日期、口岸和方向核对。', 'One-based record numbers include the header. Digests and positions refer to the original snapshot. Published files change. Look up date, control point and direction.')}</p>
 ${files}<p class="caption rule">${esc(src.credit)}</p>`,
  )
}

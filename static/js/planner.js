function scenarioFields(label, format) {
  const select = (name, values, selected) => `<label>${name}<select name="${name}">${options(values, selected)}</select></label>`;
  const list = (count, from, display) => Array.from({length: count}, (_, i) => [i + from, display(i + from)]);
  const months = new Intl.DateTimeFormat('en', {month: 'long', timeZone: 'UTC'});
  return `<fieldset class="card planner-scenario" data-scenario="${label}"><legend>Scenario ${label}</legend>
    <div class="form-grid">
      <label>Page total likes<input name="Page total likes" type="number" min="1" max="1000000000" value="120000" required></label>
      ${select('Type', ['Photo','Video','Status','Link'].map(x => [x,x]), format)}
      ${select('Category', [[1,'Action'],[2,'Product'],[3,'Inspiration']], 2)}
      ${select('Post Month', list(12, 1, m => months.format(new Date(Date.UTC(2020, m - 1, 1)))), 10)}
      ${select('Post Weekday', ['Sunday','Monday','Tuesday','Wednesday','Thursday','Friday','Saturday'].map((d,i) => [i+1,d]), 5)}
      ${select('Post Hour', list(24, 0, hour => `${String(hour).padStart(2,'0')}:00`), 18)}
      ${select('Paid', [[0,'Organic'],[1,'Promoted']], 0)}
    </div></fieldset>`;
}

function plannerResults(result) {
  const source = result.dataset === 'builtin' ? 'UCI Facebook Live Sellers in Thailand' : 'Uploaded dataset';
  const dates = result.matched_date_range.join(' to ') || 'No posts in this date range';
  const labels = {ai: 'AI editorial feedback', local: 'Local draft review', fallback: 'Local draft review · AI unavailable'};
  const displayNames = {'Type':'Format', 'Category':'Category code', 'Post Month':'Month', 'Post Weekday':'Weekday code (Sunday = 1)', 'Post Hour':'Hour', 'Paid':'Promotion'};
  const [a,b] = result.scenarios;
  const difference = a.evidence.median === null || b.evidence.median === null
    ? null : b.evidence.median - a.evidence.median;
  const finding = difference === null ? 'There are too few matching posts for a median comparison.'
    : difference === 0 ? 'The two historical cohorts have the same median.'
      : `Scenario ${difference > 0 ? 'B' : 'A'} matched a historical cohort with a median ${fmt(Math.abs(difference),1)} interactions higher.`;
  const cards = result.scenarios.map(({label, inputs, evidence, estimate}) => {
    const observed = evidence.median === null
      ? `<p>Fewer than ${evidence.minimum} matching posts. Median and spread are withheld.</p>`
      : `<p><strong>${fmt(evidence.median, 1)}</strong> median interactions · middle half ${fmt(evidence.q25, 1)}–${fmt(evidence.q75, 1)}</p>`;
    return card(`Scenario ${label} · ${escapeHTML(inputs.Type)}`, escapeHTML(evidence.scope),
      `<div class="planner-metrics"><h3>Historical evidence</h3><p>${fmt(evidence.posts)} matching posts</p>${observed}
      <h3>Experimental estimate</h3><p><strong>${fmt(estimate.interactions,1)}</strong> interactions · ${escapeHTML(estimate.model)}</p>
      ${estimate.warning ? `<p>${escapeHTML(estimate.warning)}</p>` : ''}</div>
      <details class="planner-inputs"><summary>Scenario inputs</summary><dl>
        ${Object.entries(inputs).map(([key,value]) => `<dt>${escapeHTML(displayNames[key] || key)}</dt>
          <dd>${escapeHTML(key === 'Paid' ? (value ? 'Promoted' : 'Organic') : value)}</dd>`).join('')}
      </dl></details>`);
  }).join('');
  return `<div class="grid equal">${cards}</div>
    <div class="insight"><div><strong>Historical comparison</strong><p>${finding} Use the sample counts and spread when interpreting the comparison.</p></div></div>
    <p class="planner-source">${source} · ${escapeHTML(dates)}.
      ${result.start || result.end ? `Requested dates ${escapeHTML(result.start || 'earliest')} to ${escapeHTML(result.end || 'latest')}.` : ''}
      Historical groups match format and, when supported, weekday and six-hour window.
      Recorded timezones are unspecified. Estimates use Facebook Metrics (2014) with a held-out MAE of
      ${fmt(result.scenarios[0].estimate.test_mae, 1)} interactions. Draft wording is used for editorial review.</p>
    ${card(labels[result.feedback_mode], 'Editorial suggestions for the draft',
      `<ul class="planner-feedback">${result.feedback.map(item => `<li>${escapeHTML(item.text)}
      ${item.excerpt ? `<q>${escapeHTML(item.excerpt)}</q>` : ''}</li>`).join('')}</ul>`)}
    <details class="card planner-draft"><summary>Reviewed draft</summary><p>${escapeHTML(result.draft)}</p></details>`;
}

function planner() {
  const root = $('#view');
  root.innerHTML = `<div class="planner">
    <form id="planner-form">
      ${card('Post draft', 'Use one draft across both scenarios.',
        '<label for="plan-draft">Draft text</label><textarea id="plan-draft" name="draft" rows="5" required maxlength="3000" placeholder="Paste your Facebook post draft here"></textarea>')}
      <div class="grid equal planner-scenarios">${scenarioFields('A','Photo')}${scenarioFields('B','Video')}</div>
      ${card('Historical dataset', 'The same date range is used for both scenarios.',
        '<div class="form-grid planner-filters"><label>Dataset<select name="dataset"><option value="builtin">Facebook Live Sellers · UCI</option><option value="uploaded">My uploaded dataset</option></select></label><label>From<input name="start" type="date"></label><label>To<input name="end" type="date"></label></div>')}
      <div class="planner-actions"><button class="button" type="submit">Compare scenarios</button>
        <label id="planner-ai" hidden><input name="ai" type="checkbox"> Send this draft and aggregate evidence to OpenAI for AI feedback</label>
        <span id="planner-local" class="source-note"></span>
      </div>
    </form>
    <section id="planner-result" aria-label="Comparison results"></section>
    ${card('Saved plans', 'Plans belong to this browser session.', '<div id="plan-list">Loading saved plans…</div>')}
  </div>`;
  const form = root.querySelector('#planner-form');
  const result = root.querySelector('#planner-result');
  const list = root.querySelector('#plan-list');
  let revision = 0;
  const active = () => form.isConnected;
  const send = (url, payload) => api(url, {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(payload)});
  const fields = name => Object.fromEntries([...form.querySelectorAll(`[data-scenario="${name}"] [name]`)].map(el => [el.name,el.value]));
  async function refresh() {
    try {
      const saved = await api('/api/plans');
      if (!active()) return;
      root.querySelector('#planner-ai').hidden = !saved.ai_available;
      root.querySelector('#planner-local').textContent = saved.ai_available ? '' : 'Local draft review is available. AI feedback requires server configuration.';
      list.innerHTML = saved.items.length ? saved.items.map(item => `<button type="button" class="planner-saved" data-id="${escapeHTML(item.id)}">
        <strong>${escapeHTML(item.title)}</strong><small>${escapeHTML(new Date(item.created_at).toLocaleString())}</small></button>`).join('')
        : '<p>No saved plans yet.</p>';
    } catch (error) { if (active()) list.textContent = error.message; }
  }
  form.onsubmit = async event => {
    event.preventDefault();
    notice('');
    const current = ++revision;
    const button = event.submitter;
    button.disabled = true;
    result.innerHTML = '<p class="planner-status" role="status">Comparing scenarios…</p>';
    try {
      const fieldsFromForm = new FormData(form);
      const {comparison, receipt} = await send('/api/plans/compare', {
        draft:fieldsFromForm.get('draft'), dataset:fieldsFromForm.get('dataset'),
        start:fieldsFromForm.get('start'), end:fieldsFromForm.get('end'),
        a:fields('A'), b:fields('B'), use_ai:fieldsFromForm.has('ai')
      });
      if (!active() || current !== revision) return;
      result.innerHTML = `<h2 class="planner-result-heading">Scenario comparison</h2>${plannerResults(comparison)}
        <form id="save-plan" class="card planner-save"><label>Plan name<input name="title" maxlength="100" required placeholder="Name this comparison"></label>
        <button class="button" type="submit">Save plan</button><output role="status"></output></form>`;
      const save = result.querySelector('#save-plan');
      save.onsubmit = async event => {
        event.preventDefault();
        const saveButton = event.submitter;
        const status = save.querySelector('output');
        saveButton.disabled = true;
        try {
          await send('/api/plans', {title:new FormData(save).get('title'), receipt});
          status.textContent = 'Plan saved.';
          refresh();
        } catch (error) { status.textContent = error.message; saveButton.disabled = false; }
      };
      result.querySelector('h2').scrollIntoView({block:'start'});
    } catch (error) {
      if (active() && current === revision) { result.textContent = ''; notice(error.message); }
    } finally { button.disabled = false; }
  };
  list.onclick = async event => {
    const button = event.target.closest('[data-id]');
    if (!button) return;
    const current = ++revision;
    notice('');
    try {
      const saved = await api('/api/plans/' + encodeURIComponent(button.dataset.id));
      if (!active() || current !== revision) return;
      result.innerHTML = `<h2 class="planner-result-heading">${escapeHTML(saved.title)}</h2>${plannerResults(saved.comparison)}`;
      result.querySelector('h2').scrollIntoView({block:'start'});
    } catch (error) { if (active() && current === revision) notice(error.message); }
  };
  refresh();
}

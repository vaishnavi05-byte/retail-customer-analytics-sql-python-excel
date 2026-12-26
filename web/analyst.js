// Deliberately independent of dashboard filters. The API accepts one question only.
function setupAnalyst() {
  const examples = [
    'Give me an executive summary',
    'How concentrated are sales among the top 50 SKUs?',
    'How many high value customers are inactive?',
    'What was the 90-day repeat purchase rate?',
    'Which month had the highest net sales?'
  ];
  const dialog = $('#analyst'), form = $('#question-form'), input = $('#question');
  const submit = form.querySelector('[type="submit"]'), clear = $('#clear-analyst');
  const status = $('#analyst-status'), result = $('#analyst-result');
  const prompts = $('#analyst-suggestions'), error = $('#analyst-error');
  let controller, connected = false;

  function suggest(questions, title = 'Try a question', select) {
    prompts.innerHTML = `<h3>${esc(title)}</h3>`;
    for (const question of questions) {
      const button = document.createElement('button');
      button.type = 'button';
      button.innerHTML = `<span>${esc(question)}</span>${icon('arrow')}`;
      button.onclick = () => {
        if (select) return select(question);
        input.value = question;
        form.requestSubmit();
      };
      prompts.append(button);
    }
  }

  function showAnswer(body) {
    if (!body.findings?.length || typeof body.summary !== 'string') throw new Error();
    result.innerHTML = `<h3>${esc(body.question)}</h3>
      <p class="answer">${esc(body.summary)}</p>
      <p class="provenance">${esc(body.period)} · ${esc(body.engine)}</p>
      ${body.goal === 'brief' && connected ? `<a class="inline-link" href="/api/brief" target="_blank" rel="noopener">Open executive brief ${icon('external')}</a>` : ''}
      ${body.findings.map(finding => evidence(finding, body.summary)).join('')}`;
  }

  async function showStaticBrief() {
    connected = false;
    $('#analyst-engine').textContent = '';
    form.hidden = true;
    status.textContent = 'Snapshot mode · Explore saved answers and SQL. The local analyst service is required for new questions.';
    const retry = document.createElement('button');
    retry.type = 'button';
    retry.textContent = 'Check connection again';
    retry.onclick = connect;
    try {
      const {ok, body} = await request('analyst-snapshot.json', {}, 4500);
      if (!ok || !body.examples?.length) throw new Error();
      const saved = new Map(body.examples.map(response => [response.question, response]));
      suggest([...saved.keys()], 'Saved questions', question => {
        showAnswer(saved.get(question));
        result.focus({preventScroll: true});
        result.scrollIntoView({block: 'start'});
      });
      showAnswer(body.examples[0]);
      prompts.prepend(retry);
      result.before(prompts);
    } catch {
      status.textContent = 'The analyst and saved answers are unavailable. Check your connection or explore the dashboard charts.';
      result.replaceChildren();
      prompts.replaceChildren(retry);
    }
  }

  function evidence(finding, summary) {
    const {title, answer, sql, params, rows, note} = finding;
    const code = value => `<pre tabindex="0"><code>${esc(value)}</code></pre>`;
    return `<section class="finding">
      <h4>${esc(title)}</h4>${answer === summary ? '' : `<p>${esc(answer)}</p>`}
      ${note ? `<p class="finding-note">${esc(note)}</p>` : ''}
      <details><summary>View SQL and evidence</summary>
        <h5>SQL</h5>${code(sql)}
        <h5>Parameters</h5>${Object.keys(params).length ? code(JSON.stringify(params, null, 2)) : '<p>None</p>'}
        <h5>Result rows</h5>${code(JSON.stringify(rows, null, 2))}
      </details>
    </section>`;
  }

  async function request(path, options, delay) {
    const requestController = new AbortController();
    controller = requestController;
    const timer = setTimeout(() => requestController.abort(), delay);
    try {
      const response = await fetch(path, {...options, signal: requestController.signal, cache: 'no-store'});
      const body = await response.json();
      return {ok: response.ok, body};
    } finally {
      clearTimeout(timer);
      controller = null;
    }
  }

  async function connect() {
    if (controller) return;
    status.textContent = 'Connecting to the analyst…';
    error.textContent = '';
    prompts.replaceChildren();
    try {
      const {ok, body} = await request('/api/health', {}, 4500);
      if (!ok || body.status !== 'ok') throw new Error();
      connected = true;
      $('#analyst-engine').textContent = body.engine || '';
      result.after(prompts);
      clear.hidden = true;
      result.replaceChildren();
      $('.analyst-body').scrollTop = 0;
      status.textContent = '';
      form.hidden = false;
      suggest(examples);
      if (dialog.open && !matchMedia('(pointer: coarse)').matches) input.focus();
    } catch {
      await showStaticBrief();
    }
  }

  async function analyse(question) {
    const retryMessage = 'The analyst could not answer. Please try again or choose an example.';
    submit.disabled = input.readOnly = true;
    clear.hidden = true;
    status.textContent = 'Checking the retail snapshot…';
    error.textContent = '';
    prompts.replaceChildren();
    result.replaceChildren();
    $('.analyst-body').scrollTop = 0;
    try {
      const {ok, body} = await request('/api/analyse', {
        method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({question})
      }, 30000);
      status.textContent = '';
      if (!ok) {
        error.textContent = typeof body.detail === 'string' ? body.detail : retryMessage;
        suggest(examples);
        return;
      }
      showAnswer(body);
      suggest(body.followups?.length ? body.followups : examples, 'Ask another question');
      input.value = '';
      if (dialog.open) result.focus({preventScroll: true});
    } catch {
      status.textContent = '';
      error.textContent = 'No answer received. Check the analyst connection and try again.';
      suggest(examples);
      const retry = document.createElement('button');
      retry.type = 'button';
      retry.textContent = 'Check connection again';
      retry.onclick = connect;
      prompts.prepend(retry);
    } finally {
      submit.disabled = input.readOnly = false;
      clear.hidden = false;
      if (error.textContent && dialog.open) input.focus();
    }
  }

  form.onsubmit = event => {
    event.preventDefault();
    if (!connected || controller) return;
    const question = input.value.trim();
    if (!question) {
      error.textContent = 'Enter a question or choose an example.';
      input.focus();
      return;
    }
    analyse(question);
  };
  input.onkeydown = event => {
    if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) {
      event.preventDefault();
      form.requestSubmit();
    }
  };
  clear.onclick = () => {
    result.replaceChildren();
    input.value = error.textContent = '';
    $('.analyst-body').scrollTop = 0;
    clear.hidden = true;
    suggest(examples);
    input.focus();
  };
  $('#ask-analyst').onclick = () => {
    dialog.showModal();
    if (!connected) connect();
  };
  $('#close-analyst').onclick = () => dialog.close();
}

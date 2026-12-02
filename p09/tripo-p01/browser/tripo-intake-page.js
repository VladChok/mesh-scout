(() => {
  const {MAX_BYTES, PORT, validateGLB, hash} = TripoIntake;
  const byId = id => document.getElementById(id);
  const form = byId('intake'), input = byId('model'), target = byId('target');
  const send = byId('send'), cancel = byId('cancel'), check = byId('check');
  const status = byId('status'), receipt = byId('receipt');
  const errors = {
    INVALID_GLB:'Выбери самодостаточный GLB 2.0 до 32 МиБ.',
    EXTERNAL_RESOURCE:'Экспортируй GLB с вложенными ресурсами. Внешние файлы не передаются.',
    SOURCE_CHANGED:'Не удалось подтвердить выбранный файл. Выбери его заново.',
    BRIDGE_UNAVAILABLE:'Bridge выбранной программы недоступен. Проверь локальный получатель и сопряжение.',
    REVIEW_RECOVERY_HOLD:'Работу блокирует открытое восстановление Mesh Scout.',
    RECOVERY_LOCAL_BUSY_HOLD:'Дождись завершения захвата или передачи Mesh Scout.',
    REVIEW_BUSY:'Заверши активный Preview Mesh Scout.',
    UNAVAILABLE:'Mesh Scout не смог подтвердить исходный файл или состояние передачи.'
  };
  let selected = null, generation = 0, inFlight = false, available = false;
  let url, port;
  function revoke() {
    if (url) URL.revokeObjectURL(url);
    url = undefined;
  }
  function controls() {
    input.disabled = inFlight;
    target.disabled = inFlight;
    send.disabled = inFlight || !available || !selected;
  }
  function showRecord(record) {
    receipt.hidden = !record;
    byId('receipt-target').textContent = record?.target === 'maya' ? 'Maya' : (record ? 'Blender' : '');
    byId('job-id').textContent = record?.jobId ?? '—';
    byId('source-hash').textContent = record?.sha256 ?? '';
  }

  const ownerGesture = event => event.isTrusted && navigator.userActivation.isActive;

  function render(result) {
    const {state, record, code, text, percent} = result;
    if (['validating','connecting','sending','waiting'].includes(state)) {
      status.textContent = ({validating:'Проверяю исходный GLB…', connecting:'Подключаюсь к локальному Bridge…',
        sending:'Передаю исходный GLB… ' + percent + '%', waiting:'Ожидаю подтверждение импорта…'})[state];
      if (record) showRecord(record);
      return;
    }
    inFlight = false;
    available = ['idle','done','error','cancelled'].includes(state);
    cancel.disabled = true;
    check.hidden = state !== 'hold' && state !== 'busy';
    revoke();
    if (record) showRecord(record);
    if (state === 'done') {
      selected = null;
      input.value = '';
    }
    status.textContent = ({
      idle:'Выбери файл и получателя.',
      cancelled:'Отмена подтверждена.',
      busy:'Другая операция импорта исходного GLB ещё выполняется.',
      hold:'Исход предыдущей передачи не подтверждён. Проверь состояние задания.',
      unavailable:'Недоступно состояние локальной попытки. Закрой и снова открой вкладку.',
      done:text,
      error:text || errors[code] || errors.UNAVAILABLE
    })[state] || errors.UNAVAILABLE;
    controls();
  }

  function connect() {
    const current = chrome.runtime.connect({name:PORT});
    current.onMessage.addListener(render);
    current.onDisconnect.addListener(() => {
      // A worker restart or tab disconnect cannot authorize sending the file again.
      if (current !== port) return;
      render({state:'unavailable'});
    });
    current.postMessage({type:'status'});
    return current;
  }
  port = connect();

  input.addEventListener('change', async () => {
    const file = input.files?.[0], selection = ++generation;
    selected = null;
    showRecord(null);
    controls();
    if (!file) return;
    try {
      if (!/\.glb$/i.test(file.name) || file.size > MAX_BYTES) throw Error('INVALID_GLB');
      status.textContent = 'Проверяю выбранный GLB…';
      const bytes = new Uint8Array(await file.arrayBuffer());
      validateGLB(bytes);
      const digest = await hash(bytes);
      if (generation !== selection) return;
      selected = {file, sha256:digest};
      showRecord({target:target.value, sha256:digest});
      status.textContent = available ? 'Файл готов к отправке.' : 'Сначала проверь состояние предыдущей передачи.';
      controls();
    } catch (error) {
      if (generation === selection) status.textContent = errors[error?.message] || errors.INVALID_GLB;
    }
  });
  target.addEventListener('change', () => {
    if (selected) showRecord({target:target.value, sha256:selected.sha256});
  });

  form.addEventListener('submit', event => {
    event.preventDefault();
    if (!ownerGesture(event) || !available || inFlight || !selected) return;
    const {file, sha256} = selected;
    url = URL.createObjectURL(file);
    inFlight = true;
    cancel.disabled = false;
    check.hidden = true;
    controls();
    port.postMessage({type:'start', confirmed:true, target:target.value, size:file.size, sha256, url});
  });
  cancel.addEventListener('click', event => {
    if (!ownerGesture(event) || !inFlight) return;
    cancel.disabled = true;
    status.textContent = 'Проверяю отмену…';
    port.postMessage({type:'cancel'});
  });
  check.addEventListener('click', event => {
    if (!ownerGesture(event) || inFlight) return;
    inFlight = true;
    check.hidden = true;
    controls();
    port.postMessage({type:'check', confirmed:true});
  });
  window.addEventListener('pagehide', () => {
    revoke();
    port.disconnect();
  }, {once:true});
})();

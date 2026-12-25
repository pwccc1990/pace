/* Pace 配速英语 · 前端（原生 JS，无构建步骤） */
(function () {
  'use strict';
  const $ = (s, el = document) => el.querySelector(s);
  const $$ = (s, el = document) => Array.from(el.querySelectorAll(s));
  const view = $('#view'), topbar = $('#topbar'), tabbar = $('#tabbar'), toastEl = $('#toast');

  const esc = (s) => String(s == null ? '' : s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

  // ------------------------------------------------------------------ 图标
  const svg = (inner, extra = '') => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" ${extra}>${inner}</svg>`;
  const ICONS = {
    cards: svg('<rect x="3.5" y="6" width="13" height="15" rx="2.5"/><path d="M8 3h9.5A2.5 2.5 0 0 1 20 5.5V17"/><path d="M7 11.5h6M7 15.5h4"/>'),
    headphones: svg('<path d="M4 14v-2a8 8 0 0 1 16 0v2"/><rect x="3" y="13" width="4.5" height="7" rx="2"/><rect x="16.5" y="13" width="4.5" height="7" rx="2"/>'),
    mic: svg('<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5.5 11a6.5 6.5 0 0 0 13 0"/><path d="M12 17.5V21M9 21h6"/>'),
    check: svg('<path d="M5 12.5l4.5 4.5L19 7.5"/>'),
    pen: svg('<path d="M4 20h4.5L19.5 9 15 4.5 4 15.5V20z"/><path d="M13.5 6l4.5 4.5"/>'),
    dot: svg('<circle cx="12" cy="12" r="5"/>'),
    speaker: svg('<path d="M4 9.5v5h3.8l4.7 4V5.5l-4.7 4H4z"/><path d="M16 9a4.5 4.5 0 0 1 0 6"/><path d="M18.5 6.5a8 8 0 0 1 0 11"/>'),
    play: svg('<path d="M8 5.5v13l10.5-6.5L8 5.5z" fill="currentColor"/>'),
    stop: svg('<rect x="7" y="7" width="10" height="10" rx="2" fill="currentColor"/>'),
    pause: svg('<rect x="7" y="6" width="3.5" height="12" rx="1" fill="currentColor"/><rect x="13.5" y="6" width="3.5" height="12" rx="1" fill="currentColor"/>'),
    arrowLeft: svg('<path d="M15 18l-6-6 6-6"/>'),
    cal: svg('<rect x="3.5" y="5" width="17" height="15.5" rx="3"/><path d="M3.5 10h17M8 3v4M16 3v4"/><path d="M8 14h3"/>'),
    book: svg('<path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H20v15.5H6.5A2.5 2.5 0 0 0 4 21V5.5z"/><path d="M4 18.5A2.5 2.5 0 0 1 6.5 16H20"/>'),
    chart: svg('<path d="M4 20V4"/><path d="M4 20h16"/><rect x="7.5" y="12" width="3" height="5" rx="1"/><rect x="13" y="8" width="3" height="9" rx="1"/><rect x="18" y="5" width="2.5" height="12" rx="1"/>'),
    user: svg('<circle cx="12" cy="8.5" r="4"/><path d="M4.5 20a7.5 7.5 0 0 1 15 0"/>'),
    chevron: svg('<path d="M9 6l6 6-6 6"/>'),
    ok: svg('<path d="M5 12.5l4.5 4.5L19 7.5"/>'),
    no: svg('<path d="M6 6l12 12M18 6L6 18"/>'),
    x: svg('<path d="M6 6l12 12M18 6L6 18"/>'),
    lock: svg('<rect x="5" y="11" width="14" height="9.5" rx="2.5"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/>'),
  };
  const icon = (n) => ICONS[n] || ICONS.dot;

  const SKILL_LABELS = {
    'pron.th': 'th 音', 'pron.linking': '连读', 'pron.rhythm': '节奏与重音', 'pron.stress': '句子重音', 'pron.intonation': '语调',
    'listen.gist': '听大意', 'listen.detail': '听细节',
    'writing.grammar': '句子语法', 'writing.vocab': '用词多样', 'writing.coherence': '连贯衔接', 'writing.relevance': '切题展开',
    'grammar.past_tense': '一般过去时', 'grammar.articles': '冠词', 'grammar.prepositions_time': '时间介词',
    'grammar.comparatives': '比较级与最高级', 'grammar.present_perfect': '现在完成时', 'grammar.conditionals': '条件句',
    'grammar.passive_voice': '被动语态', 'grammar.subject_verb_agreement': '主谓一致',
    'grammar.infinitive_gerund': '不定式与动名词', 'grammar.modals': '情态动词',
  };
  const labelOf = (k) => SKILL_LABELS[k] || (k && k.startsWith('vocab.') ? `${k.split('.')[1]} 词汇词义` : (k || ''));
  const TOPICS = { travel: '旅行出行', work: '职场沟通', daily: '日常生活', food: '餐饮点单', study: '学习校园', tech: '科技数码', health: '健康就医', social: '社交来往', pron: '发音纠音', grammar: '语法' };
  const CEFR_DESC = {
    A1: '能理解并使用日常基础表达，能介绍自己和他人。',
    A2: '能应对日常熟悉场景的简单交流，描述经历与需求。',
    B1: '能处理旅行、工作中的常见情境，就熟悉话题表达看法。',
    B2: '能就多数话题进行较流畅的交流，写出结构清晰的段落。',
    C1: '能灵活有效地使用英语，表达复杂想法且条理清楚。',
    C2: '接近母语者水平，能自如理解与表达几乎全部内容。',
  };
  const GOAL_LABEL = { general: '日常综合', speaking: '口语表达', exam: '考试备考', work: '职场英语', travel: '旅行出行' };

  // ------------------------------------------------------------------ 基础工具
  async function api(path, opts) {
    opts = opts || {};
    const r = await fetch('/api' + path, {
      method: opts.method || 'GET',
      headers: { 'Content-Type': 'application/json' },
      body: opts.body ? JSON.stringify(opts.body) : undefined,
    });
    let data = {};
    try { data = await r.json(); } catch (e) { /* ignore */ }
    if (!r.ok) {
      const err = new Error(data.message || data.error || ('请求失败（' + r.status + '）'));
      err.data = data; err.status = r.status;
      throw err;
    }
    return data;
  }

  let toastTimer = null;
  function toast(msg) {
    toastEl.textContent = msg;
    toastEl.classList.remove('hidden');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => toastEl.classList.add('hidden'), 2600);
  }

  const lastResults = {};
  let currentCleanup = null;
  function setCleanup(fn) { currentCleanup = fn; }
  function go(hash) {
    if (location.hash === hash) render();
    else location.hash = hash;
  }
  function needToHash(need) {
    return { login: '#/login', onboarding: '#/onboarding', placement: '#/placement', today: '#/today' }[need] || '#/login';
  }
  function pTop(cur, total, label) {
    const pct = total ? Math.round(cur / total * 100) : 0;
    return `<div class="p-top"><div class="pbar"><div class="progress"><i style="width:${pct}%"></i></div></div><div class="pcount">${esc(label || (cur + '/' + total))}</div></div>`;
  }
  function setChrome(opt) {
    opt = opt || {};
    if (opt.top) {
      topbar.classList.remove('hidden');
      topbar.innerHTML = `${opt.top.back ? `<button class="back" id="tb-back" aria-label="返回">${icon('arrowLeft')}</button>` : ''}<div class="grow"><div class="tb-title">${esc(opt.top.title || '')}</div>${opt.top.sub ? `<div class="tb-sub">${esc(opt.top.sub)}</div>` : ''}</div>${opt.top.right ? `<div class="tb-right">${opt.top.right}</div>` : ''}`;
      const b = $('#tb-back');
      if (b) b.onclick = () => { if (opt.top.back === 'history') history.back(); else go(opt.top.back); };
    } else {
      topbar.classList.add('hidden');
      topbar.innerHTML = '';
    }
    if (opt.tab) {
      tabbar.classList.remove('hidden');
      const items = [['today', '今日', 'cal'], ['review', '复习本', 'book'], ['weekly', '周复盘', 'chart'], ['me', '我的', 'user']];
      tabbar.innerHTML = items.map(([k, label, ic]) => `<a href="#/${k}" class="${opt.tab === k ? 'on' : ''}">${icon(ic)}<span>${label}</span></a>`).join('');
    } else {
      tabbar.classList.add('hidden');
      tabbar.innerHTML = '';
    }
    view.classList.remove('fade-in');
    void view.offsetWidth;
    view.classList.add('fade-in');
  }
  function loadingView() {
    setChrome({});
    view.innerHTML = `<div class="loading"><div class="skeleton" style="height:22px;width:55%;margin:0 auto 14px"></div><div class="skeleton" style="height:90px;margin-bottom:12px"></div><div class="skeleton" style="height:90px"></div></div>`;
  }

  // ------------------------------------------------------------------ 语音合成 / 录音
  // macOS 上浏览器内置语音列表按字母排序，第一个 en-US 往往是 Albert / Bad News / Bahh 这类
  // 旧版彩蛋语音，听起来就不像正常读音；这里优先走后端本机 TTS（固定用 Samantha / Daniel），
  // 后端不可用时才回退到浏览器语音，并且明确排除彩蛋语音。
  const TTS_BAD = /Albert|Bad News|Bahh|Bells|Boing|Bubbles|Cellos|Wobble|Good News|Jester|Organ|Superstar|Junior|Kathy|Ralph|Fred|Grandma|Grandpa|Rocko|Shelley|Sandy|Trinoids|Whisper|Zarvox|Deranged|Hysterical|Pipe Organ/i;
  const TTS_PREFER = {
    'en-US': ['Google US English', 'Samantha', 'Ava', 'Allison', 'Susan', 'Zoe', 'Microsoft Aria', 'Microsoft Zira', 'Alex', 'Eddy'],
    'en-GB': ['Google UK English Female', 'Google UK English Male', 'Daniel', 'Serena', 'Kate', 'Oliver', 'Microsoft Sonia', 'Microsoft Libby', 'Eddy'],
  };
  let ttsServerOk = true;
  let audioEl = null;
  let speakToken = 0;

  function waitVoices() {
    return new Promise((resolve) => {
      if (!('speechSynthesis' in window)) return resolve([]);
      const got = speechSynthesis.getVoices();
      if (got && got.length) return resolve(got);
      let settled = false;
      const done = () => { if (settled) return; settled = true; resolve(speechSynthesis.getVoices() || []); };
      try { speechSynthesis.addEventListener('voiceschanged', done, { once: true }); } catch (e) { /* ignore */ }
      setTimeout(done, 900);
    });
  }

  function pickVoice(lang, voices) {
    const vs = (voices || []).filter((v) => {
      const l = (v.lang || '').replace('_', '-');
      return (l === lang || l.startsWith(lang.slice(0, 2))) && !TTS_BAD.test(v.name || '');
    });
    const exact = vs.filter((v) => (v.lang || '').replace('_', '-') === lang);
    const pool = exact.length ? exact : vs;
    for (const want of (TTS_PREFER[lang] || [])) {
      const hit = pool.find((v) => (v.name || '').startsWith(want)) || pool.find((v) => (v.name || '').includes(want));
      if (hit) return hit;
    }
    return pool[0] || null;
  }

  function stopSpeak() {
    speakToken += 1;
    if (audioEl) {
      try { audioEl.onended = null; audioEl.onerror = null; audioEl.pause(); audioEl.src = ''; } catch (e) { /* ignore */ }
      audioEl = null;
    }
    try { if ('speechSynthesis' in window) speechSynthesis.cancel(); } catch (e) { /* ignore */ }
  }

  function speakBrowser(text, accent, rate, onend, token) {
    if (!('speechSynthesis' in window)) { toast('当前浏览器不支持朗读，请用 Chrome / Edge / Safari'); if (onend) onend(); return; }
    const lang = accent === 'uk' ? 'en-GB' : 'en-US';
    waitVoices().then((voices) => {
      if (token !== speakToken) return;
      const u = new SpeechSynthesisUtterance(text);
      u.lang = lang; u.rate = rate || 0.95; u.pitch = 1;
      const v = pickVoice(lang, voices);
      if (v) u.voice = v;
      let done = false;
      const finish = () => { if (done || token !== speakToken) return; done = true; if (onend) onend(); };
      u.onend = finish;
      u.onerror = finish;
      speechSynthesis.speak(u);
    });
  }

  function speak(text, accent, rate, onend) {
    stopSpeak();
    const token = speakToken;
    const r = rate || 0.95;
    const finish = () => { if (token !== speakToken) return; if (onend) onend(); };
    if (ttsServerOk) {
      const url = `/api/tts?text=${encodeURIComponent(text)}&accent=${encodeURIComponent(accent === 'uk' ? 'uk' : 'us')}&rate=${encodeURIComponent(r)}`;
      const a = new Audio();
      a.preload = 'auto';
      audioEl = a;
      let fellBack = false;
      const fallback = () => {
        if (fellBack || token !== speakToken) return;
        fellBack = true;
        if (audioEl === a) audioEl = null;
        ttsServerOk = false;  // 后端不可用（如非 macOS），本次会话改走浏览器语音
        speakBrowser(text, accent, r, onend, token);
      };
      a.onended = () => { if (audioEl === a) audioEl = null; finish(); };
      a.onerror = fallback;
      a.src = url;
      const pr = a.play();
      if (pr && typeof pr.catch === 'function') pr.catch(fallback);
      return;
    }
    speakBrowser(text, accent, r, onend, token);
  }

  function speakLines(lines, accent, onIndex, onDone) {
    let i = 0, cancelled = false;
    const step = () => {
      if (cancelled) return;
      if (i >= lines.length) { onIndex(-1); if (onDone) onDone(); return; }
      onIndex(i);
      speak(lines[i].text, accent, 0.9, () => { if (cancelled) return; i += 1; setTimeout(step, 260); });
    };
    step();
    return () => { cancelled = true; stopSpeak(); onIndex(-1); };
  }

  function makeRecorder() {
    const R = { media: null, chunks: [], stream: null, recog: null, transcript: '', recording: false, startTs: 0, timer: null, blob: null, duration_ms: 0, onDone: null };
    R.supported = !!(navigator.mediaDevices && navigator.mediaDevices.getUserMedia && window.MediaRecorder);
    R.start = async function (onTick) {
      if (!R.supported) throw new Error('当前浏览器不支持录音，请用 Chrome / Edge / Safari');
      R.stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      R.chunks = []; R.transcript = ''; R.blob = null;
      R.media = new MediaRecorder(R.stream);
      R.media.ondataavailable = (e) => { if (e.data && e.data.size) R.chunks.push(e.data); };
      R.media.start();
      R.startTs = performance.now(); R.recording = true;
      R.timer = setInterval(() => {
        const s = (performance.now() - R.startTs) / 1000;
        if (onTick) onTick(s);
        if (s >= 30 && R.recording) R.stop();
      }, 100);
      const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
      if (SR) {
        try {
          R.recog = new SR();
          R.recog.lang = 'en-US'; R.recog.continuous = true; R.recog.interimResults = false;
          R.recog.onresult = (e) => {
            let t = '';
            for (let i = e.resultIndex; i < e.results.length; i++) t += e.results[i][0].transcript + ' ';
            R.transcript = (R.transcript + ' ' + t).trim();
          };
          R.recog.onend = () => { if (R.recording && R.recog) { try { R.recog.start(); } catch (e) { /* ignore */ } } };
          R.recog.onerror = () => {};
          R.recog.start();
        } catch (e) { R.recog = null; }
      }
    };
    R.stop = function () {
      return new Promise((resolve) => {
        if (!R.recording || !R.media) { resolve(); return; }
        R.recording = false;
        clearInterval(R.timer);
        const dur = Math.round(performance.now() - R.startTs);
        try { if (R.recog) { R.recog.onend = null; R.recog.stop(); } } catch (e) { /* ignore */ }
        const finish = () => {
          try { R.stream.getTracks().forEach((t) => t.stop()); } catch (e) { /* ignore */ }
          R.blob = new Blob(R.chunks, { type: (R.media && R.media.mimeType) || 'audio/webm' });
          R.duration_ms = dur;
          const cb = R.onDone; R.onDone = null;
          if (cb) cb();
          resolve();
        };
        R.media.onstop = finish;
        try { R.media.stop(); } catch (e) { finish(); }
      });
    };
    R.abort = function () {
      R.recording = false; R.onDone = null;
      clearInterval(R.timer);
      try { if (R.recog) { R.recog.onend = null; R.recog.stop(); } } catch (e) { /* ignore */ }
      try { if (R.media && R.media.state !== 'inactive') R.media.stop(); } catch (e) { /* ignore */ }
      try { if (R.stream) R.stream.getTracks().forEach((t) => t.stop()); } catch (e) { /* ignore */ }
    };
    R.toBase64 = function () {
      return new Promise((resolve) => {
        if (!R.blob || !R.blob.size || R.blob.size > 1200000) { resolve(null); return; }
        const fr = new FileReader();
        fr.onload = () => resolve(String(fr.result));
        fr.onerror = () => resolve(null);
        fr.readAsDataURL(R.blob);
      });
    };
    return R;
  }

  async function finishAttempt(P, answers) {
    try {
      const res = await api(`/attempts/${P.attemptId}/complete`, { method: 'POST', body: { duration_sec: Math.round((Date.now() - P.startTs) / 1000), answers: answers } });
      lastResults[P.attemptId] = res;
      go('#/summary/' + P.attemptId);
    } catch (e) {
      toast(e.message);
      if (e.data && (e.data.error === 'task_expired' || e.data.error === 'attempt_closed')) setTimeout(() => go('#/today'), 1000);
    }
  }

  // ------------------------------------------------------------------ 路由与渲染
  async function render() {
    if (currentCleanup) { try { currentCleanup(); } catch (e) { /* ignore */ } currentCleanup = null; }
    stopSpeak();
    const hash = location.hash.replace(/^#/, '') || '/';
    const parts = hash.split('/').filter(Boolean);
    const seg = parts[0] || 'root';
    try {
      if (seg === 'root') { const b = await api('/bootstrap'); go(needToHash(b.need)); return; }
      if (seg === 'login') return await loginView();
      if (seg === 'onboarding') return await onboardingView();
      if (seg === 'placement') return await placementView();
      if (seg === 'result') return await resultView();
      if (seg === 'today') return await todayView();
      if (seg === 'practice') return await practiceView(parts[1]);
      if (seg === 'summary') return await summaryView(parts[1]);
      if (seg === 'review') return await reviewView();
      if (seg === 'weekly') return await weeklyView();
      if (seg === 'me') return await meView();
      go('#/');
    } catch (e) {
      console.error(e);
      view.innerHTML = `<div class="card mt24" style="text-align:center"><div class="bold mb8">出了点问题</div><div class="small muted mb12">${esc(e.message || '未知错误')}</div><button class="btn ghost" onclick="location.hash='#/';location.reload()">回到首页</button></div>`;
    }
  }

  // ------------------------------------------------------------------ 登录
  async function loginView() {
    setChrome({});
    view.innerHTML = `
      <div class="brand-hero">
        <div class="brand-mark"><div class="brand-logo">P</div><div><div class="brand-name">Pace</div><div class="brand-zh">配速英语 · 本地版</div></div></div>
        <div class="tagline">按你的节奏，<br/><em>一级一级</em>往上走。</div>
        <div class="subtag">先摸底，再排课；每天只给你今天该做的事。</div>
        <div class="feature-list">
          <div class="feature"><div class="ic teal">${icon('cards')}</div><div><div class="bold">15 题词汇定位</div><div class="small muted">难度随作答自适应，找到你的起点</div></div></div>
          <div class="feature"><div class="ic amber">${icon('headphones')}</div><div><div class="bold">每天 2–4 件小事</div><div class="small muted">你的时长预算决定任务数量，不会超时</div></div></div>
          <div class="feature"><div class="ic violet">${icon('mic')}</div><div><div class="bold">错题第二天回来</div><div class="small muted">按遗忘曲线安排复习，薄弱点优先</div></div></div>
        </div>
        <div class="card">
          <div class="field"><label>怎么称呼你</label><input id="nick" class="input" maxlength="20" placeholder="输入一个昵称" autocomplete="off" /></div>
          <button class="btn" id="go">开始</button>
          <div class="tiny muted mt8">数据只保存在本机 data/ 目录，不联网也能用。</div>
        </div>
      </div>`;
    const btn = $('#go'), nick = $('#nick');
    const submit = async () => {
      const v = nick.value.trim();
      if (!v) { toast('先输入一个昵称'); return; }
      try { btn.disabled = true; const b = await api('/login', { method: 'POST', body: { nickname: v } }); go(needToHash(b.need)); }
      catch (e) { toast(e.message); btn.disabled = false; }
    };
    btn.onclick = submit;
    nick.onkeydown = (e) => { if (e.key === 'Enter') submit(); };
    nick.focus();
  }

  // ------------------------------------------------------------------ 引导问卷
  async function onboardingView() {
    setChrome({ top: { title: '制定你的配速', sub: '3 个小问题，随时可以在「我的」里改' }, tab: null });
    const sel = { target_type: 'general', daily_minutes: 20, accent: 'us', exam_name: '', deadline: '' };
    const targets = [['general', '日常综合'], ['speaking', '口语表达'], ['work', '职场英语'], ['travel', '旅行出行'], ['exam', '考试备考']];
    const exams = ['四级', '六级', '考研', '雅思', '托福'];
    const mins = [10, 15, 20, 30, 45, 60];
    view.innerHTML = `
      <div class="card">
        <div class="field"><label>你的主要目标</label><div class="seg" id="seg-target">${targets.map(([k, l]) => `<button data-k="${k}" class="${k === sel.target_type ? 'on' : ''}">${l}</button>`).join('')}</div></div>
        <div class="field ${sel.target_type === 'exam' ? '' : 'hidden'}" id="exam-field"><label>考试类型</label><div class="seg" id="seg-exam">${exams.map((e) => `<button data-e="${e}">${e}</button>`).join('')}</div></div>
        <div class="field"><label>截止日期（可不填）</label><input type="date" class="input" id="deadline" /></div>
      </div>
      <div class="card">
        <div class="field"><label>每天能学多久</label><div class="seg" id="seg-min">${mins.map((m) => `<button data-m="${m}" class="${m === sel.daily_minutes ? 'on' : ''}">${m} 分钟</button>`).join('')}</div><div class="hint">任务总时长永远不超过这个数；10 分钟只够一次短听读。</div></div>
        <div class="field" style="margin-bottom:0"><label>想练哪种口音</label><div class="seg" id="seg-accent"><button data-a="us" class="on">美音</button><button data-a="uk">英音</button></div></div>
      </div>
      <button class="btn" id="next">下一步：摸底测评</button>
      <div class="tiny muted mt8" style="text-align:center">下一步会先说明 4 段测评的内容，不做完也可以中途退出，下次接着做。</div>`;

    const bindSeg = (id, attr, cb) => {
      $$('#' + id + ' button').forEach((b) => {
        b.onclick = () => {
          $$('#' + id + ' button').forEach((x) => x.classList.remove('on'));
          b.classList.add('on');
          cb(b.dataset[attr]);
        };
      });
    };
    bindSeg('seg-target', 'k', (v) => { sel.target_type = v; $('#exam-field').classList.toggle('hidden', v !== 'exam'); });
    bindSeg('seg-exam', 'e', (v) => { sel.exam_name = v; $$('#seg-exam button').forEach((x) => x.classList.toggle('on', x.dataset.e === v)); });
    bindSeg('seg-min', 'm', (v) => { sel.daily_minutes = Number(v); });
    bindSeg('seg-accent', 'a', (v) => { sel.accent = v; });
    $('#deadline').onchange = (e) => { sel.deadline = e.target.value; };
    $('#next').onclick = async () => {
      if (sel.target_type === 'exam' && !sel.exam_name) { toast('选一下考试类型'); return; }
      try {
        const btn = $('#next'); btn.disabled = true;
        await api('/goals', { method: 'PUT', body: sel });
        go('#/placement');
      } catch (e) { toast(e.message); $('#next').disabled = false; }
    };
  }

  // ------------------------------------------------------------------ 摸底任务列表
  async function placementView() {
    loadingView();
    const data = await api('/placement/init', { method: 'POST' });
    setChrome({ top: { title: '摸底测评', sub: '约 15 分钟 · 可中断续做' }, tab: null });
    const doneCount = data.tasks.filter((t) => t.status === 'done').length;
    const next = data.tasks.find((t) => t.status !== 'done');
    if (!next) { go('#/result'); return; }
    view.innerHTML = `
      <div class="card">
        <div class="row between"><div class="bold">${doneCount} / ${data.tasks.length} 已完成</div><span class="pill">约 ${data.total_minutes} 分钟</span></div>
        <div class="progress mt12"><i style="width:${doneCount / data.tasks.length * 100}%"></i></div>
        <div class="small muted mt12">摸底不是考试，目标是用最少的题找到你的起点和薄弱点。四段都完成后，会生成你的画像和首周计划。</div>
      </div>
      ${data.tasks.map((t) => {
        const meta = data.meta[t.task_type] || {};
        const done = t.status === 'done';
        return `<div class="task ${done ? 'done' : ''}" data-id="${t.id}" data-done="${done ? 1 : 0}">
          <div class="t-icon ic-${meta.icon || 'dot'}">${done ? icon('ok') : icon(meta.icon || 'dot')}</div>
          <div class="grow"><div class="t-title">${esc(t.title)}</div><div class="t-meta">${esc(t.reason || '')} · ${t.est_minutes} 分钟</div></div>
          <div class="t-skip">${done ? '<span class="pill green">完成</span>' : `<span class="pill amber">${t.id === next.id ? '继续' : '待做'}</span>`}</div>
        </div>`;
      }).join('')}
      <button class="btn mt8" id="go">${doneCount ? '继续' : '开始'}：${esc(next.title)}</button>`;
    const enter = () => go('#/practice/' + next.id);
    $('#go').onclick = enter;
    $$('.task').forEach((el) => { if (el.dataset.done === '0') el.onclick = () => go('#/practice/' + el.dataset.id); });
  }

  // ------------------------------------------------------------------ 测评结果 / 画像
  async function resultView() {
    loadingView();
    const b = await api('/bootstrap');
    if (b.need !== 'today') { go(needToHash(b.need)); return; }
    const p = b.profile;
    setChrome({ top: { title: '你的学习画像', sub: 'CEFR ' + p.cefr + ' · 基于这次摸底' }, tab: null });
    const dims = [['vocabulary', '词汇'], ['grammar', '语法'], ['listening', '听力'], ['speaking', '口语'], ['reading', '阅读'], ['writing', '写作']];
    view.innerHTML = `
      <div class="card" style="text-align:center;padding-top:20px">
        <div class="cefr-badge">${esc(p.cefr)}</div>
        <div class="small bold mt12">当前水平定位</div>
        <div class="small muted mt8" style="padding:0 6px">${esc(CEFR_DESC[p.cefr] || '')}</div>
      </div>
      <div class="card">
        <div class="bold mb12">六维起点</div>
        ${dims.map(([k, l]) => {
          const v = p.skills[k];
          return `<div class="skill-row"><div class="nm">${l}</div><div class="bar"><i style="width:${v == null ? 0 : Math.max(4, Math.min(100, v))}%"></i></div><div class="val">${v == null ? '—' : v}</div></div>`;
        }).join('')}
        <div class="tiny muted mt8">听力、阅读是根据词汇与语法水平做的初始估计，练几天后会被真实练习结果替换。</div>
      </div>
      <div class="card">
        <div class="bold mb8">最该先补的 3 个点</div>
        ${p.weak_points.map((w, i) => `<div class="weak-item"><div class="weak-num">${i + 1}</div><div><div class="bold">${esc(w.label)}</div><div class="small muted">${esc(w.detail)}</div></div></div>`).join('')}
      </div>
      <div class="card" style="background:#f0f8f6;border-color:#d3e9e4">
        <div class="small">${esc(p.note || '')}</div>
      </div>
      <button class="btn" id="begin">开始第 1 天</button>
      <div class="tiny muted mt8" style="text-align:center">首周计划已生成，每天 2–4 个任务，按你的时长预算排好。</div>`;
    $('#begin').onclick = () => go('#/today');
  }

  // ------------------------------------------------------------------ 今日计划
  function greeting() {
    const h = new Date().getHours();
    if (h < 5) return '夜深了';
    if (h < 11) return '早上好';
    if (h < 14) return '中午好';
    if (h < 18) return '下午好';
    return '晚上好';
  }
  async function todayView() {
    loadingView();
    if (!S.user) { try { const b = await api('/bootstrap'); S.user = b.user || null; } catch (e) { /* ignore */ } }
    const d = await api('/today');
    if (d.state === 'need_weekly') { go('#/weekly'); return; }
    setChrome({ tab: 'today' });
    const now = new Date();
    const dateTxt = `${now.getMonth() + 1} 月 ${now.getDate()} 日 · 周${'一二三四五六日'[now.getDay() === 0 ? 6 : now.getDay() - 1]}`;
    const week = d.week.map((w) => `<div class="wd ${w.status} ${w.is_today ? 'today' : ''}"><div class="lbl">${w.label}</div><div class="dot">${w.status === 'done' ? '✓' : ''}</div></div>`).join('');
    const doneAll = d.tasks.length > 0 && d.tasks.every((t) => t.status === 'done' || t.status === 'skipped');
    view.innerHTML = `
      <div class="greet">
        <div class="row between">
          <div><h1>${greeting()}，${esc((S.user && S.user.nickname) || '同学')}</h1><div class="small muted">${dateTxt} · 第 ${d.week_index} 周</div></div>
          <div class="streak">${icon('cal')} 连续 ${d.streak} 天</div>
        </div>
        <div class="card mt12" style="padding:14px 14px 12px">
          <div class="row between"><div class="small bold">本周节奏</div><div class="tiny muted">${d.week_end} 结算</div></div>
          <div class="weekstrip">${week}</div>
        </div>
      </div>

      <div class="row between mt16" style="padding:0 2px">
        <div class="bold" style="font-size:16px">今日计划</div>
        <div class="small muted">${d.done_count}/${d.main_count} 项${d.total_minutes ? ' · 预算 ' + d.total_minutes + ' 分钟' : ''}</div>
      </div>
      <div class="progress mt8 mb12"><i style="width:${d.main_count ? Math.round(d.done_count / d.main_count * 100) : 0}%"></i></div>
      ${d.focus && d.focus.length ? `<div class="row wrap mb12" style="gap:6px">${d.focus.map((f) => `<span class="pill amber">本周重点 · ${esc(f.label)}</span>`).join('')}<span class="pill grey">CEFR ${esc(d.profile.cefr)}</span></div>` : ''}

      ${d.tasks.map((t) => {
        const done = t.status === 'done', skipped = t.status === 'skipped';
        return `<div class="task ${done || skipped ? 'done' : ''}" data-id="${t.id}" data-status="${t.status}">
          <div class="t-icon ic-${t.icon}">${done ? icon('ok') : skipped ? icon('x') : icon(t.icon)}</div>
          <div class="grow">
            <div class="t-title">${esc(t.title)}</div>
            <div class="t-meta">${esc(t.label)} · ${t.est_minutes} 分钟${t.adhoc ? ' · 加练' : ''}${skipped ? ' · 已跳过' : ''}</div>
            <div class="t-reason">${esc(t.reason)}</div>
          </div>
          <div class="t-skip">${done ? '<span class="pill green">完成</span>' : skipped ? '<span class="pill grey">跳过</span>' : `<button class="btn xs ghost" data-skip="${t.id}">跳过</button>`}</div>
        </div>`;
      }).join('')}

      ${doneAll ? `<div class="card" style="background:linear-gradient(135deg,#e9f6f3,#f4faf8);border-color:#cfe8e3"><div class="bold">今天的配速完成了</div><div class="small muted mt8">${d.week_finished ? '本周已到最后一天，去看看周复盘吧。' : '明天到期的内容会自动进入新计划；现在可以休息，或者去复习本消几道错题。'}</div><div class="row mt12">${d.week_finished ? `<button class="btn grow" id="to-weekly">查看周复盘</button>` : `<button class="btn ghost grow" id="to-review">去复习本</button><button class="btn soft grow" id="to-weekly">周复盘</button>`}</div></div>` : ''}

      <details class="card about">
        <summary><span>为什么今天排这些？</span><span class="muted">${icon('chevron')}</span></summary>
        <div class="small muted mt8" style="line-height:1.7">
          · 每日任务 2–4 个，总时长严格等于你的预算 ${d.total_minutes} 分钟；<br/>
          · 到期单词 ≥ 5 个才会出现「单词复习」，占预算不超过约 35%；<br/>
          · 听读每天都有；口语目标必带跟读；周二、周五加一次 5 分钟小测；<br/>
          · 新词附在听读里，每天不超过 8 个；任务理由写在每张卡片上。
        </div>
      </details>`;

    $$('.task').forEach((el) => {
      const status = el.dataset.status;
      if (status === 'done' || status === 'skipped') return;
      el.onclick = () => go('#/practice/' + el.dataset.id);
    });
    $$('[data-skip]').forEach((b) => {
      b.onclick = async (ev) => {
        ev.stopPropagation();
        try { await api(`/tasks/${b.dataset.skip}/skip`, { method: 'POST' }); render(); } catch (e) { toast(e.message); }
      };
    });
    const tw = $('#to-weekly'); if (tw) tw.onclick = () => go('#/weekly');
    const tr = $('#to-review'); if (tr) tr.onclick = () => go('#/review');
  }

  // ------------------------------------------------------------------ 练习：入口
  let S = { user: null };
  async function practiceView(taskId) {
    loadingView();
    const st = await api(`/tasks/${taskId}/start`, { method: 'POST' });
    if (st.done) {
      if (st.result) { lastResults[st.result.attempt_id] = st.result; return go('#/summary/' + st.result.attempt_id); }
      toast('这个任务已经完成了'); return go('#/today');
    }
    const P = { taskId: taskId, attemptId: st.attempt_id, type: st.task_type, title: st.title, payload: st.payload, startTs: Date.now() };
    const back = st.task_type.startsWith('placement_') ? '#/placement' : '#/today';
    setChrome({ top: { title: st.title, sub: (st.progress ? '' : ''), back: back } });
    if (st.task_type === 'placement_word') return placementWord(P, st.question, st.progress);
    if (st.task_type === 'word_review') return wordReview(P);
    if (st.task_type === 'listening') return listeningPractice(P);
    if (st.task_type === 'shadowing') return shadowingPractice(P, false);
    if (st.task_type === 'quiz' || st.task_type === 'placement_grammar') return quizPractice(P);
    if (st.task_type === 'placement_speech') return shadowingPractice(P, true);
    if (st.task_type === 'placement_open') return openPractice(P);
    toast('暂不支持的任务类型'); go('#/today');
  }

  // ---- 摸底词汇（逐题自适应）
  async function placementWord(P, q, prog) {
    let cur = q, progress = prog, locked = false;
    const draw = (fb, cls) => {
      view.innerHTML = `
        ${pTop(progress.asked, 15, `${Math.min(progress.asked + 1, 15)} / 15`)}
        <div class="card word-card">
          <div class="tiny muted">选出正确的中文意思 · 难度会随作答调整</div>
          <div class="word-big">${esc(cur.word)}</div>
          <div class="phon">${esc(cur.phonetic || '')}${cur.pos ? ' · ' + esc(cur.pos) : ''}</div>
          <button class="speak-btn" id="spk" aria-label="朗读">${icon('speaker')}</button>
        </div>
        <div id="opts">${cur.options.map((o, i) => `<button class="opt" data-i="${i}"><span class="k">${'ABCD'[i]}</span><span>${esc(o)}</span></button>`).join('')}</div>
        <div id="fb" class="mt12 small ${cls || 'muted'}" style="text-align:center;min-height:22px">${fb || ''}</div>`;
      $('#spk').onclick = () => speak(cur.word, 'us', 0.9);
      $$('#opts .opt').forEach((b) => {
        b.onclick = async () => {
          if (locked) return;
          locked = true;
          const choice = Number(b.dataset.i);
          try {
            const res = await api(`/attempts/${P.attemptId}/answer`, { method: 'POST', body: { item_id: cur.item_id, choice: choice } });
            $$('#opts .opt').forEach((x, xi) => { if (xi === choice) x.classList.add(res.correct ? 'right' : 'wrong'); });
            $('#fb').textContent = res.correct ? '答对了' : `答错了 · 正确答案：${res.correct_answer}`;
            $('#fb').className = 'mt12 small bold ' + (res.correct ? '' : '');
            $('#fb').style.color = res.correct ? 'var(--green)' : 'var(--red)';
            await new Promise((r) => setTimeout(r, res.correct ? 550 : 1000));
            if (res.done) { lastResults[P.attemptId] = res.result; return go('#/summary/' + P.attemptId); }
            cur = res.next; progress = res.progress; locked = false; draw();
          } catch (e) {
            toast(e.message); locked = false;
            if (e.data && e.data.error === 'task_expired') setTimeout(() => go('#/placement'), 900);
          }
        };
      });
    };
    draw();
  }

  // ---- 单词卡复习
  function wordReview(P) {
    const cards = P.payload.cards || [];
    let i = 0, revealed = false, t0 = Date.now();
    const answers = [];
    const draw = () => {
      const c = cards[i];
      view.innerHTML = `
        ${pTop(i, cards.length, `${i + 1} / ${cards.length}`)}
        <div class="card word-card">
          <div class="word-big">${esc(c.word)}</div>
          <div class="phon">${esc(c.phonetic || '')}${c.pos ? ' · ' + esc(c.pos) : ''}</div>
          <button class="speak-btn" id="spk" aria-label="朗读">${icon('speaker')}</button>
          ${revealed
            ? `<div class="meaning"><div class="zh">${esc(c.zh)}</div><div class="ex">${esc(c.example || '')}</div></div>`
            : `<button class="btn soft mt16" id="reveal">显示释义</button>`}
        </div>
        ${revealed
          ? `<div class="rate-grid">
               <button class="r1" data-r="1">忘记<small>完全没印象</small></button>
               <button class="r2" data-r="2">模糊<small>想了一下</small></button>
               <button class="r3" data-r="3">记得<small>有点费劲</small></button>
               <button class="r4" data-r="4">秒答<small>脱口而出</small></button>
             </div>
             <div class="tiny muted mt12" style="text-align:center">凭第一反应选；选「忘记 / 模糊」会被记进错题本</div>`
          : `<div class="tiny muted mt12" style="text-align:center">先在心里回忆词义，再翻面</div>`}`;
      $('#spk').onclick = () => speak(c.word, 'us', 0.9);
      if ($('#reveal')) $('#reveal').onclick = () => { revealed = true; draw(); };
      $$('.rate-grid button').forEach((b) => {
        b.onclick = () => {
          answers.push({ index: i, rating: Number(b.dataset.r), elapsed_ms: Date.now() - t0 });
          i += 1;
          if (i >= cards.length) { finishAttempt(P, answers); return; }
          revealed = false; t0 = Date.now(); draw();
        };
      });
    };
    draw();
  }

  // ---- 听读
  function listeningPractice(P) {
    const pl = P.payload || {};
    const lines = pl.lines || [], quiz = pl.quiz || [], newWords = pl.new_words || [];
    const selected = {};
    let playing = false, stopFn = null;
    const draw = () => {
      view.innerHTML = `
        <div class="card">
          <div class="row between">
            <div style="min-width:0"><div class="bold" style="font-size:16px">${esc(pl.title || '听力对话')}</div>
              <div class="small muted">${esc(pl.scene || '')} · ${esc(pl.cefr || '')} · ${esc(TOPICS[pl.topic] || pl.topic || '')}</div></div>
            <span class="pill amber">听读</span>
          </div>
          <div class="dialogue mt12" id="lines">
            ${lines.map((l, i) => `<div class="line" data-i="${i}"><span class="spk">${esc(l.speaker)}</span><span class="txt" data-i="${i}">·····</span></div>`).join('')}
          </div>
          <div class="audio-bar">
            <button class="play-big" id="play">${icon('play')} 播放对话</button>
            <button class="btn ghost sm" id="show">显示原文</button>
          </div>
          <div class="tiny muted mt8">原文默认隐藏，先靠耳朵抓关键信息；可反复播放。</div>
        </div>
        <div class="small bold mb8 mt16" style="padding-left:2px">理解题（全对才算通过）</div>
        ${quiz.map((q, qi) => `<div class="q-block" data-q="${qi}"><div class="q-title">${qi + 1}. ${esc(q.q)}</div>${q.options.map((o, oi) => `<button class="opt ${selected[qi] === oi ? 'on' : ''}" data-q="${qi}" data-o="${oi}"><span class="k">${'ABCD'[oi]}</span><span>${esc(o)}</span></button>`).join('')}</div>`).join('')}
        ${newWords.length ? `<div class="card"><div class="row between"><div class="bold">顺手认识 ${newWords.length} 个新词</div><span class="pill grey">点词听发音</span></div>
          <div class="new-words">${newWords.map((w, wi) => `<button class="chip-word" data-w="${wi}"><b>${esc(w.word)}</b><span>${esc(w.zh)}</span></button>`).join('')}</div>
          <div class="tiny muted mt8">完成这次听读后，这些词会进入复习队列，明天开始安排复习。</div></div>` : ''}
        <button class="btn mt8" id="submit" ${Object.keys(selected).length < quiz.length ? 'disabled' : ''}>提交本次听读</button>`;
      const playBtn = $('#play');
      const setPlayingUI = () => {
        playBtn.className = 'play-big' + (playing ? ' playing' : '');
        playBtn.innerHTML = `${icon(playing ? 'stop' : 'play')} ${playing ? '停止播放' : '播放对话'}`;
      };
      playBtn.onclick = () => {
        if (playing) { if (stopFn) stopFn(); playing = false; setPlayingUI(); return; }
        playing = true; setPlayingUI();
        stopFn = speakLines(lines, 'us', (i) => {
          $$('#lines .line').forEach((el) => el.classList.toggle('on', Number(el.dataset.i) === i));
        }, () => { playing = false; setPlayingUI(); });
      };
      let shown = false;
      $('#show').onclick = () => {
        shown = !shown;
        $('#show').textContent = shown ? '隐藏原文' : '显示原文';
        $$('#lines .txt').forEach((el) => { el.textContent = shown ? lines[Number(el.dataset.i)].text : '·····'; });
      };
      $$('.opt').forEach((b) => {
        b.onclick = () => {
          const qi = Number(b.dataset.q), oi = Number(b.dataset.o);
          selected[qi] = oi;
          $$(`.q-block[data-q="${qi}"] .opt`).forEach((x) => x.classList.toggle('on', Number(x.dataset.o) === oi));
          $('#submit').disabled = Object.keys(selected).length < quiz.length;
        };
      });
      $$('.chip-word').forEach((b) => { b.onclick = () => { const w = newWords[Number(b.dataset.w)]; speak(w.word, 'us', 0.85); }; });
      $('#submit').onclick = () => finishAttempt(P, quiz.map((q, i) => ({ index: i, choice: selected[i] == null ? -1 : selected[i] })));
      setPlayingUI();
    };
    setCleanup(() => { if (stopFn) stopFn(); stopFn = null; });
    draw();
  }

  // ---- 跟读 / 朗读测评（单句或多句）
  async function shadowingPractice(P, single) {
    const pl = P.payload || {};
    const sents = single ? pl.sentences.slice(0, 1) : (pl.sentences || []);
    const accent = pl.accent || 'us';
    const rec = makeRecorder();
    let idx = 0, recording = false, saved = null;
    const results = [];
    const canNext = () => saved && (saved.transcript || saved.self_assess);

    const draw = () => {
      const s = sents[idx];
      view.innerHTML = `
        ${single ? '' : pTop(idx, sents.length, `${idx + 1} / ${sents.length}`)}
        <div class="card">
          <div class="tiny muted">${single ? '听示范后朗读这一句，尽量读得自然连贯' : '听示范 → 跟着读一遍（最长 30 秒）'}</div>
          <div style="font-size:22px;font-weight:700;line-height:1.5;margin-top:10px">${esc(s.text)}</div>
          <div class="small muted mt8">${esc(s.zh || '')}</div>
          <div class="row wrap mt12" style="gap:6px">${(s.tags || []).map((t) => `<span class="pill">${esc(labelOf(t))}</span>`).join('')}</div>
          <div class="audio-bar"><button class="play-big" id="demo">${icon('speaker')} 听示范</button></div>
        </div>
        <div class="card"><div class="record-wrap">
          <button class="rec-btn ${recording ? 'recording' : ''}" id="rec" aria-label="录音">${icon(recording ? 'stop' : 'mic')}</button>
          <div class="rec-hint" id="recHint">${recording ? '录音中… 再点一次结束' : (saved ? '已录音：可以重录，或者继续' : '点按开始录音')}</div>
          ${saved && saved.transcript ? `<div class="transcript">识别结果：${esc(saved.transcript)}</div>` : ''}
          ${(!recording && saved && !saved.transcript) ? `<div class="selfrate">${[['bad', '待提高'], ['ok', '一般'], ['good', '不错']].map(([k, l]) => `<button data-s="${k}" class="${saved.self_assess === k ? 'on' : ''}">${l}</button>`).join('')}</div>
            <div class="tiny muted mt8">没有拿到语音识别结果，先按自己的感觉打个分</div>` : ''}
          ${(!recording && !saved && !rec.supported) ? '<div class="tiny muted mt8">当前浏览器不支持录音，请换 Chrome / Edge / Safari</div>' : ''}
        </div></div>
        <div class="row" style="gap:10px">
          ${idx > 0 ? '<button class="btn ghost" id="prev" style="width:auto;padding:13px 18px">上一句</button>' : ''}
          <button class="btn grow" id="next" ${canNext() ? '' : 'disabled'}>${idx === sents.length - 1 ? (single ? '提交朗读' : '提交本次跟读') : '下一句'}</button>
        </div>
        <div class="tiny muted mt12" style="text-align:center">评分来自浏览器语音识别（有识别结果时）或你的自评，只用于安排练习，不代表标准化考试成绩。</div>`;

      $('#demo').onclick = () => speak(s.text, accent, 0.88);

      const handleStopped = async () => {
        recording = false;
        const b64 = await rec.toBase64();
        saved = { transcript: (rec.transcript || '').trim(), duration_ms: rec.duration_ms, self_assess: null, audio_b64: b64 };
        if (saved.duration_ms < 600) {
          toast('录音太短了，靠近麦克风再试一次');
          saved = null;
        }
        draw();
      };
      $('#rec').onclick = async () => {
        if (recording) { await rec.stop(); return; }
        try {
          saved = null;
          rec.onDone = handleStopped;
          recording = true; draw();
          await rec.start((sec) => { const el = document.getElementById('recHint'); if (el) el.textContent = `录音中… ${sec.toFixed(1)}s（再点一次结束）`; });
        } catch (e) {
          recording = false; toast(e.name === 'NotAllowedError' ? '没有麦克风权限，请在浏览器地址栏允许后重试' : (e.message || '无法开始录音')); draw();
        }
      };
      $$('.selfrate button').forEach((b) => {
        b.onclick = () => { if (saved) { saved.self_assess = b.dataset.s; draw(); } };
      });
      if ($('#prev')) $('#prev').onclick = () => { results[idx] = saved; idx -= 1; saved = results[idx] || null; draw(); };
      $('#next').onclick = () => {
        if (!canNext()) return;
        results[idx] = saved;
        if (idx === sents.length - 1) {
          const answers = results.map((r, i) => ({ index: i, transcript: r.transcript || '', duration_ms: r.duration_ms || 0, self_assess: r.self_assess || 'ok', audio_b64: r.audio_b64 || null }));
          finishAttempt(P, answers);
          return;
        }
        idx += 1; saved = results[idx] || null; draw();
      };
    };
    setCleanup(() => { rec.abort(); });
    draw();
  }

  // ---- 小测 / 摸底语法
  function quizPractice(P) {
    const items = (P.payload.items || []).map((it) => Object.assign({}, it, { text: it.prompt || it.q || '' }));
    const selected = {};
    const draw = () => {
      view.innerHTML = `
        ${pTop(Object.keys(selected).length, items.length, `${Object.keys(selected).length} / ${items.length}`)}
        ${items.map((it, qi) => `<div class="q-block" data-q="${qi}"><div class="q-title">${qi + 1}. ${esc(it.text)}</div>${it.options.map((o, oi) => `<button class="opt ${selected[qi] === oi ? 'on' : ''}" data-q="${qi}" data-o="${oi}"><span class="k">${'ABCD'[oi]}</span><span>${esc(o)}</span></button>`).join('')}</div>`).join('')}
        <button class="btn mt8" id="submit" ${Object.keys(selected).length < items.length ? 'disabled' : ''}>提交</button>`;
      $$('.opt').forEach((b) => {
        b.onclick = () => {
          const qi = Number(b.dataset.q), oi = Number(b.dataset.o);
          selected[qi] = oi;
          $$(`.q-block[data-q="${qi}"] .opt`).forEach((x) => x.classList.toggle('on', Number(x.dataset.o) === oi));
          $('#submit').disabled = Object.keys(selected).length < items.length;
        };
      });
      $('#submit').onclick = () => finishAttempt(P, items.map((it, i) => ({ index: i, choice: selected[i] == null ? -1 : selected[i] })));
    };
    draw();
  }

  // ---- 摸底开放问答
  function openPractice(P) {
    const pl = P.payload || {};
    let text = '';
    const draw = () => {
      view.innerHTML = `
        <div class="card">
          <div class="tiny muted">开放问答 · 写 4–6 句英文，不用查词典</div>
          <div class="bold mt8" style="font-size:16px;line-height:1.5">${esc(pl.prompt || '')}</div>
          <div class="small muted mt8">${esc(pl.zh || '')}</div>
        </div>
        <textarea class="input" id="essay" placeholder="Write your answer in English..." rows="8">${esc(text)}</textarea>
        <div class="row between mt8">
          <div class="tiny muted" id="wc">已写 0 词</div>
          <div class="tiny muted">建议 ${pl.min_words || 30}–${pl.max_words || 120} 词</div>
        </div>
        <button class="btn mt16" id="submit">提交，生成我的画像</button>
        <div class="tiny muted mt12" style="text-align:center">提交后会把四段测评汇总成画像与首周计划；评分只作定位参考。</div>`;
      const ta = $('#essay'), wc = $('#wc'), btn = $('#submit');
      const count = (v) => (v.trim() ? v.trim().split(/\s+/).length : 0);
      const update = () => { const n = count(ta.value); wc.textContent = `已写 ${n} 词`; btn.disabled = n < 5; };
      ta.oninput = update; update();
      $('#submit').onclick = () => { text = ta.value; finishAttempt(P, [{ index: 0, text: text }]); };
    };
    draw();
  }

  // ------------------------------------------------------------------ 本次结果
  async function summaryView(attemptId) {
    loadingView();
    const res = lastResults[attemptId] || await api('/result/' + attemptId);
    const pct = Math.max(0, Math.min(100, res.score || 0));
    setChrome({ top: { title: '本次结果', sub: res.title, back: 'history' }, tab: null });
    const subLabel = { accuracy: '准确度', fluency: '流利度', completeness: '完整度' };
    view.innerHTML = `
      <div class="card score-hero">
        <div class="ring" style="--deg:${Math.round(pct / 100 * 360)}deg"><div class="num">${Math.round(res.score)}<small>分</small></div></div>
        <div class="row" style="justify-content:center;gap:8px;margin-bottom:8px">
          <span class="pill ${res.passed ? 'green' : 'amber'}">${res.passed ? '达标' : '未达标'}</span>
          ${res.total ? `<span class="pill grey">答对/达标 ${res.correct} / ${res.total}</span>` : ''}
          ${res.duration_sec ? `<span class="pill grey">用时 ${Math.floor(res.duration_sec / 60)}′${String(res.duration_sec % 60).padStart(2, '0')}″</span>` : ''}
        </div>
        <div class="headline">${esc(res.headline || '')}</div>
      </div>
      ${res.hint ? `<div class="card" style="background:#f0f8f6;border-color:#d3e9e4"><div class="small">${esc(res.hint)}</div></div>` : ''}
      <div class="card"><div class="bold mb8">逐题回看</div>
        ${res.items.map((it) => {
          const subs = it.subscores || {};
          const bars = ['accuracy', 'fluency', 'completeness'].filter((k) => typeof subs[k] === 'number').map((k) => `<div class="subbar"><span style="width:42px">${subLabel[k]}</span><div class="bar"><i style="width:${Math.max(0, Math.min(100, subs[k]))}%"></i></div><span>${Math.round(subs[k])}</span></div>`).join('');
          return `<div class="res-item">
            <div class="res-mark ${it.is_correct ? 'ok' : 'no'}">${icon(it.is_correct ? 'ok' : 'no')}</div>
            <div class="grow">
              <div class="res-q">${esc(it.prompt)}</div>
              <div class="res-a">你的作答：<b class="${it.is_correct ? 'ok' : 'no'}">${esc(it.your_answer || '（空）')}</b></div>
              ${it.is_correct ? '' : `<div class="res-a">正确答案：<b class="ok">${esc(it.correct_answer)}</b></div>`}
              ${it.explain ? `<div class="res-ex">${esc(it.explain)}</div>` : ''}
              ${bars ? `<div class="subbars">${bars}</div>` : ''}
              ${(it.tags && it.tags.length) ? `<div class="row wrap mt8" style="gap:5px">${it.tags.map((t) => `<span class="pill">${esc(labelOf(t))}</span>`).join('')}</div>` : ''}
            </div>
          </div>`;
        }).join('')}
      </div>
      <div id="actions"></div>`;
    const actions = $('#actions');
    const next = res.next || {};
    if (next.kind === 'placement') {
      actions.innerHTML = next.remaining > 0
        ? '<button class="btn" id="act">继续下一段</button>'
        : '<button class="btn" id="act">查看我的画像与首周计划</button>';
      $('#act').onclick = () => go(next.remaining > 0 ? '#/placement' : '#/result');
    } else {
      actions.innerHTML = next.remaining > 0
        ? `<button class="btn" id="act">返回今日，继续下一项（还剩 ${next.remaining} 项）</button>`
        : '<button class="btn" id="act">返回今日</button><div class="tiny muted mt8" style="text-align:center">今天的任务全部完成，明天到期的内容会自动进入新计划。</div>';
      $('#act').onclick = () => go('#/today');
    }
  }

  // ------------------------------------------------------------------ 复习本
  let reviewFilter = 'all';
  async function reviewView() {
    loadingView();
    const d = await api('/review');
    setChrome({ top: { title: '复习本', sub: '到期队列与错题' }, tab: 'review' });
    const mistakes = d.mistakes || [];
    const filtered = reviewFilter === 'all' ? mistakes : mistakes.filter((m) => m.skill_key === reviewFilter);
    const fmt = (s) => (s || '').slice(5, 16).replace('T', ' ');
    view.innerHTML = `
      <div class="card">
        <div class="row between">
          <div><div class="bold" style="font-size:16px">今天到期：${d.due_total} 项</div><div class="small muted mt4">待消错 ${mistakes.length} 道 · 已消错 ${d.resolved_count} 道 · 复习队列共 ${d.total_items} 项</div></div>
        </div>
        ${d.due_word_count > 0
          ? `<button class="btn mt12" id="practiceDue">开始复习 ${d.due_word_count} 个到期词</button>`
          : '<div class="tiny muted mt12">现在没有到期的单词；新词会在明天早上进入队列。</div>'}
        ${d.due_words.slice(0, 6).map((w) => `<div class="row between" style="padding:8px 0;border-bottom:1px dashed var(--line)"><div><span class="bold">${esc(w.title || w.zh)}</span> <span class="small muted">${esc(w.zh || '')}</span></div><span class="tiny muted">${esc(w.state)} · ${esc(fmt(w.due_at))}</span></div>`).join('')}
        ${d.due_words.length > 6 ? `<div class="tiny muted mt8">还有 ${d.due_words.length - 6} 个词…</div>` : ''}
      </div>
      <div class="card">
        <div class="row between mb8"><div class="bold">错题本</div><span class="pill red">${mistakes.length} 道待消错</span></div>
        ${d.skill_counts && d.skill_counts.length ? `<div class="filters">
          <button data-s="all" class="${reviewFilter === 'all' ? 'on' : ''}">全部 ${mistakes.length}</button>
          ${d.skill_counts.map((s) => `<button data-s="${esc(s.skill_key)}" class="${reviewFilter === s.skill_key ? 'on' : ''}">${esc(s.label)} ${s.count}</button>`).join('')}
        </div>` : ''}
        ${filtered.length ? filtered.map((m) => `<div class="mistake">
            <div class="row between"><span class="pill amber">${esc(m.label || '')}</span><span class="tiny muted">${esc(fmt(m.created_at))}</span></div>
            <div class="w mt8">✗ ${esc(m.wrong_text || '（未作答）')}</div>
            <div class="c">✓ ${esc(m.correction || '')}</div>
            <div class="row mt8" style="justify-content:flex-end">${m.retryable ? `<button class="btn xs soft" data-retry="${m.id}">单题重练</button>` : '<span class="tiny muted">该题暂不支持重练</span>'}</div>
          </div>`).join('')
          : `<div class="empty">${reviewFilter === 'all' ? '错题本是空的。答错、词卡自评「忘记/模糊」、跟读低于及格线都会进来。' : '这个知识点下没有待消错的题。'}</div>`}
        <div class="tiny muted mt8">同一知识点连续答对 2 次，或掌握度达到 0.8，相关错题会自动标记为已消错。</div>
      </div>`;
    const pd = $('#practiceDue');
    if (pd) pd.onclick = async () => { try { pd.disabled = true; const r = await api('/review/practice', { method: 'POST' }); go('#/practice/' + r.task_id); } catch (e) { toast(e.message); pd.disabled = false; } };
    $$('.filters button').forEach((b) => { b.onclick = () => { reviewFilter = b.dataset.s; reviewView(); }; });
    $$('[data-retry]').forEach((b) => {
      b.onclick = async () => {
        try { b.disabled = true; const r = await api('/review/retry', { method: 'POST', body: { mistake_id: b.dataset.retry } }); go('#/practice/' + r.task_id); }
        catch (e) { toast(e.message); b.disabled = false; }
      };
    });
  }

  // ------------------------------------------------------------------ 周复盘
  async function weeklyView() {
    loadingView();
    const s = await api('/weekly');
    setChrome({ top: { title: `第 ${s.plan.week_index} 周复盘`, sub: `${s.plan.start_date} ~ ${s.plan.end_date}` }, tab: 'weekly' });
    const start = new Date(s.plan.start_date + 'T00:00:00');
    const perDay = {};
    (s.per_day || []).forEach((d) => { perDay[d.date] = d; });
    const days = [];
    for (let i = 0; i < 7; i++) {
      const dt = new Date(start.getTime() + i * 86400000);
      const key = `${dt.getFullYear()}-${String(dt.getMonth() + 1).padStart(2, '0')}-${String(dt.getDate()).padStart(2, '0')}`;
      days.push(Object.assign({ date: key, total: 0, done: 0 }, perDay[key] || {}));
    }
    const rate = Math.round((s.completion_rate || 0) * 100);
    view.innerHTML = `
      <div class="card">
        <div class="row between"><div><div class="tiny muted">本周完成率</div><div style="font-size:32px;font-weight:780;letter-spacing:-1px">${rate}%</div></div>
          <span class="pill ${rate >= 80 ? 'green' : (rate >= 40 || (!s.finished && !s.tasks_done)) ? 'amber' : 'red'}">${rate >= 80 ? '节奏很稳' : rate >= 40 ? '继续保持' : (!s.finished && !s.tasks_done) ? '本周刚开始' : '先降配速'}</span></div>
        <div class="progress mt8"><i style="width:${rate}%"></i></div>
        <div class="daybars">${days.map((d, i) => {
          const full = d.total && d.done >= d.total;
          const part = d.done > 0 && !full;
          const pct = d.total ? Math.max(6, Math.round(d.done / d.total * 100)) : 4;
          return `<div class="daybar"><div class="b ${full ? 'full' : part ? 'part' : ''}" style="height:${pct}%"></div><div class="d">${'一二三四五六日'[i]}</div></div>`;
        }).join('')}</div>
        <div class="small muted mt8">${s.tasks_total ? `共 ${s.tasks_total} 项任务，完成 ${s.tasks_done} 项${s.tasks_skipped ? `，跳过 ${s.tasks_skipped} 项` : ''}。` : '本周还没有生成过每日计划。'}</div>
      </div>

      <div class="stat-grid mb12">
        <div class="stat"><div class="v">${s.minutes_spent}</div><div class="k">累计练习分钟</div></div>
        <div class="stat"><div class="v">${s.active_days}<span class="small muted"> / ${s.days_planned} 天</span></div><div class="k">有练习的天数</div></div>
        <div class="stat"><div class="v">${s.unresolved_mistakes}</div><div class="k">待消错题</div></div>
        <div class="stat"><div class="v">${s.review_due}<span class="small muted"> / ${s.review_total}</span></div><div class="k">到期 / 复习队列</div></div>
      </div>

      <div class="card">
        <div class="bold mb8">技能掌握度变化</div>
        ${s.skill_deltas && s.skill_deltas.length ? s.skill_deltas.map((d) => `<div class="delta"><div class="grow">${esc(d.label)}</div><div class="muted small">${Math.round(d.before * 100)} → ${Math.round(d.after * 100)}</div><div class="${d.delta >= 0 ? 'up' : 'down'}">${d.delta >= 0 ? '+' : ''}${Math.round(d.delta * 100)}</div></div>`).join('')
          : '<div class="small muted">完成几天练习后，这里会显示各技能掌握度的变化（0–100 是相对掌握度，不是考试分数）。</div>'}
      </div>

      <div class="card">
        <div class="bold mb8">本周高频错题</div>
        ${s.top_mistakes && s.top_mistakes.length ? s.top_mistakes.map((t) => `<div class="row between" style="padding:6px 0"><span>${esc(t.label)}</span><span class="pill red">${t.count} 次</span></div>`).join('') : '<div class="small muted">本周没有错题记录，或者还没做练习。</div>'}
      </div>

      <div class="card advice">
        <div class="bold mb8">下周建议</div>
        <div class="small" style="line-height:1.7">${esc(s.advice)}</div>
        <div class="row wrap mt12" style="gap:6px">${(s.next_focus || []).map((k) => `<span class="pill amber">下周重点 · ${esc(labelOf(k))}</span>`).join('')}</div>
      </div>

      ${s.finished
        ? `<button class="btn" id="nextWeek">生成第 ${s.plan.week_index + 1} 周计划</button>`
        : `<button class="btn ghost" id="nextWeek">提前结束本周并生成第 ${s.plan.week_index + 1} 周计划</button><div class="tiny muted mt8" style="text-align:center">本周 ${s.plan.end_date} 结束；也可以等做完最后一天再生成。</div>`}`;

    $('#nextWeek').onclick = async () => {
      const btn = $('#nextWeek');
      try {
        btn.disabled = true;
        await api('/weekly/next', { method: 'POST' });
        toast('新一周计划已生成');
        go('#/today');
      } catch (e) { toast(e.message); btn.disabled = false; }
    };
  }

  // ------------------------------------------------------------------ 我的
  async function meView() {
    loadingView();
    const d = await api('/me');
    const g = d.goal || {};
    const p = d.profile || {};
    setChrome({ top: { title: '我的', sub: '目标、隐私与数据' }, tab: 'me' });
    const targets = [['general', '日常综合'], ['speaking', '口语表达'], ['work', '职场英语'], ['travel', '旅行出行'], ['exam', '考试备考']];
    view.innerHTML = `
      <div class="card">
        <div class="row">
          <div class="brand-logo" style="width:48px;height:48px;border-radius:50%;font-size:20px">${esc((d.user.nickname || 'P').slice(0, 1).toUpperCase())}</div>
          <div class="grow"><div class="bold" style="font-size:17px">${esc(d.user.nickname)}</div><div class="small muted">CEFR ${esc(p.cefr || '—')} · ${esc(GOAL_LABEL[g.target_type] || '')}</div></div>
          <div class="cefr-badge" style="font-size:18px;padding:6px 12px">${esc(p.cefr || '—')}</div>
        </div>
        <div class="goal-mini">
          <span class="pill">每天 ${g.daily_minutes || 20} 分钟</span>
          <span class="pill grey">${g.accent === 'uk' ? '英音' : '美音'}</span>
          ${g.deadline ? `<span class="pill amber">截止 ${esc(g.deadline)}</span>` : ''}
          ${p.weak_points && p.weak_points[0] ? `<span class="pill grey">薄弱：${esc(p.weak_points[0].label)}</span>` : ''}
        </div>
      </div>

      <div class="card">
        <div class="bold mb12">调整我的配速</div>
        <div class="field"><label>昵称</label><input class="input" id="f-nick" maxlength="20" value="${esc(d.user.nickname || '')}" /></div>
        <div class="field"><label>主要目标</label><select class="input" id="f-target">${targets.map(([k, l]) => `<option value="${k}" ${g.target_type === k ? 'selected' : ''}>${l}</option>`).join('')}</select></div>
        <div class="field"><label>每天可学时长（10–120 分钟）</label><input class="input" id="f-min" type="number" min="10" max="120" step="5" value="${g.daily_minutes || 20}" /><div class="hint">改小会从明天的计划开始生效，已冻结的今日任务不变。</div></div>
        <div class="field"><label>口音偏好</label><div class="seg" id="f-accent"><button data-a="us" class="${g.accent !== 'uk' ? 'on' : ''}">美音</button><button data-a="uk" class="${g.accent === 'uk' ? 'on' : ''}">英音</button></div></div>
        <div class="field" style="margin-bottom:12px"><label>截止日期（可不填）</label><input class="input" id="f-deadline" type="date" value="${esc(g.deadline || '')}" /></div>
        <button class="btn" id="save">保存</button>
      </div>

      <div class="stat-grid mb12">
        <div class="stat"><div class="v">${d.stats.tasks_done}</div><div class="k">完成的任务</div></div>
        <div class="stat"><div class="v">${d.stats.minutes_spent}</div><div class="k">累计练习分钟</div></div>
        <div class="stat"><div class="v">${d.stats.active_review_items}</div><div class="k">复习队列中的词句</div></div>
        <div class="stat"><div class="v">${d.stats.audio_files}</div><div class="k">本机录音文件</div></div>
      </div>

      <div class="card">
        <div class="bold mb8">隐私与数据</div>
        <div class="small muted" style="line-height:1.7">所有数据保存在本机：<code>${esc(d.db_path || '')}</code>。跟读录音只保存在 <code>data/audio</code>，不会上传到任何服务器（语音识别由浏览器决定是否走网络）。</div>
        <div class="row wrap mt12" style="gap:8px">
          <button class="btn sm ghost" id="delAudio">删除全部录音（${d.stats.audio_files}）</button>
          <button class="btn sm danger" id="resetAll">重置全部数据</button>
        </div>
        <div class="tiny muted mt8">重置会清空账号、目标、画像、计划、复习记录与录音，回到首次打开的状态。</div>
      </div>

      <div class="card">
        <details class="about">
          <summary><span class="bold">关于与内容来源</span><span class="muted">${icon('chevron')}</span></summary>
          <div class="mt12">
            ${(d.sources || []).map((s) => `<div class="source-row"><span class="pill grey">${esc(s.source)}</span><span class="grow">${esc(s.license)}</span><span class="muted">${s.n} 条</span></div>`).join('')}
            <div class="small muted mt12" style="line-height:1.7">
              · 内置 80 词、20 道语法题、6 段对话、15 句跟读句均为本项目自写示例内容；字段设计参考开源词典 ECDICT（MIT）。<br/>
              · 发音与对话朗读优先由本机语音合成（服务端调用 macOS say，固定使用 Samantha / Daniel 等系统语音，生成后缓存在 <code>data/tts</code>）完成；非 macOS 或合成失败时回退到浏览器内置语音合成，并排除系统里的旧版/彩蛋语音。<br/>
              · 复习调度为 FSRS 结构的简化实现；大模型为可选能力，未配置时全部走规则模板与本地量规。<br/>
              · 产品名暂定 Pace（配速英语），正式上线前需完成商标与名称查重。
            </div>
          </div>
        </details>
      </div>

      <div class="tiny muted" style="text-align:center;line-height:1.7">Pace 本地版 v0.1 · 大模型：${d.llm_enabled ? '已配置（' + esc(d.llm_model || '') + '）' : '未配置（规则模板模式）'}</div>`;

    let accent = g.accent || 'us';
    $$('#f-accent button').forEach((b) => { b.onclick = () => { accent = b.dataset.a; $$('#f-accent button').forEach((x) => x.classList.toggle('on', x === b)); }; });
    $('#save').onclick = async () => {
      try {
        const btn = $('#save'); btn.disabled = true;
        await api('/me', { method: 'PUT', body: {
          nickname: $('#f-nick').value.trim(), target_type: $('#f-target').value, daily_minutes: Number($('#f-min').value),
          accent: accent, deadline: $('#f-deadline').value || null,
        } });
        toast('已保存'); S.user = { nickname: $('#f-nick').value.trim() }; meView();
      } catch (e) { toast(e.message); $('#save').disabled = false; }
    };
    $('#delAudio').onclick = async () => {
      if (!confirm('确定删除本机保存的全部跟读录音吗？此操作不可恢复。')) return;
      try { const r = await api('/me/delete-audio', { method: 'POST' }); toast(`已删除 ${r.removed} 个录音文件`); meView(); } catch (e) { toast(e.message); }
    };
    $('#resetAll').onclick = async () => {
      if (!confirm('确定重置全部数据吗？账号、目标、画像、计划、复习记录与录音都会被清空。')) return;
      if (!confirm('再确认一次：重置后无法恢复，确定继续？')) return;
      try { await api('/me/reset', { method: 'POST', body: { confirm: 'RESET' } }); toast('已重置'); go('#/login'); } catch (e) { toast(e.message); }
    };
  }

  // ------------------------------------------------------------------ 启动
  try { if ('speechSynthesis' in window) speechSynthesis.getVoices(); } catch (e) { /* ignore */ }
  api('/bootstrap').then((b) => { S.user = b.user || null; }).catch(() => {});
  window.addEventListener('hashchange', render);
  render();
})();

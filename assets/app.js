/* 챙김 — 준비표 앱. 정적 HTML 위에서 날짜·관계·후보·카드·알림 파일을 계산한다.
   서버도 API 호출도 없다. 모든 수치는 빌드 때 넣은 GenRank.com 응답 집계에서 온다. */
(function () {
  'use strict';
  var el = document.getElementById('dataset');
  if (!el) return;
  var DATA = JSON.parse(el.textContent);
  var planEl = document.getElementById('plan');
  var form = document.getElementById('plan-form');
  if (!planEl || !form) return;

  var DAY = 86400000;
  var STORE = 'chaenggim:v1:';
  var params = new URLSearchParams(location.search);

  function pad(n) { return (n < 10 ? '0' : '') + n; }
  function iso(d) { return d.getFullYear() + '-' + pad(d.getMonth() + 1) + '-' + pad(d.getDate()); }
  function parseISO(s) {
    var m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(s || '');
    if (!m) return null;
    var d = new Date(+m[1], +m[2] - 1, +m[3]);
    return isNaN(d.getTime()) ? null : d;
  }
  function addDays(d, n) { return new Date(d.getFullYear(), d.getMonth(), d.getDate() + n); }
  function today() { var n = new Date(); return new Date(n.getFullYear(), n.getMonth(), n.getDate()); }
  function diffDays(a, b) { return Math.round((a.getTime() - b.getTime()) / DAY); }
  function fmtDate(d) {
    var w = ['일', '월', '화', '수', '목', '금', '토'][d.getDay()];
    return d.getFullYear() + '년 ' + (d.getMonth() + 1) + '월 ' + d.getDate() + '일 (' + w + ')';
  }
  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function relationByKey(key) {
    for (var i = 0; i < DATA.relations.length; i++) if (DATA.relations[i].key === key) return DATA.relations[i];
    return DATA.relations[DATA.relations.length - 1];
  }
  function occasionWord(relKey) { return relKey === 'parents' ? '생신' : (relKey === 'partner' ? '기념일' : '생일'); }

  // ---- state ---------------------------------------------------------
  var state = {
    rel: params.get('rel') || 'parents',
    to: params.get('to') || '',
    date: parseISO(params.get('date')) ? params.get('date') : iso(addDays(today(), 21)),
    chosen: null,
    checks: {},
    message: '',
    tone: 'warm',
    from: ''
  };
  if (!relationByKey(state.rel)) state.rel = 'parents';

  function key() { return STORE + state.rel + ':' + state.date + ':' + (state.to || ''); }
  function loadState() {
    try {
      var raw = localStorage.getItem(key());
      if (!raw) return;
      var saved = JSON.parse(raw);
      state.chosen = saved.chosen || null;
      state.checks = saved.checks || {};
      state.message = saved.message || '';
      state.tone = saved.tone || 'warm';
      state.from = saved.from || '';
    } catch (e) { /* 저장소를 못 쓰는 브라우저면 이번 화면만 동작 */ }
  }
  function saveState(quiet) {
    try {
      localStorage.setItem(key(), JSON.stringify({
        chosen: state.chosen, checks: state.checks, message: state.message, tone: state.tone, from: state.from
      }));
    } catch (e) { /* ignore */ }
    if (!quiet) setSaveNote('이 기기에 저장했어요.');
  }
  function setSaveNote(text) {
    var n = document.getElementById('savestate');
    if (n) n.textContent = text;
  }
  function rememberPerson() {
    try {
      var list = JSON.parse(localStorage.getItem(STORE + 'people') || '[]');
      list = list.filter(function (p) { return !(p.rel === state.rel && p.date === state.date && (p.to || '') === state.to); });
      list.unshift({ rel: state.rel, to: state.to, date: state.date });
      localStorage.setItem(STORE + 'people', JSON.stringify(list.slice(0, 8)));
    } catch (e) { /* ignore */ }
  }
  function renderPeople() {
    var box = document.getElementById('saved-people');
    var ul = document.getElementById('saved-list');
    if (!box || !ul) return;
    var list = [];
    try { list = JSON.parse(localStorage.getItem(STORE + 'people') || '[]'); } catch (e) { list = []; }
    if (!list.length) { box.hidden = true; return; }
    box.hidden = false;
    ul.innerHTML = list.map(function (p) {
      var r = relationByKey(p.rel);
      var label = (p.to || r.label) + ' ' + occasionWord(p.rel);
      return '<li><button type="button" data-person="' + esc(p.rel) + '|' + esc(p.date) + '|' + esc(p.to || '') + '">' +
        esc(label) + ' · ' + esc(p.date.slice(5).replace('-', '/')) + '</button></li>';
    }).join('');
  }

  // ---- data helpers --------------------------------------------------
  function questionsFor(relKey) {
    var rel = relationByKey(relKey);
    var slugs = rel.question_slugs.slice();
    var usedFallback = null;
    if (!slugs.length && rel.fallback) {
      var fb = relationByKey(rel.fallback);
      slugs = fb.question_slugs.slice();
      usedFallback = fb;
    }
    var qs = slugs.map(function (s) { return DATA.questions[s]; }).filter(Boolean);
    return { questions: qs, usedFallback: usedFallback };
  }
  function tallyFor(q) { return (q && q.tally) ? q.tally : []; }
  function brand(slug) { return (DATA.brands && DATA.brands[slug]) || { name: slug, website: '', genrank_url: '' }; }
  function dots(on, total) {
    var s = '<span class="dots" aria-hidden="true">';
    for (var i = 0; i < total; i++) s += '<span class="dot' + (i < on ? ' on' : '') + '"></span>';
    return s + '</span>';
  }
  function insightSentence(q) {
    var ins = q.insight || {};
    var n = ins.surfaces_total || DATA.surfaces_total, total = ins.total_brands || 0;
    var s = '이 질문에서 AI ' + n + '곳은 모두 ' + total + '개의 이름을 불렀어요.';
    if (ins.single_surface) s += ' 그중 ' + ins.single_surface + '개는 단 한 곳의 AI만 불렀고,';
    s += ' ' + n + '곳 모두가 부른 이름은 ' + (ins.all_surfaces || 0) + '개' + (ins.single_surface ? '예요.' : '뿐이에요.');
    return s;
  }
  function weekNote(q) {
    return (q.week_label || DATA.week_label) + ' 측정';
  }

  // ---- step config ---------------------------------------------------
  var STEPS = [
    { key: 'pick', no: '1', name: '후보 정하기', when: 'D-21 ~ D-15' },
    { key: 'order', no: '2', name: '주문하기', when: 'D-14 ~ D-4' },
    { key: 'book', no: '3', name: '자리·케이크', when: 'D-10 ~ D-2' },
    { key: 'letter', no: '4', name: '마음 준비', when: 'D-3 ~ D-1' },
    { key: 'day', no: '5', name: '전달', when: 'D-day' }
  ];
  var CHECKS = {
    order: [
      ['공식 홈페이지에서 가격과 배송일을 확인했어요', ''],
      ['주문하고 받는 사람 주소를 확인했어요', ''],
      ['배송 조회 번호를 적어 두었어요', '']
    ],
    book: [
      ['함께 식사할 곳을 예약했어요', '주말 저녁이면 미리'],
      ['케이크나 꽃을 미리 주문했어요', ''],
      ['가족 단체방에 날짜를 알렸어요', '아래 문구를 복사해 보내 보세요']
    ],
    letter: [
      ['카드를 저장했어요', ''],
      ['편지를 소리로 들어 봤어요', '']
    ],
    day: [
      ['선물을 전했어요', ''],
      ['사진 한 장 남겼어요', '다음 해 후보를 고를 때 떠올라요']
    ]
  };
  var TONES = {
    warm: '{to}, 늘 고맙고 사랑해요. 올해도 건강하고 하고 싶은 일 다 하시길 바라요.',
    plain: '{to}, 생신 축하드려요. 작은 선물이지만 마음이 잘 전해지면 좋겠어요.',
    fun: '{to}, 오늘만큼은 아무것도 안 하시고 푹 쉬세요. 제가 다 챙길게요!'
  };
  function toneFor(name) {
    var t = TONES[name] || TONES.warm;
    return t.replace('{to}', state.to || relationByKey(state.rel).call);
  }
  function stageFor(d) {
    if (d > 14) return 'pick';
    if (d > 4) return 'order';
    if (d > 1) return 'book';
    if (d > 0) return 'letter';
    return 'day';
  }

  // ---- rendering -----------------------------------------------------
  function pickList(q) {
    var list = tallyFor(q).slice(0, 4);
    if (!list.length) return '<p class="notice">이 질문에는 아직 AI가 부른 이름이 없어요.</p>';
    return '<ul class="picks">' + list.map(function (t, i) {
      var b = brand(t.slug);
      var chosen = state.chosen === t.slug;
      var ev = 'AI ' + DATA.surfaces_total + '곳 중 ' + t.surface_count + '곳이 이름을 불렀어요. ' +
        '답변 ' + t.named_count + '개에서 불렸고 평균 ' + t.mean_rank + '위. · ' + weekNote(q);
      return '<li class="pick' + (chosen ? ' is-chosen' : '') + '">' +
        '<div class="pick-row">' +
          '<span class="pick-order">' + (i + 1) + '</span>' +
          '<a class="pick-name" href="b/' + encodeURIComponent(t.slug) + '/">' + esc(t.name) + '</a>' +
          '<span class="pick-count">AI ' + DATA.surfaces_total + '곳 중 ' + t.surface_count + '곳' + dots(t.surface_count, DATA.surfaces_total) + '</span>' +
        '</div>' +
        '<p class="pick-ev">' + esc(ev) + '</p>' +
        '<p class="pick-links">' +
          '<a href="' + esc(q.genrank_url) + '" rel="noopener">GenRank.com에서 이 브랜드 보기</a>' +
          '<a href="q/' + encodeURIComponent(q.slug) + '/">이 질문의 AI 답 전체</a>' +
        '</p>' +
        '<button type="button" class="btn btn-block pick-btn' + (chosen ? '' : ' btn-line') + '" data-choose="' + esc(t.slug) + '" aria-pressed="' + chosen + '">' +
          (chosen ? '이 후보로 정했어요' : '이 후보로 정하기') + '</button>' +
      '</li>';
    }).join('') + '</ul>';
  }

  function stepPick(q, isNow, usedFallback) {
    var fbNote = usedFallback ? '<p class="notice neutral">' + esc(relationByKey(state.rel).label) + ' 질문이 아직 없어서 ‘' + esc(usedFallback.label) + '’ 질문으로 보여 줍니다.</p>' : '';
    return fbNote +
      '<p class="step-guide">AI 6곳이 이번 주 가장 많이 함께 부른 이름부터 보세요. 마음에 드는 후보를 하나 정하면 다음 단계가 열립니다.</p>' +
      pickList(q) +
      '<p class="fact"><b>' + esc(insightSentence(q)) + '</b><span class="src">출처: GenRank.com · ' + esc(weekNote(q)) + ' · ' +
      '<a href="' + esc(q.genrank_url) + '" rel="noopener">질문 원문</a></span></p>';
  }

  function stepOrder(q) {
    var chosenSlug = state.chosen;
    if (!chosenSlug) {
      return '<p class="step-guide">아직 정한 후보가 없어요. 1단계에서 마음에 드는 이름을 골라 주세요.</p>';
    }
    var b = brand(chosenSlug);
    var site = b.website ? '<a class="link-out" href="' + esc(b.website) + '" rel="noopener nofollow" target="_blank">' + esc(b.name) + ' 공식 홈페이지 열기</a>'
      : '<p class="step-guide">이 이름의 공식 홈페이지 주소가 GenRank에 아직 없어요. 검색에서 ‘' + esc(b.name) + ' 공식몰’을 찾아보세요.</p>';
    return '<div class="chosen-box"><p class="lbl">정한 후보</p><p class="nm">' + esc(b.name) + '</p></div>' +
      site + checksList('order');
  }
  function checksList(key) {
    return '<ul class="checks">' + (CHECKS[key] || []).map(function (c, i) {
      var id = key + ':' + i;
      var on = !!state.checks[id];
      return '<li><label><input type="checkbox" data-check="' + id + '"' + (on ? ' checked' : '') + '><span>' + esc(c[0]) +
        (c[1] ? '<span class="q">' + esc(c[1]) + '</span>' : '') + '</span></label></li>';
    }).join('') + '</ul>';
  }
  function stepBook() {
    var msg = (state.to || relationByKey(state.rel).call) + ' ' + occasionWord(state.rel) + ' ' + fmtDate(parseISO(state.date)) + '이에요. 그날 시간 괜찮으세요?';
    return '<p class="step-guide">식사 자리와 케이크는 D-10을 넘기면 주말 예약이 먼저 차요. 가족 단체방에는 날짜부터 알려 두세요.</p>' +
      checksList('book') +
      '<p><button type="button" class="btn btn-line" data-copy="' + esc(msg) + '">가족에게 보낼 날짜 문구 복사</button></p>';
  }
  function stepLetter() {
    var message = state.message || toneFor(state.tone);
    return '<p class="step-guide">한 줄이면 충분해요. 이름과 문구를 넣고 카드를 저장하거나, 기기 목소리로 읽어 들려주세요.</p>' +
      '<div class="cardtools">' +
        '<div>' +
          '<div class="field"><label class="label" for="card-from">보내는 사람</label>' +
            '<input id="card-from" type="text" maxlength="20" placeholder="예: 큰아들" value="' + esc(state.from) + '"></div>' +
          '<div class="field"><label class="label" for="card-msg">카드에 쓸 한두 문장</label>' +
            '<div class="tone-row" role="group" aria-label="문구 분위기">' +
              toneBtn('warm', '다정하게') + toneBtn('plain', '담백하게') + toneBtn('fun', '유머러스하게') +
            '</div>' +
            '<textarea id="card-msg" rows="4" maxlength="140">' + esc(message) + '</textarea>' +
            '<p class="sub">글자 수는 140자까지. 카드에는 지금 문구가 그대로 들어가요.</p></div>' +
          '<div class="card-actions">' +
            '<button type="button" class="btn" id="card-save">카드 PNG로 저장</button>' +
            '<button type="button" class="btn btn-line" id="card-speak">소리로 읽어 주기</button>' +
          '</div>' +
          '<p class="sub" id="card-status" role="status"></p>' +
        '</div>' +
        '<div><canvas id="card-canvas" class="card-preview" width="1080" height="1350" role="img" aria-label="생신 카드 미리보기"></canvas></div>' +
      '</div>' +
      checksList('letter');
  }
  function toneBtn(t, label) {
    return '<button type="button" data-tone="' + t + '" aria-pressed="' + (state.tone === t) + '">' + label + '</button>';
  }
  function stepDay() {
    var d = parseISO(state.date);
    var dday = diffDays(d, today());
    var past = dday < 0 ? '<p class="notice">보낼 날이 ' + Math.abs(dday) + '일 지났어요. 다음 해 같은 날로 다시 계산할까요? ' +
      '<button type="button" class="btn btn-line" data-nextyear>다음 해로 바꾸기</button></p>' : '';
    return past + '<p class="step-guide">' +
      (dday === 0 ? '오늘이 그날이에요. 선물을 건네고 한 줄 남겨 보세요.' : '그날 하루 전에 선물과 카드를 가방에 넣어 두면 잊지 않아요.') +
      '</p>' + checksList('day');
  }

  function renderPlan() {
    var d = parseISO(state.date) || addDays(today(), 21);
    var t = today();
    var dday = diffDays(d, t);
    var rel = relationByKey(state.rel);
    var cur = stageFor(dday);
    var curIdx = STEPS.findIndex(function (s) { return s.key === cur; });
    var who = (state.to || rel.label) + ' ' + occasionWord(state.rel);

    var data = questionsFor(state.rel);
    var q = data.questions[0] || null;

    var notices = '';
    if (dday < 0) {
      // handled inside the day step
    } else if (dday > 400) {
      notices += '<p class="notice neutral">1년 넘게 남았어요. 준비표는 그대로 보여 주고, 알림은 가까워지면 다시 받는 게 좋아요.</p>';
    }
    var stale = DATA.week_start ? diffDays(t, parseISO(DATA.week_start)) : 0;
    if (stale > 10) {
      notices += '<p class="notice neutral">이 데이터는 ' + stale + '일 전 ' + esc(DATA.week_label) + ' 측정이에요. 새 주 측정이 나오면 다시 빌드됩니다.</p>';
    }
    if (!q) {
      notices += '<p class="notice">이 관계의 선물 질문 데이터가 아직 없어요. <a href="#thisweek">이번 주 선물 질문</a>에서 다른 질문을 골라 보세요.</p>';
    }

    var html = '' +
      '<div class="plan-head">' +
        '<p class="dday"><strong>' + (dday > 0 ? 'D-' + dday : (dday === 0 ? 'D-DAY' : 'D+' + Math.abs(dday))) + '</strong>' +
          '<span class="who">' + esc(who) + '</span></p>' +
        '<p class="plan-when">' + esc(fmtDate(d)) + ' · 오늘 ' + esc(fmtDate(t)) + ' 기준</p>' +
        (dday >= 0 ? '<p class="now-line">오늘 할 일: <b>' + esc(STEPS[curIdx].name) + '</b> — ' + esc(STEPS[curIdx].when) + ' 사이</p>' : '') +
        notices +
      '</div>' +
      '<ol class="steps">' + STEPS.map(function (s, i) {
        var cls = 'step' + (s.key === cur ? ' is-now' : '') + (i < curIdx ? ' is-past' : '');
        var body = '';
        if (s.key === 'pick') body = q ? stepPick(q, s.key === cur, data.usedFallback) : '';
        else if (s.key === 'order') body = stepOrder(q);
        else if (s.key === 'book') body = stepBook();
        else if (s.key === 'letter') body = stepLetter();
        else if (s.key === 'day') body = stepDay();
        return '<li class="' + cls + '" data-step="' + s.key + '">' +
          '<div class="step-head"><span class="step-no">' + s.no + '</span><h3>' + esc(s.name) + '</h3>' +
            (s.key === cur ? '<span class="step-tag">오늘 할 일</span>' : '') +
            '<span class="when">' + esc(s.when) + '</span></div>' + body + '</li>';
      }).join('') + '</ol>' +
      '<div class="plan-actions">' +
        '<button type="button" class="btn btn-accent" id="ics-btn">캘린더 알림 파일(.ics) 받기</button>' +
        '<button type="button" class="btn btn-line" id="share-btn">이 준비표 주소 복사</button>' +
      '</div>' +
      '<p class="savestate" id="savestate" role="status"></p>' +
      '<p class="plan-foot">체크 표시와 고른 후보는 이 기기 브라우저에만 저장돼요. 서버로 보내지 않습니다. 후보와 근거는 GenRank.com이 ' +
        esc(weekNote(q || { week_label: DATA.week_label })) + '에 측정한 AI 답변에서 셌어요. 출처: GenRank.com</p>';

    planEl.innerHTML = html;
    drawCard();
  }

  // ---- card ----------------------------------------------------------
  function wrapLines(ctx, text, maxWidth) {
    var lines = [];
    var paragraphs = String(text || '').split(/\n+/);
    paragraphs.forEach(function (p) {
      var words = p.split(/(\s+)/).filter(function (w) { return w !== ''; });
      var line = '';
      words.forEach(function (w) {
        var test = line + w;
        if (ctx.measureText(test).width > maxWidth && line.trim() !== '') {
          lines.push(line.trimEnd());
          line = w.trimStart();
        } else {
          line = test;
        }
      });
      if (line.trim() !== '') lines.push(line.trimEnd());
      lines.push(null);
    });
    if (lines.length && lines[lines.length - 1] === null) lines.pop();
    return lines;
  }
  function drawCard() {
    var canvas = document.getElementById('card-canvas');
    if (!canvas) return;
    var ctx = canvas.getContext('2d');
    var W = 1080, H = 1350;
    var serif = '"Noto Serif KR","Nanum Myeongjo","Apple SD Gothic Neo",serif';
    var sans = '"Pretendard","Apple SD Gothic Neo","Noto Sans KR",sans-serif';
    ctx.clearRect(0, 0, W, H);
    ctx.fillStyle = '#F7F1E4'; ctx.fillRect(0, 0, W, H);
    ctx.strokeStyle = '#221D17'; ctx.lineWidth = 4; ctx.strokeRect(34, 34, W - 68, H - 68);
    ctx.lineWidth = 1.5; ctx.strokeStyle = '#B9AB92'; ctx.strokeRect(50, 50, W - 100, H - 100);

    // seal
    ctx.fillStyle = '#A3352A'; ctx.fillRect(82, 82, 58, 58);
    ctx.fillStyle = '#F7F1E4'; ctx.font = '700 34px ' + serif; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    ctx.fillText('챙', 111, 113);

    ctx.textAlign = 'right'; ctx.textBaseline = 'alphabetic';
    ctx.fillStyle = '#847866'; ctx.font = '400 21px ' + sans;
    ctx.fillText('GenRank.com · ' + (DATA.week_label || '') + ' 측정', W - 82, 108);

    var rel = relationByKey(state.rel);
    var to = state.to || rel.call;
    var occ = occasionWord(state.rel);
    ctx.textAlign = 'left'; ctx.fillStyle = '#221D17';
    ctx.font = '700 84px ' + serif;
    var head = wrapLines(ctx, to + '님,', W - 164);
    var y = 310;
    head.forEach(function (l) { if (l !== null) { ctx.fillText(l, 82, y); y += 100; } });
    ctx.fillStyle = '#A3352A';
    ctx.font = '700 84px ' + serif;
    ctx.fillText(occ + ' 축하해요.', 82, y);

    var msg = state.message || toneFor(state.tone);
    ctx.fillStyle = '#221D17'; ctx.font = '400 46px ' + sans;
    y += 110;
    var lines = wrapLines(ctx, msg, W - 164);
    lines.slice(0, 9).forEach(function (l) {
      if (l === null) { y += 28; return; }
      ctx.fillText(l, 82, y); y += 68;
    });

    var d = parseISO(state.date) || today();
    ctx.fillStyle = '#5B5245'; ctx.font = '400 30px ' + sans;
    ctx.fillText(fmtDate(d), 82, H - 176);
    if (state.from) {
      ctx.textAlign = 'right';
      ctx.fillText('from. ' + state.from, W - 82, H - 176);
      ctx.textAlign = 'left';
    }
    ctx.fillStyle = '#847866'; ctx.font = '400 20px ' + sans;
    ctx.fillText('AI가 이번 주 부른 선물 후보에서 고른 카드예요 · 출처: GenRank.com', 82, H - 108);
  }

  function cardStatus(text) {
    var n = document.getElementById('card-status');
    if (n) n.textContent = text;
  }
  function saveCard() {
    var canvas = document.getElementById('card-canvas');
    if (!canvas) return;
    try {
      var a = document.createElement('a');
      a.href = canvas.toDataURL('image/png');
      a.download = 'chaenggim-card-' + state.date + '.png';
      document.body.appendChild(a); a.click(); a.remove();
      cardStatus('카드를 PNG 파일로 저장했어요. 사진첩이나 카톡으로 보내 보세요.');
    } catch (e) {
      cardStatus('이 브라우저에서는 저장이 막혔어요. 카드를 길게 눌러 저장해 보세요.');
    }
  }
  function speakCard() {
    if (!('speechSynthesis' in window)) {
      cardStatus('이 브라우저는 소리로 읽기를 지원하지 않아요. 카드를 저장해 직접 읽어 주세요.');
      return;
    }
    var rel = relationByKey(state.rel);
    var text = (state.to || rel.call) + '님, ' + occasionWord(state.rel) + ' 축하해요. ' + (state.message || toneFor(state.tone));
    try {
      window.speechSynthesis.cancel();
      var u = new SpeechSynthesisUtterance(text);
      u.lang = 'ko-KR'; u.rate = 0.92;
      window.speechSynthesis.speak(u);
      cardStatus('기기 목소리로 읽어 주고 있어요. 소리를 켜 두세요.');
    } catch (e) {
      cardStatus('소리로 읽기를 시작하지 못했어요.');
    }
  }

  // ---- clipboard / ics / share --------------------------------------
  function copyText(text, okMsg) {
    function done() { setSaveNote(okMsg || '복사했어요.'); }
    if (navigator.clipboard && window.isSecureContext) {
      navigator.clipboard.writeText(text).then(done).catch(function () { fallbackCopy(text, done); });
    } else {
      fallbackCopy(text, done);
    }
  }
  function fallbackCopy(text, done) {
    var ta = document.createElement('textarea');
    ta.value = text; ta.setAttribute('readonly', ''); ta.style.position = 'fixed'; ta.style.top = '-1000px';
    document.body.appendChild(ta); ta.select();
    try { document.execCommand('copy'); done(); } catch (e) { setSaveNote('복사가 안 돼요. 길게 눌러 직접 복사해 주세요.'); }
    ta.remove();
  }
  function icsEscape(s) { return String(s).replace(/\\/g, '\\\\').replace(/;/g, '\\;').replace(/,/g, '\\,').replace(/\n/g, '\\n'); }
  function ymd(d) { return '' + d.getFullYear() + pad(d.getMonth() + 1) + pad(d.getDate()); }
  function buildICS() {
    var d = parseISO(state.date) || today();
    var rel = relationByKey(state.rel);
    var who = (state.to || rel.label);
    var occ = occasionWord(state.rel);
    var items = [
      [-21, 'D-21 · ' + who + ' ' + occ + ' 선물 후보 정하기', 'GenRank.com 이번 주 AI 추천에서 후보를 골라요.'],
      [-10, 'D-10 · ' + who + ' 선물 주문하기', '배송일을 확인하고 주문해요.'],
      [-4, 'D-4 · ' + who + ' 자리·케이크 예약 확인', '예약 시간과 인원을 다시 확인해요.'],
      [-1, 'D-1 · ' + who + ' 카드 준비하기', '카드를 저장하고 선물을 챙겨 두세요.'],
      [0, 'D-DAY · ' + who + ' ' + occ, '선물을 전하고 한 줄 남겨요.']
    ];
    var stamp = '20270101T000000Z';
    var out = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//챙김//GenRank contest//KO', 'CALSCALE:GREGORIAN', 'METHOD:PUBLISH'];
    items.forEach(function (it, i) {
      var day = addDays(d, it[0]);
      out.push('BEGIN:VEVENT');
      out.push('UID:chaenggim-' + ymd(d) + '-' + i + '@genrank-chaenggim');
      out.push('DTSTAMP:' + stamp);
      out.push('DTSTART;TZID=Asia/Seoul:' + ymd(day) + 'T090000');
      out.push('DTEND;TZID=Asia/Seoul:' + ymd(day) + 'T093000');
      out.push('SUMMARY:' + icsEscape(it[1]));
      out.push('DESCRIPTION:' + icsEscape(it[2] + ' (출처: GenRank.com)'));
      out.push('BEGIN:VALARM', 'TRIGGER:-PT15M', 'ACTION:DISPLAY', 'DESCRIPTION:' + icsEscape(it[1]), 'END:VALARM');
      out.push('END:VEVENT');
    });
    out.push('END:VCALENDAR');
    return out.join('\r\n');
  }
  function downloadICS() {
    try {
      var blob = new Blob([buildICS()], { type: 'text/calendar;charset=utf-8' });
      var a = document.createElement('a');
      a.href = URL.createObjectURL(blob);
      a.download = 'chaenggim-' + state.date + '.ics';
      document.body.appendChild(a); a.click(); a.remove();
      setTimeout(function () { URL.revokeObjectURL(a.href); }, 3000);
      setSaveNote('캘린더 알림 파일을 받았어요. 파일을 열면 캘린더 앱에 다섯 개 일정이 담겨요.');
    } catch (e) {
      setSaveNote('캘린더 파일을 만들지 못했어요. 이 브라우저에서 다시 시도해 주세요.');
    }
  }
  function shareURL() {
    var url = location.href.split('#')[0];
    copyText(url, '이 준비표 주소를 복사했어요. 가족에게 보내면 같은 화면이 열려요.');
    if (navigator.share) {
      // 공유 시트는 사용자가 원할 때만: 복사가 기본
    }
  }

  // ---- form / events -------------------------------------------------
  function syncForm() {
    var r = form.querySelector('input[name="rel"][value="' + state.rel + '"]');
    if (r) r.checked = true;
    var to = form.querySelector('#to'); if (to) to.value = state.to;
    var date = form.querySelector('#date'); if (date) date.value = state.date;
  }
  function syncURL() {
    var p = new URLSearchParams();
    p.set('rel', state.rel);
    p.set('date', state.date);
    if (state.to) p.set('to', state.to);
    try { history.replaceState(null, '', location.pathname + '?' + p.toString() + location.hash); } catch (e) { /* ignore */ }
  }
  function applyForm() {
    var relEl = form.querySelector('input[name="rel"]:checked');
    var newRel = relEl ? relEl.value : state.rel;
    var toEl = form.querySelector('#to');
    var dateEl = form.querySelector('#date');
    var d = parseISO(dateEl && dateEl.value);
    state.rel = newRel;
    state.to = (toEl && toEl.value || '').trim().slice(0, 20);
    if (d) state.date = iso(d);
    state.chosen = null; state.checks = {}; state.message = ''; state.tone = 'warm'; state.from = '';
    loadState();
    rememberPerson();
    renderPeople();
    syncURL();
    renderPlan();
    setSaveNote('');
    planEl.scrollIntoView({ block: 'start', behavior: 'smooth' });
  }

  form.addEventListener('submit', function (e) { e.preventDefault(); applyForm(); });

  planEl.addEventListener('click', function (e) {
    var t = e.target.closest ? e.target.closest('button') : null;
    if (!t) return;
    if (t.hasAttribute('data-choose')) {
      state.chosen = t.getAttribute('data-choose');
      saveState();
      renderPlan();
      var orderStep = planEl.querySelector('[data-step="order"]');
      if (orderStep) orderStep.scrollIntoView({ block: 'center', behavior: 'smooth' });
      setSaveNote('이 후보로 정했어요. 이 기기에 저장했습니다.');
      return;
    }
    if (t.hasAttribute('data-tone')) {
      state.tone = t.getAttribute('data-tone');
      state.message = toneFor(state.tone);
      var ta = document.getElementById('card-msg');
      if (ta) ta.value = state.message;
      saveState(true);
      planEl.querySelectorAll('[data-tone]').forEach(function (b) {
        b.setAttribute('aria-pressed', b.getAttribute('data-tone') === state.tone ? 'true' : 'false');
      });
      drawCard();
      return;
    }
    if (t.hasAttribute('data-copy')) { copyText(t.getAttribute('data-copy'), '날짜 문구를 복사했어요. 단체방에 붙여 넣어 보내세요.'); return; }
    if (t.id === 'card-save') { saveCard(); return; }
    if (t.id === 'card-speak') { speakCard(); return; }
    if (t.id === 'ics-btn') { downloadICS(); return; }
    if (t.id === 'share-btn') { shareURL(); return; }
    if (t.hasAttribute('data-nextyear')) {
      var d = parseISO(state.date) || today();
      state.date = iso(new Date(d.getFullYear() + 1, d.getMonth(), d.getDate()));
      state.checks = {}; state.chosen = null;
      syncForm(); syncURL(); saveState(true); renderPlan();
      return;
    }
  });
  planEl.addEventListener('change', function (e) {
    var t = e.target;
    if (t && t.hasAttribute && t.hasAttribute('data-check')) {
      state.checks[t.getAttribute('data-check')] = t.checked;
      saveState();
    }
  });
  planEl.addEventListener('input', function (e) {
    var t = e.target;
    if (!t) return;
    if (t.id === 'card-msg') { state.message = t.value.slice(0, 140); saveState(true); drawCard(); }
    if (t.id === 'card-from') { state.from = t.value.slice(0, 20); saveState(true); drawCard(); }
  });

  document.addEventListener('click', function (e) {
    var t = e.target.closest ? e.target.closest('[data-person]') : null;
    if (!t) return;
    var parts = t.getAttribute('data-person').split('|');
    state.rel = parts[0]; state.date = parts[1]; state.to = parts[2] || '';
    state.chosen = null; state.checks = {}; state.message = ''; state.from = ''; state.tone = 'warm';
    loadState(); syncForm(); syncURL(); renderPlan(); setSaveNote('');
    planEl.scrollIntoView({ block: 'start', behavior: 'smooth' });
  });

  // ---- boot ----------------------------------------------------------
  syncForm();
  loadState();
  renderPeople();
  renderPlan();
  if (document.fonts && document.fonts.ready) { document.fonts.ready.then(drawCard).catch(function () {}); }
})();

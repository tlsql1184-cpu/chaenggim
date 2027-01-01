/* 챙김 v2 — 떠보기 카드. 브랜드 이름도 AI 이야기도 없이 선물의 결 세 가지 중 하나를 고르게 한다.
   고른 방향은 준비표 주소(?rel=…&date=…&to=…&hint=<질문>&picked=<번호>)로 돌려준다. 서버 없음. */
(function () {
  'use strict';
  var el = document.getElementById('hint-data');
  var card = document.getElementById('hint-card');
  var result = document.getElementById('hint-result');
  var opts = document.getElementById('hint-options');
  if (!el || !card || !result || !opts) return;
  var DATA;
  try { DATA = JSON.parse(el.textContent); } catch (e) {
    card.innerHTML = '<p class="notice">떠보기 카드 데이터를 읽지 못했어요. <a href="../">챙김 준비표로 돌아가기</a></p>';
    return;
  }
  var params = new URLSearchParams(location.search);
  var relKey = params.get('rel') || 'parents';
  var rel = (DATA.relations || {})[relKey];
  if (!rel) {
    for (var k in DATA.relations) { if (Object.prototype.hasOwnProperty.call(DATA.relations, k) && DATA.relations[k].slots.length) { rel = DATA.relations[k]; relKey = k; break; } }
  }
  var to = (params.get('to') || '').slice(0, 20);
  var date = params.get('date') || '';
  var who = to || (rel && rel.call) || '';

  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function copyText(text) {
    var status = document.getElementById('hint-copy-status');
    function done() { if (status) status.textContent = '링크를 복사했어요. 그대로 보내 주세요.'; }
    if (navigator.clipboard && window.isSecureContext) {
      navigator.clipboard.writeText(text).then(done).catch(function () { fallback(text, done); });
    } else { fallback(text, done); }
  }
  function fallback(text, done) {
    var ta = document.getElementById('hint-return');
    if (ta) { ta.focus(); ta.select(); }
    try { document.execCommand('copy'); done(); } catch (e) {
      var status = document.getElementById('hint-copy-status');
      if (status) status.textContent = '복사가 안 되면 위 주소를 길게 눌러 직접 복사해 주세요.';
    }
  }

  if (!rel || !rel.slots || !rel.slots.length) {
    opts.innerHTML = '<li class="empty-state" role="status"><p class="empty-title">이 관계의 떠보기 선택지가 아직 없어요.</p>' +
      '<p><a href="../">챙김 준비표로 돌아가</a> 다른 관계를 골라 주세요.</p></li>';
    return;
  }

  var forEl = document.getElementById('hint-for');
  if (forEl) forEl.textContent = (who ? who + '께' : '잠깐만요');
  var lede = document.getElementById('hint-lede');
  if (lede) {
    var occ = relKey === 'parents' ? '생신' : (relKey === 'partner' ? '기념일' : '생일');
    lede.textContent = (who ? who + '의 ' : '') + occ + ' 선물, 아무거나 사 주고 싶진 않은데 직접 물어보긴 어색해서요. 브랜드 이름 없이 분위기만 세 가지로 여쭤볼게요.';
  }

  opts.innerHTML = rel.slots.map(function (s, i) {
    return '<li><button type="button" class="hint-opt" data-i="' + i + '">' +
      '<span class="hint-no">' + (i + 1) + '</span><span class="hint-phrase">' + esc(s.phrase) + '</span></button></li>';
  }).join('');

  opts.addEventListener('click', function (e) {
    var t = e.target.closest ? e.target.closest('.hint-opt') : null;
    if (!t) return;
    var i = parseInt(t.getAttribute('data-i'), 10);
    var slot = rel.slots[i];
    if (!slot) return;
    var base = new URL('./', location.href).href;  // …/hint/ → site root for '../'
    var root = new URL('../', location.href).href;
    var p = new URLSearchParams();
    p.set('rel', relKey);
    if (date) p.set('date', date);
    if (to) p.set('to', to);
    p.set('hint', slot.slug);
    p.set('picked', String(i));
    var back = root + '?' + p.toString();
    card.hidden = true;
    result.hidden = false;
    result.innerHTML =
      '<div class="hint-result-card" role="status">' +
        '<p class="eyebrow">고르셨네요, 고마워요</p>' +
        '<p class="result-pick"><span class="hint-no">' + (i + 1) + '</span><span>' + esc(slot.phrase) + '</span></p>' +
        '<p class="hint-lede">이 선택을 선물 준비하는 분께 전해 주세요. 아래 링크를 복사해 보내면, 그 방향의 AI 추천 후보가 열려요.</p>' +
        '<label class="label" for="hint-return">전달할 링크</label>' +
        '<input id="hint-return" class="hint-return" type="text" readonly value="' + esc(back) + '">' +
        '<div class="bp-actions">' +
          '<button type="button" class="btn btn-accent" id="hint-copy">이 답 보내기 (링크 복사)</button>' +
          '<a class="btn btn-line" href="../">챙김 준비표 열기</a>' +
        '</div>' +
        '<p class="sub" id="hint-copy-status" role="status"></p>' +
        '<p><button type="button" class="btn btn-line" id="hint-again">다시 고르기</button></p>' +
      '</div>';
    var copyBtn = document.getElementById('hint-copy');
    if (copyBtn) copyBtn.addEventListener('click', function () { copyText(back); });
    var again = document.getElementById('hint-again');
    if (again) again.addEventListener('click', function () {
      result.hidden = true; result.innerHTML = ''; card.hidden = false;
    });
  });
})();

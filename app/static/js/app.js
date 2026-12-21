(function () {
  var f = document.getElementById('upload-form');
  if (f) {
    var input = document.getElementById('image'), prev = document.getElementById('preview'), drop = document.getElementById('drop');
    function show() {
      var file = input.files[0]; if (!file) return;
      var r = new FileReader(); r.onload = function (e) { prev.src = e.target.result; prev.classList.remove('d-none'); };
      r.readAsDataURL(file);
    }
    input.addEventListener('change', show);
    ['dragover', 'dragenter'].forEach(function (ev) { drop.addEventListener(ev, function (e) { e.preventDefault(); drop.classList.add('over'); }); });
    ['dragleave', 'drop'].forEach(function (ev) { drop.addEventListener(ev, function (e) { e.preventDefault(); drop.classList.remove('over'); }); });
    drop.addEventListener('drop', function (e) { if (e.dataTransfer.files.length) { input.files = e.dataTransfer.files; show(); } });
    f.addEventListener('submit', function () {
      document.getElementById('submit-btn').disabled = true; document.getElementById('busy').classList.remove('d-none');
    });
  }
  var box = document.getElementById('advisory-box');
  if (box) {
    var out = document.getElementById('stream'), err = document.getElementById('adv-error'),
        loading = document.getElementById('loading'), btn = document.getElementById('regen'),
        saved = document.getElementById('saved'), MARK = '[[ERROR]]';
    function fail(msg) {
      loading.classList.add('d-none'); err.textContent = msg; err.classList.remove('d-none');
      btn.textContent = 'Try again'; btn.classList.remove('d-none'); btn.disabled = false;
    }
    function run() {
      err.classList.add('d-none'); btn.classList.add('d-none'); btn.disabled = true;
      if (saved) saved.classList.add('d-none');
      out.textContent = ''; out.classList.remove('d-none'); loading.classList.remove('d-none');
      fetch(box.dataset.url, { method: 'POST', headers: { 'X-CSRFToken': box.dataset.csrf } }).then(function (r) {
        if (!r.ok) throw new Error('http');
        var rd = r.body.getReader(), dec = new TextDecoder(), acc = '';
        function pump() {
          return rd.read().then(function (x) {
            if (x.done) {
              if (acc.indexOf(MARK) >= 0) { out.classList.add('d-none'); fail(acc.split(MARK)[1]); }
              else location.reload();
              return;
            }
            acc += dec.decode(x.value, { stream: true });
            out.textContent = acc.split(MARK)[0];
            return pump();
          });
        }
        return pump();
      }).catch(function () { out.classList.add('d-none'); fail('Could not generate the advisory. Is Ollama running?'); });
    }
    btn.addEventListener('click', run);
    if (box.dataset.has === '0') run();
  }
})();

(function () {
  var wc = document.getElementById('weather-card');
  if (wc) fetch(wc.dataset.url, { credentials: 'same-origin' }).then(function (r) { return r.text(); })
    .then(function (h) { wc.innerHTML = h; }).catch(function () {});
})();

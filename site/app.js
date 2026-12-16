(function () {
  "use strict";

  var btn = document.getElementById("copy-btn");
  var line = document.getElementById("agent-line");
  var status = document.getElementById("copy-status");
  if (!btn || !line || !status) return;

  var text = line.textContent.trim();

  function done() {
    btn.textContent = "已复制";
    btn.classList.add("copied");
    status.textContent = "已复制，可以发给你的 Agent 了。";
    setTimeout(function () {
      btn.textContent = "复制";
      btn.classList.remove("copied");
      status.textContent = "";
    }, 2600);
  }

  function fail() {
    status.textContent = "复制未成功，请手动选中上面的文字复制。";
  }

  function fallback() {
    try {
      var ta = document.createElement("textarea");
      ta.value = text;
      ta.setAttribute("readonly", "");
      ta.style.position = "fixed";
      ta.style.opacity = "0";
      document.body.appendChild(ta);
      ta.select();
      var ok = document.execCommand("copy");
      document.body.removeChild(ta);
      ok ? done() : fail();
    } catch (e) {
      fail();
    }
  }

  btn.addEventListener("click", function () {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(done).catch(fallback);
    } else {
      fallback();
    }
  });
})();

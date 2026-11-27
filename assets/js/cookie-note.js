/* Essential-cookie notice. No tracking; dismissal is stored locally. */
(function () {
  "use strict";

  const notice = document.getElementById("cookie-note");
  if (!notice) return;

  const key = "ypi-cookie-notice";
  try {
    if (window.localStorage.getItem(key) === "dismissed") return;
  } catch {
    /* Storage can be unavailable; show the notice without persisting. */
  }

  notice.hidden = false;

  const dismiss = () => {
    notice.hidden = true;
    try {
      window.localStorage.setItem(key, "dismissed");
    } catch {
      /* Ignore storage failures. */
    }
  };

  const button = notice.querySelector("[data-cookie-dismiss]");
  if (button) button.addEventListener("click", dismiss);
})();

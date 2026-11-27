/* Remember whether the setup walkthrough was dismissed. */
(function () {
  "use strict";

  const guide = document.getElementById("setup-guide");
  const reveal = document.getElementById("show-setup-guide");
  if (!guide) return;

  const revealWrap = reveal ? reveal.closest(".setup-reveal") : null;
  const key = "ypi-setup-guide";
  const setHidden = (hidden) => {
    guide.hidden = hidden;
    if (reveal) reveal.hidden = !hidden;
    if (revealWrap) revealWrap.hidden = !hidden;
  };

  // The guide starts visible, so the reveal link wrapper starts hidden.
  if (revealWrap) revealWrap.hidden = true;

  try {
    if (window.localStorage.getItem(key) === "dismissed") setHidden(true);
  } catch {
    /* Storage can be unavailable; keep the guide visible. */
  }

  document.querySelectorAll("[data-setup-dismiss]").forEach((button) => {
    button.addEventListener("click", () => {
      setHidden(true);
      if (reveal) reveal.focus();
      try {
        window.localStorage.setItem(key, "dismissed");
      } catch {
        /* Ignore storage failures. */
      }
    });
  });

  if (reveal) {
    reveal.addEventListener("click", (event) => {
      event.preventDefault();
      setHidden(false);
      try {
        window.localStorage.removeItem(key);
      } catch {
        /* Ignore storage failures. */
      }
      guide.querySelector("h2")?.focus();
    });
  }
})();

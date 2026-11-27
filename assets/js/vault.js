/* Server-rendered vault: dialog, mobile drawer picker, and delete confirmation. */
(function () {
  "use strict";

  const dialog = document.getElementById("add-dialog");
  const openDialog = () => {
    if (dialog && !dialog.open) dialog.showModal();
  };

  document.querySelectorAll("[data-add-record]").forEach((button) => {
    button.addEventListener("click", openDialog);
  });

  document.querySelectorAll("[data-dialog-close]").forEach((button) => {
    button.addEventListener("click", () => dialog && dialog.close());
  });

  if (dialog && dialog.hasAttribute("data-open")) {
    openDialog();
  }

  const picker = document.getElementById("vault-mobile-select");
  if (picker) {
    picker.addEventListener("change", () => {
      if (picker.value) window.location.assign(picker.value);
    });
  }

  document.querySelectorAll("form[data-confirm]").forEach((form) => {
    form.addEventListener("submit", (event) => {
      if (!window.confirm(form.dataset.confirm)) event.preventDefault();
    });
  });
})();

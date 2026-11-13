(function () {
  "use strict";

  const toasts = document.getElementById("toasts");

  function toast(message, level) {
    const el = document.createElement("div");
    el.className = "notice notice-" + (level || "success");
    el.textContent = message;
    toasts.appendChild(el);
    setTimeout(() => el.remove(), 4000);
  }

  function setText(root, selector, value) {
    root.querySelectorAll(selector).forEach((el) => {
      el.textContent = value;
    });
  }

  function updateCartBadge(count) {
    setText(document, "[data-cart-count]", count);
  }

  // Posts a form and returns its JSON, or null if the page is navigating away.
  // FormData carries the CSRF token from the form's hidden field.
  async function post(form) {
    const response = await fetch(form.action, {
      method: "POST",
      body: new FormData(form),
      headers: { "X-Requested-With": "XMLHttpRequest" },
    });
    const data = await response.json();
    if (response.status === 401) {
      window.location.href = data.login_url;
      return null;
    }
    return data;
  }

  const FAILED = "Something went wrong. Please refresh and try again.";

  // --- Quantity steppers ---------------------------------------------------

  document.addEventListener("click", (event) => {
    const button = event.target.closest("[data-step]");
    if (!button) return;

    const input = button.parentElement.querySelector("input");
    const min = Number(input.min);
    const max = Number(input.max);
    if (max < min) return; // sold out

    const next = (Number(input.value) || min) + Number(button.dataset.step);
    const clamped = Math.min(Math.max(next, min), max);
    if (clamped !== Number(input.value)) {
      input.value = clamped;
      input.dispatchEvent(new Event("change", { bubbles: true }));
    }
  });

  // --- Add to cart ---------------------------------------------------------

  document.querySelectorAll("form[data-add-to-cart]").forEach((form) => {
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const button = form.querySelector("button[type=submit]");
      button.disabled = true;
      try {
        const data = await post(form);
        if (data) {
          updateCartBadge(data.cart_count);
          toast(data.message, data.level);
        }
      } catch (error) {
        toast(FAILED, "error");
      } finally {
        button.disabled = false;
      }
    });
  });

  // --- Cart page -----------------------------------------------------------

  // Requests run one at a time so the newest response always sets the totals.
  let queue = Promise.resolve();
  function enqueue(task) {
    queue = queue.then(task).catch(() => toast(FAILED, "error"));
  }

  function applyTotals(data) {
    setText(document, "[data-subtotal]", data.subtotal);
    updateCartBadge(data.cart_count);
    const link = document.querySelector("[data-checkout-link]");
    const blocked = document.querySelector("[data-checkout-blocked]");
    if (link) link.classList.toggle("hidden", !data.can_checkout);
    if (blocked) blocked.classList.toggle("hidden", data.can_checkout);
  }

  document.querySelectorAll("form[data-cart-update]").forEach((form) => {
    const row = form.closest("[data-cart-row]");
    const input = form.querySelector("input[name=quantity]");
    let confirmed = input.value;
    let timer;

    async function send() {
      const data = await post(form);
      if (!data) return;

      if (data.item) {
        confirmed = String(data.item.quantity);
        setText(row, "[data-line-total]", data.item.line_total);
        row
          .querySelector("[data-stock-warning]")
          .classList.toggle("hidden", !data.item.over_stock);
      }
      input.value = confirmed;
      applyTotals(data);
      if (data.level !== "success") toast(data.message, data.level);
    }

    function schedule() {
      clearTimeout(timer);
      timer = setTimeout(() => enqueue(send), 250); // let rapid clicks settle
    }

    input.addEventListener("change", schedule);
    form.addEventListener("submit", (event) => {
      event.preventDefault();
      schedule();
    });
  });

  document.querySelectorAll("form[data-cart-remove]").forEach((form) => {
    form.addEventListener("submit", (event) => {
      event.preventDefault();
      enqueue(async () => {
        const data = await post(form);
        if (!data) return;
        if (data.cart_count === 0) {
          window.location.reload(); // show the empty-cart state
          return;
        }
        form.closest("[data-cart-row]").remove();
        applyTotals(data);
        toast(data.message, data.level);
      });
    });
  });

  // --- Checkout ------------------------------------------------------------

  const checkout = document.querySelector("form[data-checkout]");
  if (checkout) {
    checkout.addEventListener("submit", () => {
      checkout.querySelector("button[type=submit]").disabled = true;
    });
  }

  // --- Images --------------------------------------------------------------

  // Error events don't bubble, so this has to listen in the capture phase.
  document.addEventListener(
    "error",
    (event) => {
      const img = event.target;
      if (img.tagName === "IMG" && img.src !== document.body.dataset.placeholder) {
        img.src = document.body.dataset.placeholder;
      }
    },
    true
  );
})();

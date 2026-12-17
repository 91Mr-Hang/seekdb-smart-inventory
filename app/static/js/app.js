/* 智汇仓 — small progressive-enhancement layer. No framework, no CDN. */
(function () {
  "use strict";

  const $ = (selector, root) => (root || document).querySelector(selector);
  const $$ = (selector, root) => Array.from((root || document).querySelectorAll(selector));

  /* Sidebar ---------------------------------------------------------- */
  const openSidebar = () => document.body.classList.add("sidebar-open");
  const closeSidebar = () => document.body.classList.remove("sidebar-open");
  $$("[data-sidebar-open]").forEach((el) => el.addEventListener("click", openSidebar));
  $$("[data-sidebar-close]").forEach((el) => el.addEventListener("click", closeSidebar));
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") closeSidebar();
  });

  /* Flash messages --------------------------------------------------- */
  $$("[data-flash-close]").forEach((button) => {
    button.addEventListener("click", () => {
      const flash = button.closest(".flash");
      if (flash) flash.remove();
    });
  });
  $$(".flash").forEach((flash) => {
    window.setTimeout(() => {
      flash.style.transition = "opacity .3s ease, transform .3s ease";
      flash.style.opacity = "0";
      flash.style.transform = "translateY(-4px)";
      window.setTimeout(() => flash.remove(), 320);
    }, 8000);
  });

  /* Destructive action confirmation --------------------------------- */
  $$("form[data-confirm]").forEach((form) => {
    form.addEventListener("submit", (event) => {
      if (!window.confirm(form.getAttribute("data-confirm"))) {
        event.preventDefault();
      }
    });
  });

  /* Login helpers ---------------------------------------------------- */
  $$("[data-toggle-password]").forEach((button) => {
    button.addEventListener("click", () => {
      const input = $("#password");
      if (!input) return;
      input.type = input.type === "password" ? "text" : "password";
      button.setAttribute("aria-label", input.type === "password" ? "显示密码" : "隐藏密码");
    });
  });
  $$("[data-demo-user]").forEach((button) => {
    button.addEventListener("click", () => {
      const user = $("#username");
      const password = $("#password");
      if (user) user.value = button.getAttribute("data-demo-user") || "";
      if (password) password.value = button.getAttribute("data-demo-password") || "";
      if (password) password.focus();
    });
  });

  /* Character counter ------------------------------------------------ */
  const description = $("textarea[name='description']");
  const counter = $("[data-char-count]");
  if (description && counter) {
    const update = () => { counter.textContent = String(description.value.length); };
    description.addEventListener("input", update);
    update();
  }

  /* Purchase order rows --------------------------------------------- */
  const poForm = $("[data-po-form]");
  if (poForm) {
    const rows = $("#po-rows");
    const template = $("#po-row-template");
    const totalEl = $("#po-total");

    const money = (value) => "¥" + Number(value || 0).toLocaleString("zh-CN", {
      minimumFractionDigits: 2, maximumFractionDigits: 2,
    });

    const updateRow = (row) => {
      const select = $(".po-product", row);
      const stockEl = $(".po-stock", row);
      const costInput = $(".po-cost", row);
      const qtyInput = $(".po-qty", row);
      const subtotal = $(".po-subtotal", row);
      if (!select) return;
      const option = select.options[select.selectedIndex];
      const stock = option ? option.getAttribute("data-stock") : "";
      const cost = option ? option.getAttribute("data-cost") : "";
      if (stockEl) stockEl.textContent = stock === null || stock === "" ? "—" : stock;
      if (costInput && !costInput.value && cost) costInput.value = Number(cost).toFixed(2);
      const qty = Number(qtyInput && qtyInput.value ? qtyInput.value : 0);
      const unitCost = Number(costInput && costInput.value ? costInput.value : 0);
      if (subtotal) subtotal.textContent = money(qty * unitCost);
    };

    const updateTotal = () => {
      let total = 0;
      $$(".po-row", rows).forEach((row) => {
        const qty = Number(($(".po-qty", row) || {}).value || 0);
        const cost = Number(($(".po-cost", row) || {}).value || 0);
        total += qty * cost;
      });
      if (totalEl) totalEl.textContent = money(total);
    };

    const bindRow = (row) => {
      const select = $(".po-product", row);
      if (select) {
        select.addEventListener("change", () => { updateRow(row); updateTotal(); });
      }
      const cost = $(".po-cost", row);
      if (cost) {
        cost.addEventListener("input", () => { updateRow(row); updateTotal(); });
      }
      const qty = $(".po-qty", row);
      if (qty) {
        qty.addEventListener("input", () => { updateRow(row); updateTotal(); });
      }
      const remove = $("[data-remove-po-row]", row);
      if (remove) {
        remove.addEventListener("click", () => {
          if ($$(".po-row", rows).length <= 1) {
            row.querySelectorAll("input, select").forEach((input) => {
              if (input.name === "quantity") input.value = "1";
              else if (input.name !== "product_id") input.value = "";
            });
            const select = $(".po-product", row);
            if (select) select.value = "";
            updateRow(row);
            updateTotal();
            return;
          }
          row.remove();
          updateTotal();
        });
      }
      updateRow(row);
    };

    $$(".po-row", rows).forEach(bindRow);
    const addButton = $("[data-add-po-row]");
    if (addButton && template) {
      addButton.addEventListener("click", () => {
        const fragment = template.content.cloneNode(true);
        const row = fragment.querySelector(".po-row");
        rows.appendChild(fragment);
        bindRow(row);
        updateTotal();
        const select = $(".po-product", row);
        if (select) select.focus();
      });
    }
    updateTotal();
  }

  /* Outbound preview ------------------------------------------------ */
  const outboundForm = $("[data-outbound-form]");
  if (outboundForm) {
    const select = $("#outbound-product");
    const qty = $("#outbound-qty");
    const available = $("#stock-available");
    const after = $("#stock-after");
    const price = $("#outbound-price");
    const update = () => {
      if (!select) return;
      const option = select.options[select.selectedIndex];
      const stock = option ? option.getAttribute("data-stock") : null;
      const unit = option ? option.getAttribute("data-unit") : "件";
      const unitPrice = option ? option.getAttribute("data-price") : "";
      if (!stock) {
        if (available) available.textContent = "选择商品后显示";
        if (after) after.textContent = "—";
        if (price) price.textContent = "—";
        return;
      }
      if (available) available.textContent = stock + " " + unit;
      if (price) price.textContent = Number(unitPrice).toFixed(2);
      const quantity = Number(qty && qty.value ? qty.value : 0);
      const remaining = Number(stock) - quantity;
      if (after) {
        after.textContent = remaining < 0 ? "库存不足" : remaining + " " + unit;
        after.style.color = remaining < 0 ? "#b42318" : "";
      }
    };
    if (select) select.addEventListener("change", update);
    if (qty) qty.addEventListener("input", update);
    update();
  }

  /* Search: keep focus and allow Enter from filter fields ------------- */
  const searchForm = $("[data-search-form]");
  if (searchForm) {
    const input = $("input[name='q']", searchForm);
    if (input && !input.value) {
      input.focus({ preventScroll: true });
    }
  }

  /* Make tables keyboard-friendly for links -------------------------- */
  $$(".data-table tbody tr").forEach((row) => {
    row.addEventListener("dblclick", () => {
      const link = row.querySelector("a.table-link");
      if (link) window.location.href = link.href;
    });
  });
})();

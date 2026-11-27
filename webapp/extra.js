(function () {
  const tg = window.Telegram && window.Telegram.WebApp ? window.Telegram.WebApp : null;
  const initData = tg ? (tg.initData || "") : "";

  function extraHeaders() {
    const h = { "Content-Type": "application/json" };
    if (initData) h["X-Init-Data"] = initData;
    return h;
  }

  function el(tag, attrs = {}, children = []) {
    const node = document.createElement(tag);
    Object.entries(attrs).forEach(([k, v]) => {
      if (k === "className") node.className = v;
      else if (k === "text") node.textContent = v;
      else if (k === "html") node.innerHTML = v;
      else node.setAttribute(k, v);
    });
    children.forEach((ch) => {
      if (typeof ch === "string") node.appendChild(document.createTextNode(ch));
      else if (ch) node.appendChild(ch);
    });
    return node;
  }

  async function renderExtraPromo() {
    const zone = document.getElementById("extraPromoZone");
    if (!zone) return;
    try {
      const res = await fetch("/api/extra/top", { headers: extraHeaders() });
      if (!res.ok) return;
      const data = await res.json();
      const topStaff = data.top_staff || data.staff || [];
      if (!Array.isArray(topStaff) || !topStaff.length) return;

      const card = el("div", { className: "card" }, [
        el("div", { className: "section-title", style: "margin-top:0;", text: "Топ команди" }),
        ...topStaff.map((u, idx) =>
          el("div", { className: "item-row" }, [
            el("div", { html: `<strong>#${idx + 1} ${u.name || u.username || "Учасник"}</strong> <span class="tag">${u.count ?? u.sales ?? 0} продажів</span>` }),
          ])
        ),
      ]);
      zone.innerHTML = "";
      zone.appendChild(card);
    } catch (_) {}
  }

  async function renderExtraBalance() {
    const zone = document.getElementById("extraBalanceZone");
    if (!zone) return;
    try {
      const res = await fetch("/api/extra/rules", { headers: extraHeaders() });
      if (!res.ok) return;
      const data = await res.json();
      const rules = data.rules || [];
      if (!Array.isArray(rules) || !rules.length) return;

      const card = el("div", { className: "card" }, [
        el("div", { className: "section-title", style: "margin-top:0;", text: "Бонусні правила" }),
        ...rules.map((r) =>
          el("div", { className: "item-row" }, [
            el("div", { html: `<strong>${r.title || r.name || "Правило"}</strong> <span class="tag">+${r.bonus || 0} грн</span>` }),
            el("div", { className: "muted", text: r.condition || r.description || "" }),
          ])
        ),
      ]);
      zone.innerHTML = "";
      zone.appendChild(card);
    } catch (_) {}
  }

  async function renderExtraAdmin() {
    const zone = document.getElementById("extraAdminZone");
    if (!zone) return;
    try {
      const res = await fetch("/api/extra/templates", { headers: extraHeaders() });
      if (!res.ok) return;
      const data = await res.json();
      const tpls = data.templates || [];
      if (!Array.isArray(tpls) || !tpls.length) return;

      const card = el("div", { className: "card" }, [
        el("div", { className: "section-title", style: "margin-top:0;", text: "Шаблони повідомлень" }),
        ...tpls.map((t) =>
          el("div", { className: "item-row" }, [
            el("div", { html: `<strong>${t.code || t.key || "Шаблон"}</strong>` }),
            el("div", { className: "muted", text: t.text || "" }),
          ])
        ),
      ]);
      zone.innerHTML = "";
      zone.appendChild(card);
    } catch (_) {}
  }

  renderExtraPromo();
  renderExtraBalance();
  renderExtraAdmin();
})();

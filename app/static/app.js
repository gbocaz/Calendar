function toast(msg) {
  const el = document.getElementById("toast");
  if (!el) return;
  el.hidden = false;
  el.textContent = msg;
  setTimeout(() => { el.hidden = true; }, 2800);
}

async function api(url, options) {
  const res = await fetch(url, options);
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.detail || data.error || "Error de red");
  return data;
}

function formBody(obj) {
  const body = new FormData();
  Object.entries(obj).forEach(([k, v]) => body.append(k, v));
  return body;
}

function bootPersonas(kind) {
  const rows = document.getElementById("rows");
  const q = document.getElementById("q");
  const extra = document.getElementById(kind === "alumnos" ? "curso" : "tipo");
  const dlg = document.getElementById("dlg");
  const form = document.getElementById("form");
  const conteo = document.getElementById("conteo");

  async function load() {
    const params = new URLSearchParams();
    if (q.value) params.set("q", q.value);
    if (extra && extra.value) params.set(kind === "alumnos" ? "curso" : "tipo", extra.value);
    const data = await api(`/api/${kind}?` + params.toString());
    conteo.textContent = `${data.total} registros`;
    rows.innerHTML = data.items.map((item) => {
      const nombre = item.nombre_titulo || item.nombre;
      const mid = kind === "alumnos"
        ? `<td>${item.curso}</td><td>${item.fecha || "—"}</td><td>${item.proximo || "—"}</td>`
        : `<td>${item.rut}</td><td>${item.tipo}</td><td>${item.fecha || "—"}</td>`;
        const encoded = encodeURIComponent(JSON.stringify(item));
        return `<tr>
        <td>${nombre}</td>
        ${mid}
        <td><button class="toggle ${item.en_calendario ? "on" : ""}" data-id="${item.id}" data-on="${item.en_calendario}" title="Incluir o quitar de Calendar"></button></td>
        <td class="row-actions">
          <button class="btn small ghost" data-edit="${encoded}">Editar</button>
          <button class="btn small ghost" data-del="${item.id}">Sacar</button>
        </td>
      </tr>`;
    }).join("");
  }

  document.getElementById("btn-nuevo").onclick = () => {
    form.reset();
    form.id.value = "";
    document.getElementById("dlg-title").textContent = kind === "alumnos" ? "Agregar alumno" : "Agregar colaborador";
    dlg.showModal();
  };
  document.getElementById("btn-cancelar").onclick = () => dlg.close();
  q.addEventListener("input", () => load());
  extra.addEventListener("change", () => load());

  rows.addEventListener("click", async (ev) => {
    const tog = ev.target.closest(".toggle");
    if (tog) {
      const enabled = tog.dataset.on !== "true";
      try {
        await api(`/api/${kind}/${tog.dataset.id}/calendario`, { method: "POST", body: formBody({ enabled }) });
        toast(enabled ? "Agregado al calendario" : "Quitado del calendario");
        load();
      } catch (err) { toast(err.message); }
      return;
    }
    const del = ev.target.closest("[data-del]");
    if (del && confirm("¿Sacar a esta persona de la lista y de Google Calendar?")) {
      await api(`/api/${kind}/${del.dataset.del}/eliminar`, { method: "POST" });
      toast("Eliminado");
      load();
      return;
    }
    const edit = ev.target.closest("[data-edit]");
    if (edit) {
      const item = JSON.parse(decodeURIComponent(edit.dataset.edit));
      form.id.value = item.id;
      form.nombre.value = item.nombre;
      if (form.curso) form.curso.value = item.curso || "";
      if (form.rut) form.rut.value = item.rut || "";
      if (form.tipo) form.tipo.value = item.tipo || "DOCENTE";
      if (form.estado) form.estado.value = item.estado || "ACTIVO";
      form.fecha_nacimiento.value = item.fecha || "";
      form.en_calendario.checked = !!item.en_calendario;
      document.getElementById("dlg-title").textContent = "Editar";
      dlg.showModal();
    }
  });

  form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const id = form.id.value;
    const body = formBody({
      nombre: form.nombre.value,
      fecha_nacimiento: form.fecha_nacimiento.value,
      en_calendario: form.en_calendario.checked ? "1" : "0",
    });
    if (kind === "alumnos") body.append("curso", form.curso.value);
    else {
      body.append("rut", form.rut.value);
      body.append("tipo", form.tipo.value);
      body.append("estado", form.estado.value);
    }
    const url = id ? `/api/${kind}/${id}` : `/api/${kind}`;
    try {
      await api(url, { method: "POST", body });
      dlg.close();
      toast("Guardado");
      load();
    } catch (err) { toast(err.message); }
  });

  load().catch((err) => toast(err.message));
}

function bootCalendario() {
  document.querySelectorAll("[data-cal]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const action = btn.dataset.cal;
      try {
        if (action === "sync") {
          const data = await api("/api/calendario/sincronizar", { method: "POST" });
          toast(data.error || `Sincronizado: ${data.added || 0} eventos`);
        } else if (action === "in") {
          await api("/api/calendario/marcar-todos", { method: "POST", body: formBody({ kind: "todos", enabled: true }) });
          toast("Todos quedaron marcados para el calendario");
        } else if (action === "out") {
          await api("/api/calendario/quitar-todos", { method: "POST" });
          toast("Se quitaron todas las personas del calendario");
        }
        setTimeout(() => location.reload(), 700);
      } catch (err) { toast(err.message); }
    });
  });
}

function bootAvisos() {
  const form = document.getElementById("form-aviso");
  form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const body = formBody({
      destinatarios: form.destinatarios.value,
      daily_on: form.daily_on.checked ? "1" : "0",
    });
    await api("/api/avisos/config", { method: "POST", body });
    toast("Configuración guardada");
  });
  document.getElementById("btn-enviar").addEventListener("click", async () => {
    try {
      await api("/api/avisos/config", { method: "POST", body: formBody({
        destinatarios: form.destinatarios.value,
        daily_on: form.daily_on.checked ? "1" : "0",
      }) });
      const data = await api("/api/avisos/enviar", { method: "POST" });
      if (data.compose_url && !data.ok) {
        window.open(data.compose_url, "_blank");
        toast("Se abrió un borrador en Gmail. Elige el correo y envía, sin clave aquí.");
      } else if (data.ok) {
        toast(`Enviado a ${data.to}` + (data.from ? ` desde ${data.from}` : ""));
      } else {
        toast(data.error || "No se pudo enviar");
      }
    } catch (err) { toast(err.message); }
  });
  const borrador = document.getElementById("btn-borrador");
  if (borrador) {
    borrador.addEventListener("click", async (ev) => {
      ev.preventDefault();
      await api("/api/avisos/config", { method: "POST", body: formBody({
        destinatarios: form.destinatarios.value,
        daily_on: form.daily_on.checked ? "1" : "0",
      }) });
      const data = await api("/api/avisos/preview");
      window.open(data.compose_url, "_blank");
    });
  }
}

function bootImportar() {
  document.querySelectorAll("form.upload").forEach((form) => {
    form.addEventListener("submit", async (ev) => {
      ev.preventDefault();
      const kind = form.dataset.kind;
      const body = new FormData(form);
      body.set("reemplazar", form.reemplazar.checked ? "1" : "0");
      const result = form.querySelector(".result");
      result.textContent = "Importando…";
      try {
        const data = await api(`/api/importar/${kind}`, { method: "POST", body });
        result.textContent = `Listo: ${data.created} nuevos, ${data.updated} actualizados (total ${data.total}).`;
        toast("Importación lista");
      } catch (err) {
        result.textContent = err.message;
        toast(err.message);
      }
    });
  });
}

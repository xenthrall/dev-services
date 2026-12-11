const root = document.querySelector("#services-root");
const activity = document.querySelector("#activity");
const refreshButton = document.querySelector("#refresh-services");
const refreshTime = document.querySelector("#refresh-time");
const dockerStatus = document.querySelector("#docker-status");
const dialog = document.querySelector("#logs-dialog");
const logOutput = document.querySelector("#logs-output");
const logButton = document.querySelector("#refresh-logs");

const pending = new Map();
const revealed = new Set();
let lastSnapshot = root.querySelector("[data-snapshot]")?.outerHTML;
let statusRequest;
let logRequest;
let noticeTimer;

function notify(message, error = false) {
    clearTimeout(noticeTimer);
    activity.textContent = message;
    activity.dataset.error = String(error);
    noticeTimer = setTimeout(() => { activity.textContent = ""; }, error ? 10000 : 5000);
}

function renderLocalState() {
    const connection = root.querySelector("[data-snapshot]")?.dataset.connection;
    dockerStatus.dataset.state = connection || "offline";
    dockerStatus.lastElementChild.textContent = connection === "online" ? "Docker conectado" : "Docker sin confirmar";

    for (const card of root.querySelectorAll("[data-service]")) {
        const name = card.dataset.service;
        const operation = pending.get(name);
        const button = card.querySelector("[data-action]");
        const status = card.querySelector(".service-status");
        const pendingLabel = operation === "start" ? "Iniciando…" : "Deteniendo…";
        button.disabled = Boolean(operation) || button.hasAttribute("data-blocked");
        button.textContent = operation ? pendingLabel : button.dataset.action === "start" ? "Iniciar" : "Detener";
        status.toggleAttribute("data-pending", Boolean(operation));
        status.lastElementChild.textContent = operation ? pendingLabel : status.dataset.state;

        const toggle = card.querySelector("[data-toggle-password]");
        if (toggle) {
            const visible = revealed.has(name);
            card.querySelector("[data-password]").hidden = !visible;
            card.querySelector("[data-password-mask]").hidden = visible;
            toggle.setAttribute("aria-expanded", String(visible));
            toggle.textContent = visible ? "Ocultar" : "Mostrar";
        }
    }
}

function applySnapshot(snapshot) {
    const markup = snapshot.outerHTML;
    if (markup !== lastSnapshot) {
        const active = document.activeElement;
        const focusKey = root.contains(active) ? active.dataset.focus : null;
        root.replaceChildren(snapshot);
        lastSnapshot = markup;
        renderLocalState();
        if (focusKey) {
            root.querySelector(`[data-focus="${CSS.escape(focusKey)}"]`)?.focus({ preventScroll: true });
        }
    } else {
        renderLocalState();
    }
}

async function refreshServices(force = false) {
    if (statusRequest && !force) return;
    statusRequest?.abort();
    const request = new AbortController();
    statusRequest = request;
    refreshButton.disabled = true;
    try {
        const response = await fetch("/partials/services", { signal: request.signal });
        const html = new DOMParser().parseFromString(await response.text(), "text/html");
        const snapshot = html.querySelector("[data-snapshot]");
        if (!snapshot) throw new Error("No se pudo actualizar el estado.");
        if (statusRequest !== request) return;
        applySnapshot(snapshot);
        refreshTime.textContent = response.ok
            ? `Actualizado ${new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" })}`
            : "Estado sin confirmar";
    } catch (error) {
        if (error.name === "AbortError") return;
        dockerStatus.dataset.state = "offline";
        dockerStatus.lastElementChild.textContent = "Conexión interrumpida";
        refreshTime.textContent = "Estado sin confirmar";
        if (force) notify("No se pudo actualizar el estado.", true);
    } finally {
        if (statusRequest === request) {
            statusRequest = undefined;
            refreshButton.disabled = false;
        }
    }
}

async function manageService(card, operation) {
    const service = card.dataset.service;
    if (pending.has(service)) return;
    pending.set(service, operation);
    renderLocalState();
    try {
        const response = await fetch(`/services/${encodeURIComponent(service)}/${operation}`, {
            method: "POST",
            headers: { "X-Dev-Services": "1" },
        });
        if (!response.ok) throw new Error("No se pudo completar la operación.");
        const html = new DOMParser().parseFromString(await response.text(), "text/html");
        const result = html.querySelector("[data-result]");
        if (result) notify(result.textContent.trim(), result.dataset.error === "true");
    } catch (error) {
        notify(error.message, true);
    } finally {
        pending.delete(service);
        renderLocalState();
        await refreshServices(true);
    }
}

async function copyValue(button) {
    try {
        await navigator.clipboard.writeText(button.dataset.copy);
        notify("Copiado al portapapeles.");
    } catch {
        const field = document.createElement("textarea");
        field.value = button.dataset.copy;
        field.readOnly = true;
        field.className = "clipboard-fallback";
        document.body.append(field);
        field.select();
        let copied = false;
        try {
            copied = document.execCommand("copy");
        } catch {
            // El navegador también puede bloquear la copia por selección.
        } finally {
            field.remove();
            button.focus({ preventScroll: true });
        }
        notify(copied ? "Copiado al portapapeles." : "No se pudo copiar. Selecciona el dato visible para copiarlo.", !copied);
    }
}

async function loadLogs(service) {
    logRequest?.abort();
    const request = new AbortController();
    logRequest = request;
    logOutput.textContent = "Cargando logs…";
    logButton.disabled = true;
    try {
        const response = await fetch(`/services/${encodeURIComponent(service)}/logs`, { signal: request.signal });
        const output = await response.text();
        if (logRequest !== request || !dialog.open) return;
        logOutput.textContent = output;
        logOutput.scrollTop = logOutput.scrollHeight;
    } catch (error) {
        if (error.name !== "AbortError") logOutput.textContent = "No se pudieron cargar los logs.";
    } finally {
        if (logRequest === request) {
            logRequest = undefined;
            logButton.disabled = false;
        }
    }
}

root.addEventListener("click", (event) => {
    const button = event.target.closest("button");
    if (!button) return;
    if (button.hasAttribute("data-copy")) {
        copyValue(button);
        return;
    }
    const card = button.closest("[data-service]");
    if (!card) return;
    const service = card.dataset.service;

    if (button.hasAttribute("data-toggle-password")) {
        if (revealed.has(service)) revealed.delete(service);
        else revealed.add(service);
        renderLocalState();
    } else if (button.hasAttribute("data-logs")) {
        dialog.dataset.service = service;
        document.querySelector("#logs-title").textContent = `Logs de ${card.dataset.label}`;
        dialog.showModal();
        loadLogs(service);
    } else if (button.hasAttribute("data-action")) {
        manageService(card, button.dataset.action);
    }
});

refreshButton.addEventListener("click", () => refreshServices(true));
logButton.addEventListener("click", () => loadLogs(dialog.dataset.service));
dialog.addEventListener("close", () => {
    logRequest?.abort();
    logOutput.textContent = "";
});

renderLocalState();
setInterval(() => { if (!document.hidden) refreshServices(); }, 5000);

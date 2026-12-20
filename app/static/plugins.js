const panel = document.querySelector("main[data-plugins-url]");
const pluginsUrl = panel.dataset.pluginsUrl;
const activeUrl = panel.dataset.activeUrl;
const list = document.querySelector("#plugins");
const playback = document.querySelector("#playback");
const stopButton = document.querySelector("#stop");
const message = document.querySelector("#message");
const uploadForm = document.querySelector("#upload");
const tokenInput = document.querySelector("#token");
const replacementInput = document.querySelector("#replacement-file");

let commandPending = false;
let refreshVersion = 0;
let renderedList = "";
let replacementId;

async function requestJson(url, options = {}) {
    const response = await fetch(url, { cache: "no-store", ...options });
    const payload = await response.json().catch(() => ({}));
    if (!response.ok) {
        throw new Error(payload.error || `Ошибка HTTP ${response.status}.`);
    }
    return payload;
}

function render(state) {
    const active = state.plugins.find(plugin => plugin.id === state.active);
    let status = `Отправка остановлена · ${state.pixel_count} светодиодов`;
    if (!state.led_configured) status = "На сервере не указан STRIP_LED_HOST.";
    if (active) status = `Сейчас воспроизводится «${active.name}» · ${state.pixel_count} светодиодов`;
    if (state.error) status = state.error;
    if (playback.textContent !== status) playback.textContent = status;
    stopButton.disabled = !active;

    const signature = JSON.stringify([state.plugins, state.active, state.led_configured, state.python_enabled]);
    if (signature === renderedList) return;
    renderedList = signature;
    list.replaceChildren(...state.plugins.map(plugin => {
        const row = document.createElement("li");
        const name = document.createElement("span");
        const details = document.createElement("small");
        const actions = document.createElement("div");
        actions.className = "plugin-actions";
        const isPython = plugin.kind === "python";
        const pythonUnavailable = isPython && !state.python_enabled;
        const isActive = plugin.id === state.active;
        name.textContent = plugin.name;
        if (isPython) {
            details.textContent = pythonUnavailable ? "Python · для запуска нужен Docker Compose" : `${plugin.id}.py`;
        } else {
            details.textContent = `${plugin.id} · ${plugin.fps} кадр/с · кадров: ${plugin.frame_count}`;
        }
        name.append(details);
        const start = actionButton(isActive ? "Активен" : "Запустить", () => {
            void change(activeUrl, "PUT", JSON.stringify({ id: plugin.id }));
        });
        start.disabled = !state.led_configured || isActive || pythonUnavailable;
        actions.append(start);
        if (plugin.editable) {
            const replace = actionButton("Заменить", () => chooseReplacement(plugin));
            const remove = actionButton("Удалить", () => deletePlugin(plugin, isActive));
            replace.className = "secondary";
            remove.className = "danger";
            actions.append(replace, remove);
        }
        row.append(name, actions);
        return row;
    }));
}

function actionButton(label, action) {
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = label;
    button.addEventListener("click", action);
    return button;
}

function fileUrl(id) {
    return `${pluginsUrl}/${encodeURIComponent(id)}/file`;
}

function fileBody(file) {
    if (!file.name.endsWith(".py")) return file;
    const body = new FormData();
    body.set("file", file);
    return body;
}

function chooseReplacement(plugin) {
    if (commandPending) return;
    replacementId = plugin.id;
    replacementInput.accept = plugin.kind === "python" ? ".py" : ".json,application/json";
    replacementInput.value = "";
    replacementInput.click();
}

function deletePlugin(plugin, isActive) {
    if (commandPending) return;
    const warning = isActive ? " Отправка кадров остановится." : "";
    if (!window.confirm(`Удалить «${plugin.name}»?${warning}`)) return;
    void change(fileUrl(plugin.id), "DELETE", undefined, async () => {
        message.textContent = `«${plugin.name}» удалён.`;
        await refresh();
    });
}

async function refresh() {
    const version = ++refreshVersion;
    try {
        const state = await requestJson(pluginsUrl);
        if (version === refreshVersion) render(state);
    } catch (error) {
        if (version === refreshVersion) playback.textContent = error.message;
    }
}

async function change(url, method, body, onSuccess = render) {
    if (commandPending) return;
    const token = tokenInput.value;
    if (!token) {
        message.textContent = "Введите токен доступа.";
        tokenInput.focus();
        return;
    }
    commandPending = true;
    refreshVersion++;
    message.textContent = "";
    const headers = { Authorization: `Bearer ${token}` };
    if (body !== undefined && !(body instanceof FormData)) headers["Content-Type"] = "application/json";

    try {
        const result = await requestJson(url, { method, headers, body });
        await onSuccess(result);
    } catch (error) {
        message.textContent = error.message;
    } finally {
        commandPending = false;
    }
}

uploadForm.addEventListener("submit", event => {
    event.preventDefault();
    const file = document.querySelector("#animation").files[0];
    if (!file) return;
    void change(pluginsUrl, "POST", fileBody(file), async plugin => {
        uploadForm.reset();
        message.textContent = `«${plugin.name}» добавлен в список эффектов.`;
        await refresh();
    });
});

replacementInput.addEventListener("change", () => {
    const file = replacementInput.files[0];
    if (!file || !replacementId) return;
    void change(fileUrl(replacementId), "PUT", fileBody(file), async plugin => {
        message.textContent = `«${plugin.name}» обновлён.`;
        await refresh();
    });
});

stopButton.addEventListener("click", () => change(activeUrl, "DELETE"));

async function poll() {
    if (!commandPending) await refresh();
    window.setTimeout(poll, 3000);
}

void poll();

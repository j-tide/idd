// Run in the head so the very first paint uses the user's appearance.
const iddAppearance = (() => {
  const root = document.documentElement;
  const {preferenceKey, systemTheme, legacyPreviewKey} = document.currentScript.dataset;
  const browserTheme = matchMedia("(prefers-color-scheme: dark)");
  const modes = {
    system: {next: "light", zh: "跟随系统", en: "Follow system", path: "M5 4h14a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2ZM12 17v4m-4 0h8"},
    light: {next: "dark", zh: "浅色", en: "Light", path: "M16 12a4 4 0 1 1-8 0 4 4 0 1 1 8 0ZM12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5"},
    dark: {next: "system", zh: "深色", en: "Dark", path: "M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79Z"}
  };
  let mode = "system";
  try {
    const saved = localStorage.getItem(preferenceKey);
    if (Object.hasOwn(modes, saved)) mode = saved;
    if (saved === null && legacyPreviewKey) {
      const legacy = localStorage.getItem(legacyPreviewKey);
      if (legacy !== null) {
        // Older previews persisted dark on startup, even without a user choice.
        mode = legacy === "light" ? "light" : "system";
        localStorage.setItem(preferenceKey, mode);
        localStorage.removeItem(legacyPreviewKey);
      }
    }
  } catch (_) { /* Storage may be disabled. */ }

  let nativeTheme = systemTheme;
  let stream = null;

  function apply() {
    const system = nativeTheme || (browserTheme.matches ? "dark" : "light");
    const theme = mode === "system" ? system : mode;
    if (root.dataset.theme !== theme) {
      root.dataset.theme = theme;
      root.style.colorScheme = theme;
    }
  }

  function stopNativeStream() {
    if (stream) stream.close();
    stream = null;
  }

  function syncNativeStream() {
    if (mode !== "system" || document.hidden) {
      stopNativeStream();
      return;
    }
    if (!systemTheme || stream) return;
    const source = new EventSource("/api/appearance");
    stream = source;
    source.onmessage = event => {
      if (stream !== source) return;
      nativeTheme = event.data;
      apply();
    };
    source.onerror = () => {
      if (stream === source && source.readyState === EventSource.CLOSED) {
        stopNativeStream();
        nativeTheme = null;
        apply();
      }
    };
  }

  apply();
  browserTheme.addEventListener("change", apply);
  if (systemTheme) {
    // A browser with a fixed appearance emits no media event when macOS changes.
    syncNativeStream();
    document.addEventListener("visibilitychange", syncNativeStream);
    window.addEventListener("pagehide", stopNativeStream);
    window.addEventListener("pageshow", syncNativeStream);
  }

  function bind(button) {
    const shape = button.querySelector("path");
    const label = button.querySelector("[data-appearance-label]");
    function render() {
      const current = modes[mode];
      const next = modes[current.next];
      const en = root.lang === "en";
      shape.setAttribute("d", current.path);
      label.textContent = en ? current.en : current.zh;
      button.title = en ? current.en + " selected. Switch to " + next.en + "."
                        : "已选" + current.zh + "，点击切换到" + next.zh;
      button.setAttribute("aria-label", button.title);
    }
    button.addEventListener("click", () => {
      mode = modes[mode].next;
      try { localStorage.setItem(preferenceKey, mode); } catch (_) { /* Apply in memory. */ }
      apply();
      render();
      syncNativeStream();
      if (!matchMedia("(prefers-reduced-motion: reduce)").matches) {
        button.classList.remove("theme-ic-swap");
        void button.offsetWidth;
        button.classList.add("theme-ic-swap");
      }
    });
    render();
    return render;
  }
  return {bind};
})();

"use strict";

(() => {
  const buttons = document.querySelectorAll("[data-theme-toggle]");

  function applyTheme(theme) {
    const activeTheme = theme === "light" ? "light" : "dark";
    document.documentElement.dataset.theme = activeTheme;
    buttons.forEach((button) => {
      const nextTheme = activeTheme === "dark" ? "light" : "dark";
      button.textContent = activeTheme === "dark" ? "☀ Light" : "☾ Dark";
      button.setAttribute("aria-label", `Switch to ${nextTheme} theme`);
      button.setAttribute("aria-pressed", String(activeTheme === "light"));
    });
    document.dispatchEvent(new CustomEvent("geosage:themechange", {
      detail: { theme: activeTheme }
    }));
  }

  let savedTheme = "dark";
  try {
    savedTheme = window.localStorage.getItem("geosage-theme") || "dark";
  } catch (error) {
    savedTheme = "dark";
  }
  applyTheme(savedTheme);

  buttons.forEach((button) => {
    button.addEventListener("click", () => {
      const nextTheme = document.documentElement.dataset.theme === "dark"
        ? "light"
        : "dark";
      applyTheme(nextTheme);
      try {
        window.localStorage.setItem("geosage-theme", nextTheme);
      } catch (error) {
        button.title = "Theme applied for this page; browser storage is unavailable.";
      }
    });
  });
})();

for (const [id, checked] of [
  ["select-all", true],
  ["select-none", false],
])
  document
    .getElementById(id)
    .addEventListener("click", () =>
      document
        .querySelectorAll('input[name="meters"]')
        .forEach((el) => (el.checked = checked)),
    );
document.getElementById("preview-form").addEventListener("submit", () => {
  document.getElementById("loading").hidden = false;
});

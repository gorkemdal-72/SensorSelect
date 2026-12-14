const navButtons = document.querySelectorAll("nav button");
const screens = document.querySelectorAll("main section");

navButtons.forEach((button) => {
  button.addEventListener("click", () => {
    navButtons.forEach((b) => b.classList.toggle("active", b === button));
    screens.forEach((s) => {
      s.hidden = s.id !== button.dataset.screen;
    });
  });
});

async function checkApi() {
  const status = document.getElementById("api-status");
  try {
    const response = await fetch("/api/health");
    const data = await response.json();
    if (data.status !== "ok") throw new Error();
    status.textContent = "Sunucuya bağlı";
    status.classList.add("ok");
  } catch {
    status.textContent = "Sunucuya ulaşılamıyor";
    status.classList.add("error");
  }
}

checkApi();

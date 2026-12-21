const status = await (await fetch("/api/status")).json();
document.getElementById("status").textContent = `Stylist: ${status.stylist_mode}`;

if (!localStorage.getItem("token") && !location.pathname.endsWith("/login.html")) {
  location.replace("/login.html");
}

async function api(path, options = {}) {
  const token = localStorage.getItem("token");
  const res = await fetch("/api" + path, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: "Bearer " + token } : {}),
      ...(options.headers || {}),
    },
  });
  if (res.status === 401) {
    localStorage.removeItem("token");
    if (path !== "/auth/login") {
      location.href = "/login.html";
      return;
    }
  }
  if (!res.ok) throw new Error((await res.json()).detail || "حدث خطأ");
  return res.json();
}
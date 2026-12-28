/* Only the app knows the address for questions about plans. Until it names one, every link stays as written. */
const app = new URL(document.querySelector(".top .btn").href).origin;
const ADDRESS = /^[\w.+-]{1,64}@[\w-]+(\.[\w-]+)+$/;

async function findAddress() {
  try {
    const answer = await fetch(`${app}/api/v1/contact`, { signal: AbortSignal.timeout(5000) });
    const { email } = answer.ok ? await answer.json() : {};
    return typeof email === "string" && email.length <= 254 && ADDRESS.test(email) ? email : null;
  } catch {
    return null;
  }
}

const email = await findAddress();
if (email) {
  document.querySelectorAll("[data-contact]").forEach((link) => {
    link.href = `mailto:${email}?subject=${encodeURIComponent("Anueron plans")}`;
    if (link.dataset.contact === "address") link.textContent = email;
    link.closest("[hidden]")?.removeAttribute("hidden");
  });
}

/* Standards-based Service Worker for optional Web Push (no sensitive data in payload, FR-070) */
self.addEventListener("push", (event) => {
  let data = { title: "Krishi Vyapar", body: "You have a new update.", url: "/notifications/" };
  try {
    if (event.data) {
      data = Object.assign(data, event.data.json());
    }
  } catch (_) {}
  event.waitUntil(
    self.registration.showNotification(data.title, {
      body: data.body,
      data: { url: data.url || "/notifications/" },
    })
  );
});

self.addEventListener("notificationclick", (event) => {
  event.notification.close();
  const url = (event.notification.data && event.notification.data.url) || "/notifications/";
  event.waitUntil(clients.openWindow(url));
});

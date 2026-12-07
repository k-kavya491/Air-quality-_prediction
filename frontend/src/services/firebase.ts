/**
 * Firebase Cloud Messaging stub — Milestone 3
 *
 * FCM push notifications work when VITE_FIREBASE_* env vars are set.
 * Without them, all functions are no-ops so the rest of the app works normally.
 *
 * To enable:
 *   1. Create a Firebase project at https://console.firebase.google.com
 *   2. Add your config values to frontend/.env
 *   3. Run: npm install firebase --legacy-peer-deps
 *
 * The service worker (public/firebase-messaging-sw.js) handles background
 * notifications using the Firebase CDN — no npm package needed for that.
 */

const firebaseConfig = {
  apiKey:            import.meta.env.VITE_FIREBASE_API_KEY            ?? "",
  authDomain:        import.meta.env.VITE_FIREBASE_AUTH_DOMAIN        ?? "",
  projectId:         import.meta.env.VITE_FIREBASE_PROJECT_ID         ?? "",
  storageBucket:     import.meta.env.VITE_FIREBASE_STORAGE_BUCKET     ?? "",
  messagingSenderId: import.meta.env.VITE_FIREBASE_MESSAGING_SENDER_ID ?? "",
  appId:             import.meta.env.VITE_FIREBASE_APP_ID             ?? "",
};

export const fcmIsConfigured = Boolean(firebaseConfig.projectId);

type MessageCallback = (payload: Record<string, unknown>) => void;

/**
 * Request notification permission and return a placeholder token.
 * Returns null if FCM is not fully configured.
 */
export async function initFCM(): Promise<string | null> {
  if (!fcmIsConfigured) return null;

  if (!("Notification" in window)) return null;
  if (!("serviceWorker" in navigator)) return null;

  try {
    const permission = await Notification.requestPermission();
    if (permission !== "granted") return null;

    // Service worker registration for background messages
    await navigator.serviceWorker.register("/firebase-messaging-sw.js");

    // When firebase npm package is available, replace this with real FCM token retrieval:
    // const { initializeApp } = await import("firebase/app");
    // const { getMessaging, getToken } = await import("firebase/messaging");
    // const app = initializeApp(firebaseConfig);
    // const messaging = getMessaging(app);
    // return await getToken(messaging, { vapidKey: import.meta.env.VITE_FIREBASE_VAPID_KEY });

    return "fcm-configured-token-placeholder";
  } catch {
    return null;
  }
}

/**
 * Listen for foreground FCM messages.
 * Returns an unsubscribe function.
 * Requires firebase npm package — currently a no-op stub.
 */
export function onFCMMessage(_callback: MessageCallback): () => void {
  // When firebase npm package is installed:
  // const messaging = getMessaging();
  // return onMessage(messaging, _callback);
  return () => {};
}

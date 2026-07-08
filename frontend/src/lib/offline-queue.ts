/** IndexedDB queue for offline mutations — synced when back online. */

const DB_NAME = "novaro-offline";
const STORE = "queue";
const DB_VERSION = 1;

export type QueuedAction = {
  id: string;
  method: "POST" | "PATCH" | "PUT" | "DELETE";
  url: string;
  body?: unknown;
  createdAt: number;
};

function openDb(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    const req = indexedDB.open(DB_NAME, DB_VERSION);
    req.onerror = () => reject(req.error);
    req.onsuccess = () => resolve(req.result);
    req.onupgradeneeded = () => {
      req.result.createObjectStore(STORE, { keyPath: "id" });
    };
  });
}

export async function enqueueAction(action: Omit<QueuedAction, "id" | "createdAt">): Promise<string> {
  const id = crypto.randomUUID();
  const item: QueuedAction = { ...action, id, createdAt: Date.now() };
  const db = await openDb();
  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE, "readwrite");
    tx.objectStore(STORE).add(item);
    tx.oncomplete = () => resolve(id);
    tx.onerror = () => reject(tx.error);
  });
}

export async function listQueuedActions(): Promise<QueuedAction[]> {
  const db = await openDb();
  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE, "readonly");
    const req = tx.objectStore(STORE).getAll();
    req.onsuccess = () => resolve((req.result as QueuedAction[]).sort((a, b) => a.createdAt - b.createdAt));
    req.onerror = () => reject(req.error);
  });
}

export async function removeQueuedAction(id: string): Promise<void> {
  const db = await openDb();
  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE, "readwrite");
    tx.objectStore(STORE).delete(id);
    tx.oncomplete = () => resolve();
    tx.onerror = () => reject(tx.error);
  });
}

export async function flushOfflineQueue(
  fetchFn: (action: QueuedAction) => Promise<Response>
): Promise<{ synced: number; failed: number }> {
  const items = await listQueuedActions();
  let synced = 0;
  let failed = 0;
  for (const item of items) {
    try {
      const res = await fetchFn(item);
      if (res.ok) {
        await removeQueuedAction(item.id);
        synced++;
      } else {
        failed++;
      }
    } catch {
      failed++;
      break;
    }
  }
  return { synced, failed };
}

/** Cache last-viewed API payloads for offline display. */
const LS_PREFIX = "novaro-cache:";

export function cacheApiResponse(key: string, data: unknown): void {
  try {
    localStorage.setItem(`${LS_PREFIX}${key}`, JSON.stringify({ data, at: Date.now() }));
  } catch {
    /* quota */
  }
}

export function readCachedApiResponse<T>(key: string, maxAgeMs = 86400000): T | null {
  try {
    const raw = localStorage.getItem(`${LS_PREFIX}${key}`);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as { data: T; at: number };
    if (Date.now() - parsed.at > maxAgeMs) return null;
    return parsed.data;
  } catch {
    return null;
  }
}

import { control } from "@/config/control";

// Wire bounds mirror backend/app/schemas.py (ASSISTANT_*); changing them is a contract revision.
export const assistant = {
  apiPrefix: control.apiPrefix,
  endpoints: { session: "/auth/session", status: "/assistant", ask: "/assistant/ask" },
  limits: { message: 1000, turn: 1500, history: 6 },
  // Local CPU inference is slow; the server bounds its own work and refuses extra load.
  requestTimeoutMilliseconds: 150000,
  // The control page announces its selected workspace so answers can use that state.
  workspaceEvent: "synqharbor:workspace",
} as const;

export const control = {
  apiPrefix: process.env.NEXT_PUBLIC_API_PREFIX ?? "/api/v1",
  pollMilliseconds: 3000,
  // While the live update stream is connected, polling only runs as a slow safety net.
  livePollMilliseconds: 30000,
  // After the browser gives up on the stream (an error response), try it again this much later.
  liveReopenMilliseconds: 15000,
  requestTimeoutMilliseconds: 15000,
  limits: { name: 80, title: 100, text: 4000, sourceBytes: 4000, passwordMin: 12, passwordMax: 128, mentions: 10 },
  endpoints: {
    session: "/auth/session", register: "/auth/register", login: "/auth/login",
    logout: "/auth/logout", workspaces: "/workspaces", capabilities: "/capabilities",
    acceptInvitation: "/invitations/accept",
    mfaVerify: "/auth/mfa/verify", mfaEnroll: "/auth/mfa/enroll",
    mfaConfirm: "/auth/mfa/confirm", mfaDisable: "/auth/mfa/disable", sessions: "/auth/sessions",
    events: "/events",
  },
} as const;

if (!/^\/[a-zA-Z0-9/_-]+$/.test(control.apiPrefix))
  throw new Error("API prefix must be a same-origin path");

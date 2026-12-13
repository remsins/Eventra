type RegistrationResponse = {
  id: number;
  email: string;
  role: string;
  created_at: string;
};

export type LoginResponse = {
  access_token: string;
  token_type: "bearer";
  expires_in: number;
};

type Credentials = {
  email: string;
  password: string;
};

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? "").replace(/\/+$/, "");

async function postJson<T>(path: string, body: Credentials): Promise<T> {
  let response: Response;

  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
  } catch {
    throw new Error(
      "Could not reach the API. Make sure the backend is running and try again.",
    );
  }

  const payload: unknown = await response.json().catch(() => null);

  if (!response.ok) {
    const detail =
      typeof payload === "object" && payload !== null && "detail" in payload
        ? payload.detail
        : null;

    if (typeof detail === "string") {
      throw new Error(detail);
    }

    if (Array.isArray(detail)) {
      const messages = detail
        .map((item) => {
          if (
            typeof item === "object" &&
            item !== null &&
            "msg" in item &&
            typeof item.msg === "string"
          ) {
            return item.msg;
          }
          return null;
        })
        .filter((message): message is string => Boolean(message));

      if (messages.length > 0) {
        throw new Error(messages.join(" "));
      }
    }

    throw new Error(`The request failed (${response.status}). Please try again.`);
  }

  return payload as T;
}

export function registerAccount(credentials: Credentials) {
  return postJson<RegistrationResponse>("/api/auth/register", credentials);
}

export function loginAccount(credentials: Credentials) {
  return postJson<LoginResponse>("/api/auth/login", credentials);
}


export type CurrentUser = {
  id: number;
  email: string;
  role: "user" | "admin";
  created_at: string;
};

export class AuthApiError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "AuthApiError";
    this.status = status;
  }
}

export async function getCurrentUser(accessToken: string): Promise<CurrentUser> {
  let response: Response;

  try {
    response = await fetch(`${API_BASE_URL}/api/auth/me`, {
      headers: { Authorization: `Bearer ${accessToken}` },
    });
  } catch {
    throw new Error("Could not reach the API to verify your session.");
  }

  const payload: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    const detail =
      typeof payload === "object" && payload !== null && "detail" in payload
        ? payload.detail
        : null;
    throw new AuthApiError(
      typeof detail === "string" ? detail : "Could not verify your session.",
      response.status,
    );
  }

  return payload as CurrentUser;
}


export type PasswordChangeRequest = {
  current_password: string;
  new_password: string;
};

export async function changeAccountPassword(
  accessToken: string,
  passwords: PasswordChangeRequest,
): Promise<void> {
  let response: Response;

  try {
    response = await fetch(`${API_BASE_URL}/api/auth/change-password`, {
      method: "POST",
      headers: {
        Authorization: `Bearer ${accessToken}`,
        "Content-Type": "application/json",
      },
      body: JSON.stringify(passwords),
    });
  } catch {
    throw new Error("Could not reach the API. Check that the backend is running.");
  }

  if (response.status === 204) return;

  const payload: unknown = await response.json().catch(() => null);
  const detail =
    typeof payload === "object" && payload !== null && "detail" in payload
      ? payload.detail
      : null;

  if (typeof detail === "string") {
    throw new AuthApiError(detail, response.status);
  }

  if (Array.isArray(detail)) {
    const messages = detail
      .map((item) => {
        if (
          typeof item === "object" &&
          item !== null &&
          "msg" in item &&
          typeof item.msg === "string"
        ) {
          return item.msg;
        }
        return null;
      })
      .filter((message): message is string => Boolean(message));

    if (messages.length > 0) {
      throw new AuthApiError(messages.join(" "), response.status);
    }
  }

  throw new AuthApiError(
    `The request failed (${response.status}). Please try again.`,
    response.status,
  );
}

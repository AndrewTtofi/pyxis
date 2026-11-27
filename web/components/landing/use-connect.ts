"use client";

import { useState } from "react";

import { type AccountType, isAccountType, saveAccountType } from "@/lib/account-type";
import { api } from "@/lib/api";
import { useApi } from "@/lib/use-api";

type Profile = { account_type?: string };

/**
 * The connect flow the landing's buttons share: save the "What do you want to manage?" choice when it
 * changed, then POST /bank/connect and follow the consent URL (in MOCK_MODE that is our own callback,
 * so "Try the demo" and "Connect Bank of Cyprus" both land on Maria's briefing).
 */
export function useConnect() {
  const profile = useApi<Profile>("/profile");
  const saved: AccountType = isAccountType(profile.data?.account_type) ? profile.data.account_type : "both";
  const [picked, setPicked] = useState<AccountType | null>(null);
  const choice = picked ?? saved;
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);

  async function connect() {
    setBusy(true);
    setFailed(false);
    try {
      if (choice !== saved) await saveAccountType(choice);
      const { authorize_url } = await api.post<{ authorize_url: string }>("/bank/connect");
      window.location.assign(authorize_url);
    } catch {
      setFailed(true);
      setBusy(false);
    }
  }

  const importHref = choice === "personal" ? "/import?workspace=personal" : "/import";
  return { choice, setChoice: setPicked, busy, failed, connect, importHref };
}

export type Connect = ReturnType<typeof useConnect>;

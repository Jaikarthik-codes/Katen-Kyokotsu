import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../../api/client";
import type { Category, CustomTheme, Device, PushReport, Settings } from "../../api/types";
import type { ThemeTokens } from "../../theme/themes";

export const settingsKey = ["settings"] as const;
const categoriesKey = ["categories"] as const;
const devicesKey = ["auth", "devices"] as const;

export function useSettings() {
  return useQuery({ queryKey: settingsKey, queryFn: () => api.get<Settings>("/settings") });
}

export type SettingsPatch = Partial<Omit<Settings, "custom_theme">> & { custom_theme?: CustomTheme | null };

export function useUpdateSettings() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (patch: SettingsPatch) => api.patch<Settings>("/settings", patch),
    onSuccess: (data) => {
      qc.setQueryData(settingsKey, data);
      return Promise.all([
        qc.invalidateQueries({ queryKey: settingsKey }),
        qc.invalidateQueries({ queryKey: ["today"] }),
      ]);
    },
  });
}

/** The one place that maps frontend tokens (accentInk) to the API's custom_theme (accent_ink). */
export function tokensToCustomTheme(t: ThemeTokens): CustomTheme {
  return {
    bg: t.bg,
    card: t.card,
    text: t.text,
    muted: t.muted,
    accent: t.accent,
    accent_ink: t.accentInk,
    done: t.done,
    warm: t.warm,
    font: t.font,
    radius: t.radius,
  };
}

export interface CategoryInput {
  name: string;
  color: string;
  icon: string;
}

function useRefreshCategories() {
  const qc = useQueryClient();
  return () =>
    Promise.all([
      qc.invalidateQueries({ queryKey: categoriesKey }),
      qc.invalidateQueries({ queryKey: ["routines"] }),
      qc.invalidateQueries({ queryKey: ["routine"] }),
      qc.invalidateQueries({ queryKey: ["today"] }),
    ]);
}

export function useCreateCategory() {
  const refresh = useRefreshCategories();
  return useMutation({
    mutationFn: (body: CategoryInput) => api.post<Category>("/categories", body),
    onSuccess: refresh,
  });
}

export function useUpdateCategory() {
  const refresh = useRefreshCategories();
  return useMutation({
    mutationFn: ({ id, ...body }: Partial<CategoryInput> & { id: string }) =>
      api.patch<Category>(`/categories/${id}`, body),
    onSuccess: refresh,
  });
}

export function useDeleteCategory() {
  const refresh = useRefreshCategories();
  return useMutation({
    mutationFn: (id: string) => api.del(`/categories/${id}`),
    onSuccess: refresh,
  });
}

export function useDevices() {
  return useQuery({ queryKey: devicesKey, queryFn: () => api.get<Device[]>("/auth/devices") });
}

export function useChangePin() {
  return useMutation({
    mutationFn: (v: { current_pin: string; new_pin: string }) => api.put("/auth/pin", v),
  });
}

export function useRevokeAll() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => api.post<{ revoked: number }>("/auth/revoke-all"),
    onSuccess: () => qc.invalidateQueries({ queryKey: devicesKey }),
  });
}

export function useSendTestPush() {
  return useMutation({ mutationFn: () => api.post<PushReport>("/push/test") });
}

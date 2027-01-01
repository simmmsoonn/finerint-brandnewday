"use client";
/** The backend's data as React Query hooks. Screens use these and never call fetch themselves. */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { tidy } from "@/lib/report";
import { api } from "./client";
import type { Case, ChatMessage, ChatTurn, CompanyLookup, Design, FoundPrice, LoggedIn, MarketBoard, Need, NewCase, PageView, Plan, PlanEdit, ReportDocument, ReportView, Sheet, SourceDocument, UpdateForm, UpdateRequest, User } from "./types";

export const keys = {
  me: ["me"] as const,
  cases: ["cases"] as const,
  case: (id: string) => ["case", id] as const,
  plan: (id: string) => ["case", id, "plan"] as const,
  needs: (id: string) => ["case", id, "needs"] as const,
  documents: (id: string) => ["case", id, "documents"] as const,
  report: (id: string) => ["case", id, "report"] as const,
  document: (id: string) => ["case", id, "report-document"] as const,
  chat: (id: string) => ["case", id, "chat"] as const,
};

export const useMe = () => useQuery({ queryKey: keys.me, queryFn: () => api<User>("/api/auth/me"), staleTime: 300_000 });
export const useCases = () => useQuery({ queryKey: keys.cases, queryFn: () => api<Case[]>("/api/cases"), refetchInterval: 15_000 });
export const useCase = (id: string) => useQuery({ queryKey: keys.case(id), queryFn: () => api<Case>(`/api/cases/${id}`) });
export const usePlan = (id: string, enabled = true) => useQuery({ queryKey: keys.plan(id), queryFn: () => api<Plan>(`/api/cases/${id}/plan`), enabled });
export const useDocuments = (id: string) => useQuery({ queryKey: keys.documents(id), queryFn: () => api<SourceDocument[]>(`/api/cases/${id}/documents`) });
export const useReport = (id: string) => useQuery({ queryKey: keys.report(id), queryFn: () => api<ReportView>(`/api/cases/${id}/report`), select: tidy });
export const useReportDocument = (id: string) => useQuery({ queryKey: keys.document(id), queryFn: () => api<ReportDocument>(`/api/cases/${id}/report/document`), refetchOnWindowFocus: false });
export const useChat = (id: string) => useQuery({ queryKey: keys.chat(id), queryFn: () => api<ChatMessage[]>(`/api/cases/${id}/chat`), refetchOnWindowFocus: false });

export const usePage = (id: string, pageId: string, factId?: string | null) =>
  useQuery({ queryKey: ["case", id, "page", pageId, factId ?? ""], queryFn: () => api<PageView>(`/api/cases/${id}/pages/${pageId}${factId ? `?fact_id=${encodeURIComponent(factId)}` : ""}`), staleTime: Infinity });

export const useCompanyLookup = (search: { name?: string; stock_code?: string } | null) =>
  useQuery({
    queryKey: ["lookup", search],
    queryFn: ({ signal }) => api<CompanyLookup>(`/api/companies/lookup?${new URLSearchParams(search as Record<string, string>)}`, { signal }),
    enabled: search !== null,
    staleTime: 600_000,
    retry: false,
  });

/** Signs in or makes an account, then forgets everything the last person's screens had loaded. */
export function useSignIn(path: "/api/auth/login" | "/api/auth/register" | "/api/auth/reset") {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (body: Record<string, string>) => api<LoggedIn>(path, { method: "POST", body }),
    onSuccess: (person) => {
      client.clear();
      client.setQueryData(keys.me, { name: person.name, email: person.email });
    },
  });
}

export function useLogout() {
  const client = useQueryClient();
  return useMutation({ mutationFn: () => api<void>("/api/auth/logout", { method: "POST" }), onSettled: () => client.clear() });
}

export function useCreateCase() {
  const client = useQueryClient();
  return useMutation({ mutationFn: (body: NewCase) => api<Case>("/api/cases", { method: "POST", body }), onSuccess: () => client.invalidateQueries({ queryKey: keys.cases }) });
}

/** Actions on one case. Each one refreshes everything about that case. */
export function useCaseAction<Input = void, Output = unknown>(id: string, run: (input: Input) => Promise<Output>) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: run,
    onSuccess: async () => {
      await Promise.all([client.invalidateQueries({ queryKey: keys.case(id) }), client.invalidateQueries({ queryKey: keys.cases })]);
    },
  });
}
export const useStartRun = (id: string) => useCaseAction(id, () => api<Case>(`/api/cases/${id}/runs`, { method: "POST" }));
/** Works the report out again with what was missing. There is no new research, so it takes a few minutes. */
export const useUpdateReport = (id: string) => useCaseAction(id, (body: UpdateRequest) => api<Case>(`/api/cases/${id}/update`, { method: "POST", body }));
export const useUpdateForm = (id: string) => useQuery({ queryKey: ["update", id], queryFn: () => api<UpdateForm>(`/api/cases/${id}/update`), gcTime: 0, staleTime: Infinity }); // Read once: a later answer must not change what somebody is typing
/** What a full result can't do without and only the person can bring. Asked on the plan page. */
export const useNeeds = (id: string) => useQuery({ queryKey: keys.needs(id), queryFn: () => api<Need[]>(`/api/cases/${id}/needs`) });
export const useStopRun = (id: string) => useCaseAction(id, () => api<Case>(`/api/cases/${id}/stop`, { method: "POST" }));
export const useEditPlan = (id: string) => useCaseAction(id, (body: PlanEdit) => api<Plan>(`/api/cases/${id}/plan`, { method: "PUT", body }));
export const useApprovePlan = (id: string) => useCaseAction(id, () => api<Case>(`/api/cases/${id}/plan/approve`, { method: "POST" }));
export const useDeleteCase = (id: string) => useCaseAction(id, () => api<void>(`/api/cases/${id}`, { method: "DELETE" }));
export const useDeleteDocument = (id: string) => useCaseAction(id, (documentId: string) => api<void>(`/api/cases/${id}/documents/${documentId}`, { method: "DELETE" }));
export const useSaveDocument = (id: string) => useMutation({ mutationFn: (body: { report_id: string; sheets: Sheet[] }) => api<ReportDocument>(`/api/cases/${id}/report/document`, { method: "PUT", body }), onError: () => {} }); // The editor shows the problem itself. Going to the login screen would lose the text
export const useRestoreDocument = (id: string) => useCaseAction(id, () => api<ReportDocument>(`/api/cases/${id}/report/document`, { method: "DELETE" }));
export const useDesigns = () => useQuery({ queryKey: ["designs"], queryFn: () => api<Design[]>("/api/designs"), staleTime: Infinity });
/** Another look for the same report. The kept document gets only the name of the design, so text that isn't saved yet is never replaced. */
export function useChooseDesign(id: string) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (design: string) => api<ReportDocument>(`/api/cases/${id}/report/document/design`, { method: "PUT", body: { design } }),
    onSuccess: ({ design }) => client.setQueryData<ReportDocument>(keys.document(id), (old) => old && { ...old, design }),
  });
}
/** The ten largest Hong Kong shares. The server looks for a new trading day by itself, so the page only asks again while it does, and every half hour. */
export const useMarket = () => useQuery({ queryKey: ["market"], queryFn: () => api<MarketBoard>("/api/market"), retry: false, staleTime: 60_000, refetchInterval: (query) => (query.state.data?.updating ? 4_000 : 1_800_000) });
/** The last closing price on or before a date, from a data service that allows it. Without one, the person types the price. */
export const useSharePrice = (code: string, asOf: string, wanted: boolean) =>
  useQuery({ queryKey: ["price", code, asOf], queryFn: () => api<FoundPrice>(`/api/companies/price?${new URLSearchParams({ stock_code: code, as_of: asOf })}`), enabled: wanted && Boolean(code && asOf), staleTime: 3_600_000, retry: false, refetchOnWindowFocus: false });
export const askKey = (id: string) => ["ask", id] as const;
export const useAsk = (id: string) => useMutation({ mutationKey: askKey(id), mutationFn: (text: string) => api<ChatTurn>(`/api/cases/${id}/chat`, { method: "POST", body: { text } }) });
export function useClearChat(id: string) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: () => api<void>(`/api/cases/${id}/chat`, { method: "DELETE" }),
    onSuccess: () => {
      const asked = client.getMutationCache();
      asked.findAll({ mutationKey: askKey(id) }).forEach((question) => asked.remove(question)); // Also the last one's error
      client.setQueryData<ChatMessage[]>(keys.chat(id), []);
    },
  });
}

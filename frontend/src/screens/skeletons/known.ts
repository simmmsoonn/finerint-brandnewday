import { useQueryClient } from "@tanstack/react-query";
import { keys } from "@/api/hooks";
import type { Case } from "@/api/types";

/** What the app already knows about a case, such as from the list of cases, while its newest data is on its way. */
export function useKnownCase(id: string): Case | undefined {
  const client = useQueryClient();
  return client.getQueryData<Case>(keys.case(id)) ?? client.getQueryData<Case[]>(keys.cases)?.find((item) => item.id === id);
}

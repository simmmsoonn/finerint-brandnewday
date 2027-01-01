"use client";
import { useMutation, useMutationState, useQueryClient } from "@tanstack/react-query";
import { upload } from "@/api/client";
import { keys } from "@/api/hooks";
import type { SourceDocument } from "@/api/types";
import { uploadForm } from "@/lib/files";

export type Sent = { file: File; type: string; publishedOn: string };

/**
 * Files that are on their way to a case that exists already. They go one after the other, because the backend reads each one fully before it answers.
 * The list is kept beside the screens, so a person can look at another screen and come back.
 */
export function usePlanUploads(id: string) {
  const client = useQueryClient();
  const mutationKey = ["upload", id];
  const { mutate } = useMutation({
    mutationKey,
    scope: { id: `upload-${id}` }, // One at a time
    gcTime: Infinity, // A file that failed stays in the list until the person decides
    mutationFn: ({ file, type, publishedOn }: Sent) => upload<SourceDocument>(`/api/cases/${id}/documents`, uploadForm(file, type, publishedOn)),
    onSuccess: (document) => {
      client.setQueryData<SourceDocument[]>(keys.documents(id), (old) => old && [...old.filter((item) => item.id !== document.id), document]);
      void client.invalidateQueries({ queryKey: keys.documents(id) });
      void client.invalidateQueries({ queryKey: keys.needs(id) }); // A file of the wrong kind is then named on the plan page
    },
  });
  const all = useMutationState({ filters: { mutationKey, exact: true }, select: ({ mutationId, state }) => ({ key: mutationId, sent: state.variables as Sent, status: state.status, error: state.error }) });
  const waiting = all.filter((item) => item.status === "pending" || item.status === "error");
  const forget = (key: number) => {
    const made = client.getMutationCache();
    made.findAll({ mutationKey, exact: true }).filter((item) => item.mutationId === key).forEach((item) => made.remove(item));
  };
  return {
    waiting,
    sending: waiting.some((item) => item.status === "pending"),
    send: (files: Sent[]) => files.forEach((file) => mutate(file)),
    forget,
    again: (key: number, sent: Sent) => {
      forget(key);
      mutate(sent);
    },
  };
}

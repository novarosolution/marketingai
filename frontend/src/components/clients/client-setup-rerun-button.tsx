"use client";

import { useRouter } from "next/navigation";
import { useMutation } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import { Btn } from "@/components/ui/btn";

export function ClientSetupRerunButton({ clientId }: { clientId: string }) {
  const router = useRouter();
  const { toast } = useToast();
  const rerun = useMutation({
    mutationFn: async () => {
      await api.post(`/clients/setup-wizard/${clientId}/rerun`);
    },
    onSuccess: () => {
      toast("Setup wizard reopened", "success");
      router.push(`/clients/setup/${clientId}`);
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });
  return (
    <Btn variant="ghost" className="text-xs" onClick={() => rerun.mutate()} disabled={rerun.isPending}>
      Re-run setup
    </Btn>
  );
}

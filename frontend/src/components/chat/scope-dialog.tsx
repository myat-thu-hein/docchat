"use client";

import { useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Label } from "@/components/ui/label";
import { useDocuments } from "@/hooks/use-documents";

/** Choose which documents a conversation searches. `null` = the whole collection. */
export function ScopeDialog({
  open,
  onOpenChange,
  collectionId,
  initial,
  confirmLabel,
  onConfirm,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  collectionId: string;
  initial: string[] | null;
  confirmLabel: string;
  onConfirm: (documentIds: string[] | null) => void;
}) {
  const { data: documents } = useDocuments(collectionId);
  const ready = documents?.filter((d) => d.status === "ready") ?? [];
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [initialized, setInitialized] = useState(false);

  // Each time the dialog opens, tick the documents the chat currently uses
  // (all of them when it searches the whole collection). Waits for the list to load.
  useEffect(() => {
    if (!open) return setInitialized(false);
    if (initialized || !documents) return;
    const readyIds = documents.filter((d) => d.status === "ready").map((d) => d.id);
    setSelected(new Set(initial ?? readyIds));
    setInitialized(true);
  }, [open, initialized, documents, initial]);

  const toggle = (id: string, on: boolean) =>
    setSelected((s) => {
      const copy = new Set(s);
      if (on) copy.add(id);
      else copy.delete(id);
      return copy;
    });

  const all = ready.length > 0 && ready.every((d) => selected.has(d.id));

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Which documents should answers come from?</DialogTitle>
          <DialogDescription>Only ready documents can be searched.</DialogDescription>
        </DialogHeader>
        <div className="max-h-72 space-y-3 overflow-y-auto">
          <Label className="font-semibold">
            <Checkbox
              checked={all}
              onCheckedChange={(on) => setSelected(new Set(on ? ready.map((d) => d.id) : []))}
            />
            All documents in this collection
          </Label>
          {ready.map((d) => (
            <Label key={d.id} className="pl-6 font-normal">
              <Checkbox
                checked={selected.has(d.id)}
                onCheckedChange={(on) => toggle(d.id, on === true)}
              />
              <span className="truncate">{d.filename}</span>
            </Label>
          ))}
        </div>
        <DialogFooter>
          <Button variant="outline" onClick={() => onOpenChange(false)}>
            Cancel
          </Button>
          <Button
            disabled={selected.size === 0}
            onClick={() => {
              onConfirm(all ? null : [...selected]);
              onOpenChange(false);
            }}
          >
            {confirmLabel}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

import { cn } from "@/lib/utils";

// wyglad przycisku wyboru w formularzach pytan
export const chip = (on: boolean) =>
  cn("border px-3 py-1 text-sm", on ? "border-acc text-acc" : "border-line text-mut hover:text-fg");

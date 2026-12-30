import type { JobIn } from "@/api/generation";

// strategie generowania w kolejnosci na listach
export const strategies: JobIn["strategy"][] = ["few_shot", "zero_shot", "two_step", "critic"];

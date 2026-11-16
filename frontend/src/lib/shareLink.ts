// token z linku udostepniania (.../share/<token>) albo sam token
export function tokenFromLink(text: string): string | null {
  const m = text.trim().match(/(?:\/share\/)?([A-Za-z0-9_-]{8,32})\/?$/);
  return m ? m[1] : null;
}

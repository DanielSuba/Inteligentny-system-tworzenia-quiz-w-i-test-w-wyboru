// fragment zrodla z podswietlonym cytatem (jesli da sie go znalezc)
export function Highlighted({ text, quote }: { text: string; quote: string }) {
  const at = quote ? text.toLowerCase().indexOf(quote.toLowerCase().trim()) : -1;
  if (at < 0) return <>{text}</>;
  const end = at + quote.trim().length;
  return (
    <>
      {text.slice(0, at)}
      <mark className="bg-[color-mix(in_srgb,var(--acc)_35%,transparent)] text-fg">
        {text.slice(at, end)}
      </mark>
      {text.slice(end)}
    </>
  );
}

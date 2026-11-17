/**
 * The landing page's one bold element: a page of a document with a highlighted
 * passage, and the answer that cites it in the same highlighter yellow.
 */
export function HeroVisual() {
  return (
    <div className="relative mx-auto w-full max-w-lg pb-10 lg:pb-0" aria-hidden="true">
      <div className="rotate-[-1.5deg] rounded-lg border bg-card p-7 pb-36 font-serif text-[15px] leading-7 text-muted-foreground shadow-sm">
        <p className="mb-3 font-sans text-xs text-muted-foreground">Employee handbook, page 3</p>
        <p className="mb-3 font-sans text-lg font-semibold text-foreground">
          2. Home office equipment
        </p>
        <p>
          <mark className="citation-mark text-foreground">
            New remote and hybrid employees receive a one-time home office stipend of EUR 750
          </mark>{" "}
          (or USD 800 for US-based staff) to buy a desk, chair, monitor or other equipment. Receipts
          must be submitted within 60 days of the start date.
        </p>
        <p className="mt-3">
          In addition, every employee receives a monthly internet allowance of EUR 40, paid
          automatically with the salary.
        </p>
      </div>
      <div className="absolute right-[-4%] bottom-0 w-[82%] rotate-[1deg] rounded-lg border bg-background p-5 shadow-xl sm:right-[-8%]">
        <p className="mb-2 font-sans text-sm text-muted-foreground">
          How much is the home office stipend?
        </p>
        <p className="font-serif text-[15px] leading-7">
          You get a one-time stipend of <strong>EUR 750</strong> for home office equipment
          <span className="mx-1 inline-flex h-5 min-w-5 items-center justify-center rounded-sm bg-highlight px-1 align-middle font-sans text-[11px] font-bold text-highlight-ink">
            1
          </span>
        </p>
      </div>
    </div>
  );
}

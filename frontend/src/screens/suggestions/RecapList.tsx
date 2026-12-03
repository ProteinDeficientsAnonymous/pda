import { type Recap, RECAP_STATUS_LABELS } from '@/api/suggestions';

export function RecapList({ recaps }: { recaps: Recap[] }) {
  if (recaps.length === 0) return null;
  return (
    <section className="mt-10">
      <h2 className="mb-4 text-xl font-medium">what we heard</h2>
      <div className="flex flex-col gap-6">
        {recaps.map((recap) => (
          <article key={recap.questionId ?? recap.wallId} className="flex flex-col gap-2">
            {recap.questionText ? (
              <h3 className="text-base font-medium">{recap.questionText}</h3>
            ) : null}
            {recap.intro ? <p className="text-sm whitespace-pre-line">{recap.intro}</p> : null}
            <ul className="flex flex-col gap-2">
              {recap.items.map((item, index) => (
                <li key={index} className="flex items-start justify-between gap-3 text-sm">
                  <span>{item.text}</span>
                  <span className="border-border-strong text-muted shrink-0 rounded-full border px-2 py-0.5 text-xs">
                    {RECAP_STATUS_LABELS[item.status]}
                  </span>
                </li>
              ))}
            </ul>
          </article>
        ))}
      </div>
    </section>
  );
}

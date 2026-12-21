import type { Editor } from '@tiptap/react';
import { useState } from 'react';
import { Link } from 'react-router-dom';

import { extractApiError } from '@/api/apiErrors';
import { useSpeechTemplate, useUpdateSpeechTemplate } from '@/api/eventSpeech';
import { AutosaveStatus } from '@/components/AutosaveStatus';
import { RichEditor } from '@/components/RichEditor/RichEditor';
import { SpeechBlankExtension } from '@/components/RichEditor/SpeechBlankExtension';
import { ClubVariableMenu, SpeechBlankMenu } from '@/components/RichEditor/SpeechBlankMenu';
import { Textarea } from '@/components/ui/Textarea';
import { useAutosave } from '@/hooks/useAutosave';
import { ContentContainer, ContentError, ContentLoading } from '@/screens/public/ContentContainer';
import { cn } from '@/utils/cn';

const BLANK_EDITOR_PROPS = {
  extraExtensions: [SpeechBlankExtension],
  toolbarExtra: (editor: Editor) => <SpeechBlankMenu editor={editor} />,
};

const CLUB_EDITOR_PROPS = {
  extraExtensions: [SpeechBlankExtension],
  toolbarExtra: (editor: Editor) => <ClubVariableMenu editor={editor} />,
};

type SpeechTab = 'official' | 'club';

const TABS: { value: SpeechTab; label: string }[] = [
  { value: 'official', label: 'official event speech' },
  { value: 'club', label: 'club meetup speech' },
];

function parseRoles(text: string): string[] {
  return text
    .split('\n')
    .map((line) => line.trim())
    .filter(Boolean);
}

function useSectionAutosave(onSave: (value: string) => Promise<void>) {
  const [error, setError] = useState<string | null>(null);
  const autosave = useAutosave({
    onSave: (value) =>
      onSave(value).then(
        () => {
          setError(null);
        },
        (err: unknown) => {
          setError(extractApiError(err));
          throw err;
        },
      ),
  });
  return { ...autosave, error };
}

function SectionShell({
  title,
  status,
  error,
  children,
  onBlur,
}: {
  title: string;
  status: Parameters<typeof AutosaveStatus>[0]['status'];
  error: string | null;
  children: React.ReactNode;
  onBlur: () => void;
}) {
  return (
    <section onBlur={onBlur} className="flex flex-col gap-2">
      <div className="flex items-center gap-2">
        <h2 className="text-lg font-medium">{title}</h2>
        <AutosaveStatus status={status} />
      </div>
      {children}
      {error ? (
        <p role="alert" className="text-destructive text-sm">
          {error}
        </p>
      ) : null}
    </section>
  );
}

function PmSection({
  title,
  initial,
  onSave,
  editorProps = BLANK_EDITOR_PROPS,
}: {
  title: string;
  initial: string;
  onSave: (pm: string) => Promise<void>;
  editorProps?: typeof BLANK_EDITOR_PROPS;
}) {
  const [draft, setDraft] = useState(initial);
  const autosave = useSectionAutosave(onSave);

  return (
    <SectionShell
      title={title}
      status={autosave.status}
      error={autosave.error}
      onBlur={() => {
        void autosave.flush(draft);
      }}
    >
      <RichEditor
        value={draft}
        onChange={(next) => {
          setDraft(next);
          autosave.schedule(next);
        }}
        placeholder={title}
        {...editorProps}
      />
    </SectionShell>
  );
}

function OpenRolesSection({
  initial,
  onSave,
}: {
  initial: string[];
  onSave: (roles: string[]) => Promise<void>;
}) {
  const [text, setText] = useState(initial.join('\n'));
  const autosave = useSectionAutosave((value) => onSave(parseRoles(value)));

  return (
    <SectionShell
      title="open roles"
      status={autosave.status}
      error={autosave.error}
      onBlur={() => {
        void autosave.flush(text);
      }}
    >
      <Textarea
        label="open roles"
        hint="one role per line"
        rows={5}
        value={text}
        onChange={(e) => {
          setText(e.target.value);
          autosave.schedule(e.target.value);
        }}
      />
    </SectionShell>
  );
}

function SpeechTabs({ tab, onChange }: { tab: SpeechTab; onChange: (tab: SpeechTab) => void }) {
  return (
    <div role="tablist" aria-label="speech" className="mb-6 flex flex-wrap gap-1">
      {TABS.map((t) => {
        const active = tab === t.value;
        return (
          <button
            key={t.value}
            type="button"
            role="tab"
            aria-selected={active}
            onClick={() => {
              onChange(t.value);
            }}
            className={cn(
              'rounded-full px-3 py-1 text-xs transition-colors',
              active
                ? 'bg-brand-600 text-brand-on'
                : 'bg-surface-dim text-foreground-secondary hover:bg-surface-raised',
            )}
          >
            {t.label}
          </button>
        );
      })}
    </div>
  );
}

export default function SpeechTemplateScreen() {
  const { data, isPending, isError } = useSpeechTemplate();
  const update = useUpdateSpeechTemplate();
  const [tab, setTab] = useState<SpeechTab>('official');

  if (isPending) return <ContentLoading />;
  if (isError) return <ContentError message="couldn't load the speech template — try refreshing" />;

  return (
    <ContentContainer>
      <Link to="/admin" className="text-muted mb-4 inline-block text-sm hover:underline">
        ← back to admin
      </Link>
      <h1 className="mb-4 text-2xl font-medium tracking-tight">event speech</h1>
      <SpeechTabs tab={tab} onChange={setTab} />
      {tab === 'club' ? (
        <>
          <p className="text-foreground-tertiary mb-6 text-sm">
            club hosts read this at every club meetup. use a blockquote for speaker notes. +
            variable inserts the club name.
          </p>
          <PmSection
            title="club meetup speech"
            initial={data.clubPm}
            editorProps={CLUB_EDITOR_PROPS}
            onSave={async (clubPm) => {
              await update.mutateAsync({ clubPm });
            }}
          />
        </>
      ) : (
        <>
          <p className="text-foreground-tertiary mb-6 text-sm">
            use a blockquote for speaker notes — they show as asides and aren&apos;t read aloud.
            insert blanks with + blank; facilitators fill them in per event.
          </p>
          <div className="flex flex-col gap-8">
            <PmSection
              title="everyone hears this"
              initial={data.sharedPm}
              onSave={async (sharedPm) => {
                await update.mutateAsync({ sharedPm });
              }}
            />
            <PmSection
              title="walks only"
              initial={data.walkPm}
              onSave={async (walkPm) => {
                await update.mutateAsync({ walkPm });
              }}
            />
            <PmSection
              title="restaurants only"
              initial={data.restaurantPm}
              onSave={async (restaurantPm) => {
                await update.mutateAsync({ restaurantPm });
              }}
            />
            <OpenRolesSection
              initial={data.openRoles}
              onSave={async (openRoles) => {
                await update.mutateAsync({ openRoles });
              }}
            />
          </div>
        </>
      )}
    </ContentContainer>
  );
}

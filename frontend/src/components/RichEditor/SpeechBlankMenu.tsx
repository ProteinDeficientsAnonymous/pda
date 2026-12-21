import type { Editor } from '@tiptap/react';

import { Menu, MenuItem } from './RichEditorToolbar';
import {
  CLUB_VARIABLES,
  type ClubVariableKey,
  SPEECH_BLANKS,
  type SpeechBlankKey,
} from './SpeechBlankExtension';

type ChipKey = SpeechBlankKey | ClubVariableKey;

function ChipMenu({
  editor,
  label,
  chips,
}: {
  editor: Editor;
  label: string;
  chips: Partial<Record<ChipKey, { label: string }>>;
}) {
  return (
    <Menu label={label} active={false} trigger={<span className="text-xs">{label}</span>}>
      {(close) =>
        (Object.keys(chips) as ChipKey[]).map((key) => (
          <MenuItem
            key={key}
            active={false}
            onClick={() => {
              editor.chain().focus().insertSpeechBlank(key).run();
              close();
            }}
          >
            {chips[key]?.label}
          </MenuItem>
        ))
      }
    </Menu>
  );
}

export function SpeechBlankMenu({ editor }: { editor: Editor }) {
  return <ChipMenu editor={editor} label="+ blank" chips={SPEECH_BLANKS} />;
}

export function ClubVariableMenu({ editor }: { editor: Editor }) {
  return <ChipMenu editor={editor} label="+ variable" chips={CLUB_VARIABLES} />;
}

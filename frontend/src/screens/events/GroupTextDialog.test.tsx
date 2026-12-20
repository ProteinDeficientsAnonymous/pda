import { fireEvent, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import type { TextRecipients } from '@/api/textRecipients';

import { GroupTextDialog } from './GroupTextDialog';

const toastSuccess = vi.hoisted(() => vi.fn());
const toastError = vi.hoisted(() => vi.fn());
vi.mock('sonner', () => ({
  toast: {
    success: (m: string) => {
      toastSuccess(m);
    },
    error: (m: string) => {
      toastError(m);
    },
  },
}));

interface RecipientsQueryResult {
  data: TextRecipients | undefined;
  isPending: boolean;
  isError: boolean;
}
const useTextRecipients = vi.fn<() => RecipientsQueryResult>();
vi.mock('@/api/textRecipients', () => ({
  useTextRecipients: () => useTextRecipients(),
}));

function recipients(overrides: Partial<TextRecipients> = {}): TextRecipients {
  return {
    attending: ['+15551112222'],
    maybe: ['+15559990000'],
    cantGo: ['+15553334444'],
    waitlisted: [],
    invited: [],
    coHosts: [],
    ...overrides,
  };
}

function mockLoaded(data: TextRecipients) {
  useTextRecipients.mockReturnValue({ data, isPending: false, isError: false });
}

const noop = () => {};
const originalUserAgent = navigator.userAgent;

beforeEach(() => {
  toastSuccess.mockClear();
  toastError.mockClear();
  useTextRecipients.mockReset();
  Object.defineProperty(navigator, 'userAgent', {
    value: 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)',
    configurable: true,
  });
});

afterEach(() => {
  Object.defineProperty(navigator, 'userAgent', { value: originalUserAgent, configurable: true });
  vi.restoreAllMocks();
});

describe('GroupTextDialog', () => {
  it('shows a loading state while recipients load', () => {
    useTextRecipients.mockReturnValue({ data: undefined, isPending: true, isError: false });
    render(<GroupTextDialog eventId="e1" open onClose={noop} />);
    expect(screen.getByText(/loading numbers/i)).toBeInTheDocument();
  });

  it('shows an error state when the fetch fails', () => {
    useTextRecipients.mockReturnValue({ data: undefined, isPending: false, isError: true });
    render(<GroupTextDialog eventId="e1" open onClose={noop} />);
    expect(screen.getByText(/couldn't load numbers/i)).toBeInTheDocument();
  });

  it('defaults to going + maybe selected', () => {
    mockLoaded(recipients());
    render(<GroupTextDialog eventId="e1" open onClose={noop} />);
    const pressed = screen.getAllByRole('button', { pressed: true }).map((el) => el.textContent);
    expect(pressed).toEqual(['going1', 'maybe1']);
    expect(screen.getAllByRole('button', { pressed: false }).map((el) => el.textContent)).toContain(
      "can't go1",
    );
  });

  it('renders an sms: group-draft link (Apple /open?addresses= form) for the selected groups', () => {
    mockLoaded(recipients());
    render(<GroupTextDialog eventId="e1" open onClose={noop} />);
    const link = screen.getByRole('link', { name: /text them/i });
    expect(link).toHaveAttribute('href', 'sms:/open?addresses=+15551112222,+15559990000');
  });

  it('updates the sms: link when a group is toggled', () => {
    mockLoaded(recipients());
    render(<GroupTextDialog eventId="e1" open onClose={noop} />);
    fireEvent.click(screen.getByRole('button', { name: /^maybe/i }));
    fireEvent.click(screen.getByRole('button', { name: /can't go/i }));
    const link = screen.getByRole('link', { name: /text them/i });
    expect(link).toHaveAttribute('href', 'sms:/open?addresses=+15551112222,+15553334444');
  });

  it('copies numbers via the secondary copy action and closes', async () => {
    mockLoaded(recipients());
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, 'clipboard', { value: { writeText }, configurable: true });
    const onClose = vi.fn();

    render(<GroupTextDialog eventId="e1" open onClose={onClose} />);
    fireEvent.click(screen.getByRole('button', { name: /copy numbers instead/i }));
    await vi.waitFor(() => {
      expect(writeText).toHaveBeenCalledWith('+15551112222, +15559990000');
    });
    expect(onClose).toHaveBeenCalled();
  });

  it('does not offer a group with no textable people', () => {
    mockLoaded(recipients({ maybe: [], cantGo: [] }));
    render(<GroupTextDialog eventId="e1" open onClose={noop} />);
    expect(screen.queryByRole('button', { name: /^maybe/i })).toBeNull();
    expect(screen.queryByRole('button', { name: /invited/i })).toBeNull();
  });

  it('offers the invited group when invited phones are present', () => {
    mockLoaded(recipients({ invited: ['+15558887777'] }));
    render(<GroupTextDialog eventId="e1" open onClose={noop} />);
    expect(screen.getByRole('button', { name: /invited/i })).toBeInTheDocument();
  });

  it('counts co-hosts in the selected numbers without a chip', () => {
    mockLoaded(recipients({ coHosts: ['+15550001111'] }));
    render(<GroupTextDialog eventId="e1" open onClose={noop} />);
    expect(screen.getByText(/3 numbers selected/i)).toBeInTheDocument();
    expect(screen.getByText(/co-hosts are always included/i)).toBeInTheDocument();
  });

  it('still lets you text co-hosts when no group has a number', () => {
    mockLoaded(
      recipients({
        attending: [],
        maybe: [],
        cantGo: [],
        coHosts: ['+15550001111'],
      }),
    );
    render(<GroupTextDialog eventId="e1" open onClose={noop} />);
    expect(screen.getByText(/1 number selected/i)).toBeInTheDocument();
  });

  it('shows an empty state when no group has a number', () => {
    mockLoaded(recipients({ attending: [], maybe: [], cantGo: [], waitlisted: [], invited: [] }));
    render(<GroupTextDialog eventId="e1" open onClose={noop} />);
    expect(screen.getByText(/no one has a number/i)).toBeInTheDocument();
  });

  describe('splitting into smaller texts', () => {
    const many = Array.from({ length: 25 }, (_, i) => `+1555100${String(i).padStart(4, '0')}`);

    it('sends one text to everyone until split is turned on', () => {
      mockLoaded(recipients({ attending: many, maybe: [] }));
      render(<GroupTextDialog eventId="e1" open onClose={noop} />);
      expect(screen.getByRole('switch', { name: /split into smaller texts/i })).toHaveAttribute(
        'aria-checked',
        'false',
      );
      expect(screen.getByRole('link', { name: /text them/i })).toHaveAttribute(
        'href',
        `sms:/open?addresses=${many.join(',')}`,
      );
    });

    it('offers one link per batch of 20 by default once split is on', () => {
      mockLoaded(recipients({ attending: many, maybe: [] }));
      const onClose = vi.fn();
      render(<GroupTextDialog eventId="e1" open onClose={onClose} />);
      fireEvent.click(screen.getByRole('switch', { name: /split into smaller texts/i }));

      expect(screen.queryByRole('link', { name: /text them/i })).toBeNull();
      const first = screen.getByRole('link', { name: 'text 1–20' });
      expect(first).toHaveAttribute('href', `sms:/open?addresses=${many.slice(0, 20).join(',')}`);
      expect(screen.getByRole('link', { name: 'text 21–25' })).toHaveAttribute(
        'href',
        `sms:/open?addresses=${many.slice(20).join(',')}`,
      );

      fireEvent.click(first);
      expect(onClose).not.toHaveBeenCalled();
      expect(first).toHaveTextContent('1–20 ✓');
    });

    it('uses the people-per-text number you enter', () => {
      mockLoaded(recipients({ attending: many, maybe: [] }));
      render(<GroupTextDialog eventId="e1" open onClose={noop} />);
      fireEvent.click(screen.getByRole('switch', { name: /split into smaller texts/i }));
      fireEvent.change(screen.getByLabelText(/people per text/i), { target: { value: '10' } });

      expect(
        screen
          .getAllByRole('link', { name: /^text \d/ })
          .map((el) => el.getAttribute('aria-label')),
      ).toEqual(['text 1–10', 'text 11–20', 'text 21–25']);
    });
  });

  it('resets the selection to defaults when reopened', () => {
    mockLoaded(recipients());
    const { rerender } = render(<GroupTextDialog eventId="e1" open onClose={noop} />);
    fireEvent.click(screen.getByRole('button', { name: /^maybe/i }));
    expect(screen.getAllByRole('button', { pressed: true }).map((el) => el.textContent)).toEqual([
      'going1',
    ]);

    rerender(<GroupTextDialog eventId="e1" open={false} onClose={noop} />);
    rerender(<GroupTextDialog eventId="e1" open onClose={noop} />);

    expect(screen.getAllByRole('button', { pressed: true }).map((el) => el.textContent)).toEqual([
      'going1',
      'maybe1',
    ]);
  });

  it('resets the selection to defaults when the event changes', () => {
    mockLoaded(recipients());
    const { rerender } = render(<GroupTextDialog eventId="e1" open onClose={noop} />);
    fireEvent.click(screen.getByRole('button', { name: /^maybe/i }));
    expect(screen.getAllByRole('button', { pressed: true }).map((el) => el.textContent)).toEqual([
      'going1',
    ]);

    rerender(<GroupTextDialog eventId="e2" open onClose={noop} />);

    expect(screen.getAllByRole('button', { pressed: true }).map((el) => el.textContent)).toEqual([
      'going1',
      'maybe1',
    ]);
  });
});

import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { type Reserve, useReserve } from '@/api/reserve';
import { renderWithProviders } from '@/test/render';

import { ReserveTable } from './ReserveTable';

vi.mock('@/api/reserve', () => ({ useReserve: vi.fn() }));

const mockUseReserve = vi.mocked(useReserve);

function withData(data: Reserve | undefined) {
  mockUseReserve.mockReturnValue({ data } as ReturnType<typeof useReserve>);
}

const entry = (
  id: string,
  label: string,
  leftOver: number,
  facilitatorDrinks = 0,
  year = 2026,
) => ({
  id,
  label,
  year,
  collected: 0,
  paidOut: 0,
  facilitatorDrinks,
  leftOver,
});

beforeEach(() => vi.clearAllMocks());

describe('ReserveTable', () => {
  it('renders a row per entry plus totals', () => {
    withData({
      entries: [
        entry('1', '4/25 donut walk', 74.03, 10.5),
        entry('2', '5/9 spicy moon brunch', -39.64),
      ],
      updatedAt: new Date(2026, 10, 15),
    });

    renderWithProviders(<ReserveTable />);

    const spicyMoon = screen.getByText('5/9 spicy moon brunch').closest('tr')!;
    expect(within(spicyMoon).getByText('−$39.64')).toBeInTheDocument();
    const total = screen.getByText('total').closest('tr')!;
    expect(within(total).getByText('$10.50')).toBeInTheDocument();
    expect(within(total).getByText('+$34.39')).toBeInTheDocument();
    expect(screen.getByText(/no-show or cancel late \(as of nov 15, 2026\)/)).toBeInTheDocument();
  });

  it('lists only years from 2026 with entries and defaults to the latest', async () => {
    withData({
      entries: [
        entry('1', 'old walk', 5, 0, 2025),
        entry('2', 'spring walk', 10, 0, 2026),
        entry('3', 'new year brunch', 20, 0, 2027),
      ],
      updatedAt: null,
    });

    renderWithProviders(<ReserveTable />);

    const picker = screen.getByLabelText('year');
    expect(
      within(picker)
        .getAllByRole('option')
        .map((o) => o.textContent),
    ).toEqual(['2026', '2027']);
    expect(picker).toHaveValue('2027');
    expect(screen.getByText('new year brunch')).toBeInTheDocument();
    expect(screen.queryByText('spring walk')).not.toBeInTheDocument();

    await userEvent.selectOptions(picker, '2026');

    expect(screen.getByText('spring walk')).toBeInTheDocument();
    expect(screen.queryByText('new year brunch')).not.toBeInTheDocument();
    expect(screen.queryByText('old walk')).not.toBeInTheDocument();
  });

  it('starts each year with the previous years left over, from 2026 on', async () => {
    withData({
      entries: [
        entry('1', 'old walk', 5, 0, 2025),
        entry('2', 'spring walk', 10, 0, 2026),
        entry('3', 'fall walk', 2.5, 0, 2026),
        entry('4', 'new year brunch', -20, 0, 2027),
      ],
      updatedAt: null,
    });

    renderWithProviders(<ReserveTable />);

    const start = () => screen.getByText('start balance').closest('tr')!;
    const total = () => screen.getByText('total').closest('tr')!;
    expect(within(start()).getByText('+$12.50')).toBeInTheDocument();
    expect(within(total()).getByText('−$7.50')).toBeInTheDocument();

    await userEvent.selectOptions(screen.getByLabelText('year'), '2026');

    expect(within(start()).getByText('+$0.00')).toBeInTheDocument();
    expect(within(total()).getByText('+$12.50')).toBeInTheDocument();
  });

  it('renders nothing when there are no entries', () => {
    withData({ entries: [], updatedAt: null });

    const { container } = renderWithProviders(<ReserveTable />);

    expect(container).toBeEmptyDOMElement();
  });
});

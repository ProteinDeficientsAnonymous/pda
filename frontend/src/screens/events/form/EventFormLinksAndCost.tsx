import type { EventFormValues } from '@/api/eventWrites';
import { TextField } from '@/components/ui/TextField';

interface Props {
  values: EventFormValues;
  onChange: (patch: Partial<EventFormValues>) => void;
  errors: Partial<Record<keyof EventFormValues, string>>;
}

export function EventFormLinks({ values, onChange, errors }: Props) {
  return (
    <div className="flex flex-col gap-4">
      <TextField
        label="whatsapp group"
        value={values.whatsappLink}
        onChange={(e) => {
          onChange({ whatsappLink: e.target.value });
        }}
        placeholder="https://chat.whatsapp.com/…"
        maxLength={200}
        error={errors.whatsappLink}
      />
      <TextField
        label="partiful"
        value={values.partifulLink}
        onChange={(e) => {
          onChange({ partifulLink: e.target.value });
        }}
        placeholder="https://partiful.com/…"
        maxLength={200}
        error={errors.partifulLink}
      />
      <TextField
        label="other link"
        value={values.otherLink}
        onChange={(e) => {
          onChange({ otherLink: e.target.value });
        }}
        placeholder="https://…"
        maxLength={200}
        error={errors.otherLink}
      />
    </div>
  );
}

interface MoneyProps extends Props {
  optionsPriced?: boolean;
}

export function EventFormMoney({ values, onChange, optionsPriced = false }: MoneyProps) {
  return (
    <div className="flex flex-col gap-4">
      <TextField
        label="price"
        value={values.price}
        onChange={(e) => {
          onChange({ price: e.target.value });
        }}
        placeholder="20"
        inputMode="decimal"
        maxLength={12}
        hint={
          optionsPriced
            ? 'not used — your questions have a price per option, so guests pay for what they pick'
            : 'dollar amount per person — only for covering costs (food, supplies, etc)'
        }
      />
      <TextField
        label="price note"
        value={values.priceNote}
        onChange={(e) => {
          onChange({ priceNote: e.target.value });
        }}
        placeholder="deposit, or sliding scale $6–$8"
        maxLength={100}
        hint="shown next to the price — leave the price blank for a range"
      />
      <TextField
        label="venmo"
        value={values.venmoLink}
        onChange={(e) => {
          onChange({ venmoLink: e.target.value });
        }}
        placeholder="@handle or venmo.com URL"
        maxLength={100}
      />
      <TextField
        label="cash app"
        value={values.cashappLink}
        onChange={(e) => {
          onChange({ cashappLink: e.target.value });
        }}
        placeholder="$handle or cash.app URL"
        maxLength={100}
      />
      <TextField
        label="zelle"
        value={values.zelleInfo}
        onChange={(e) => {
          onChange({ zelleInfo: e.target.value });
        }}
        placeholder="email address or phone number"
        maxLength={300}
      />
    </div>
  );
}

export type DraftValues = Record<string, string | boolean | null>;
type FormatField = { name: string; type?: string; required?: boolean };

export function draftPayload(values: DraftValues, fields: FormatField[]): DraftValues {
  const formatted: DraftValues = { ...values, contacted_supplier: values.contacted_supplier ?? false };
  for (const field of fields) {
    if (formatted[field.name] !== '') continue;
    if (field.type === 'date' || field.type === 'number') {
      formatted[field.name] = null;
    } else if (field.required) {
      delete formatted[field.name];
    }
  }
  return formatted;
}

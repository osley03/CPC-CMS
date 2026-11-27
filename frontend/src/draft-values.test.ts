import { describe, expect, it } from 'vitest';
import { draftPayload } from './draft-values';

describe('draftPayload', () => {
  it('keeps incomplete drafts valid without removing explicit declarations', () => {
    const fields = [{name: 'subject', required: true}, {name: 'amount', type: 'number'}, {name: 'district'}];
    const input = {subject: '', amount: '', district: '', accuracy_declared: false, privacy_acknowledged: true};
    expect(draftPayload(input, fields)).toEqual({
      amount: null, district: '', accuracy_declared: false, privacy_acknowledged: true, contacted_supplier: false,
    });
    expect(input.subject).toBe('');
  });

  it('preserves the original currency and the decimal string', () => {
    expect(draftPayload({amount: '12.50', currency: 'ZWG', contacted_supplier: true}, [])).toEqual({
      amount: '12.50', currency: 'ZWG', contacted_supplier: true,
    });
  });
});

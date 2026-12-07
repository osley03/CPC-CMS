import { afterEach, describe, expect, it, vi } from 'vitest';
import { api } from './api';

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('api errors', () => {
  it('includes the HTTP status and Vercel request ID for non-JSON errors', async () => {
    vi.stubGlobal('document', {cookie: ''});
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response('Internal Server Error', {
      status: 500,
      headers: {'content-type': 'text/html', 'x-vercel-id': 'iad1::example'},
    })));

    await expect(api('complaints/draft/', {}))
      .rejects.toThrow('The request failed (HTTP 500). Reference: iad1::example.');
  });
});

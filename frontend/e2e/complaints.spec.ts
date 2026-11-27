import { expect, test } from '@playwright/test';

test('a new complaint reaches verified closure through scoped staff and consumer workspaces', async ({page}) => {
  async function signIn(role: string) {
    await page.goto('/login');
    await page.getByLabel('Email address').fill(role + '@demo.example');
    await page.getByLabel('Password', {exact: true}).fill('Fictional-ICPCMS-2026!');
    const signedIn = page.waitForResponse(response => response.url().endsWith('/api/v1/login/') && response.request().method() === 'POST');
    await page.getByRole('button', {name: 'Sign in', exact: true}).click();
    expect((await signedIn).ok()).toBe(true);
    await expect(page).toHaveURL(/\/complaints$/);
  }
  async function switchRole(role: string, complaintUrl: string) {
    await page.getByRole('button', {name: 'Sign out'}).click();
    await expect(page.getByRole('link', {name: 'Sign in', exact: true})).toBeVisible();
    await signIn(role);
    await page.goto(complaintUrl);
  }
  async function advance(target: string, status: string, note = '', officer?: string) {
    await page.getByLabel('Next status').selectOption(target);
    if (officer) await page.getByRole('combobox', {name: /^Officer/}).selectOption({label: officer});
    if (note) await page.getByLabel('Internal workflow note').fill(note);
    await page.getByRole('button', {name: 'Save status update'}).click();
    await expect(page.locator('.detail-grid .status')).toHaveText(status);
  }
  await signIn('consumer');
  await page.getByRole('link', {name: 'Lodge a complaint'}).click();
  await page.getByRole('button', {name: 'Continue'}).click();
  await page.getByLabel('Business name').fill('Fictional Test Supplier');
  await page.getByRole('combobox', {name: /^Province/}).selectOption('harare');
  await page.getByRole('button', {name: 'Continue'}).click();
  await page.getByRole('combobox', {name: /^Category/}).selectOption('Product quality');
  await page.getByLabel('Subject', {exact: true}).fill('Fictional faulty toaster');
  await page.getByLabel('What happened?').fill('The toaster failed during its first use.');
  await page.getByRole('button', {name: 'Continue'}).click();
  await page.getByRole('button', {name: 'Continue'}).click();
  await page.getByLabel('Remedy type').selectOption('refund');
  await page.getByLabel('Describe the outcome you are seeking').fill('A refund of 25 USD');
  await page.getByRole('button', {name: 'Continue'}).click();
  await page.getByLabel('File', {exact: true}).setInputFiles({
    name: 'fictional-receipt.pdf', mimeType: 'application/pdf', buffer: Buffer.from('%PDF-1.7\nFictional test receipt'),
  });
  await page.getByRole('button', {name: 'Upload evidence'}).click();
  await expect(page.getByText(/Awaiting malware scan/)).toBeVisible();

  await page.getByRole('button', {name: 'Continue'}).click();
  await page.getByLabel(/I acknowledge/).check();
  await page.getByLabel(/I declare/).check();
  await page.getByRole('button', {name: 'Submit complaint', exact: true}).click();
  await expect(page.getByRole('heading', {name: 'Fictional faulty toaster'})).toBeVisible();
  const complaintUrl = page.url();
  await expect(page.getByText("fictional-receipt.pdf", {exact: true})).toBeVisible();

  await switchRole('intake', complaintUrl);
  await page.getByLabel('Activity type').selectOption('information_request');
  await page.getByLabel('Subject', {exact: true}).fill('Receipt information');
  await page.getByLabel('Details', {exact: true}).fill('Please confirm the purchase amount.');
  await page.getByRole('button', {name: 'Save activity'}).click();
  await expect(page.getByRole('heading', {name: 'Receipt information'})).toBeVisible();
  await advance('accepted', 'Accepted');

  await switchRole('consumer', complaintUrl);
  await page.getByLabel('Activity type').selectOption('information_response');
  await page.getByLabel('Subject', {exact: true}).fill('Purchase amount confirmed');
  await page.getByLabel('Details', {exact: true}).fill('The purchase amount was 25 USD.');
  await page.getByRole('combobox', {name: /^Information request/}).selectOption({label: 'Receipt information'});
  await page.getByRole('button', {name: 'Save activity'}).click();
  await expect(page.getByRole('heading', {name: 'Purchase amount confirmed'})).toBeVisible();

  await switchRole('supervisor', complaintUrl);
  await advance('assigned', 'Assigned', '', 'officer@demo.example');
  await switchRole('officer', complaintUrl);
  await advance('investigating', 'Investigating');
  await page.getByRole('combobox', {name: /^Remedy/}).selectOption('refund');
  await page.getByLabel('Description', {exact: true}).fill('Refund the original purchase amount.');
  await page.getByLabel('Due date').fill('2027-01-15');
  await page.getByLabel('Amount', {exact: true}).fill('25.00');
  await page.getByRole('combobox', {name: /^Currency/}).selectOption('USD');
  await page.getByRole('button', {name: 'Record proposed obligation'}).click();
  await expect(page.getByText('Refund the original purchase amount.')).toBeVisible();
  await advance('proposed', 'Resolution proposed', 'Fictional refund proposed');

  await switchRole('supervisor', complaintUrl);
  await advance('approved', 'Remedy approved');
  await switchRole('compliance', complaintUrl);
  await page.getByText('Record compliance assessment').click();
  await page.getByRole('combobox', {name: /^Finding/}).selectOption('verified');
  await page.getByLabel('Evidence and findings').fill('Fictional payment verified.');
  await page.getByRole('button', {name: 'Record finding'}).click();
  await expect(page.getByText('verified', {exact: true})).toBeVisible();
  await advance('verified', 'Remedy verified', 'All agreed obligations were verified.');

  await switchRole('consumer', complaintUrl);
  await page.getByLabel('Activity type').selectOption('remedy_confirmation');
  await page.getByLabel('Subject', {exact: true}).fill('Refund received');
  await page.getByLabel('Details', {exact: true}).fill('The fictional refund was received.');
  await page.getByRole('button', {name: 'Save activity'}).click();
  await expect(page.getByRole('heading', {name: 'Refund received'})).toBeVisible();
  for (const label of ['Overall satisfaction', 'Communication', 'Resolution']) {
    await page.getByRole('combobox', {name: label, exact: true}).selectOption('5');
  }
  await page.getByRole('button', {name: 'Submit feedback'}).click();
  await expect(page.getByRole('heading', {name: 'Rate your experience'})).toHaveCount(0);

  await switchRole('supervisor', complaintUrl);
  await advance('closed', 'Closed', 'Fictional complaint resolved.');
  await page.getByRole('link', {name: 'Reports'}).click();
  await expect(page.getByRole('heading', {name: 'Operations report'})).toBeVisible();
  await expect(page.getByRole('heading', {name: 'Consumer satisfaction'})).toBeVisible();
});

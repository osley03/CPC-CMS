import { expect, test } from '@playwright/test';

test('sign-in opens the consumer workspace and renders database complaints', async ({ page }) => {
  await page.goto('/login');
  await page.getByLabel('Email address').fill('consumer@demo.example');
  await page.getByLabel('Password', {exact: true}).fill('Fictional-ICPCMS-2026!');
  const response = page.waitForResponse(result => result.url().endsWith('/api/v1/login/') && result.request().method() === 'POST');
  await page.getByRole('button', {name: 'Sign in', exact: true}).click();
  expect((await response).status()).toBe(200);
  await expect(page.getByRole('heading', {name: 'My complaints'})).toBeVisible();
  await expect(page.getByRole('link', {name: 'Fictional example: faulty desk lamp'})).toBeVisible();
});

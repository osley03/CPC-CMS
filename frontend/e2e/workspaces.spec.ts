import { expect, test } from '@playwright/test';
import { roles, workspaceModules } from '../src/workspaces';

for (const [role, [title, home]] of Object.entries(roles)) {
  test(role + ' sees its authorised modules', async ({ page }) => {
    await page.goto('/login');
    await page.getByLabel('Email address').fill(role + '@demo.example');
    await page.getByLabel('Password', {exact: true}).fill('Fictional-ICPCMS-2026!');
    await page.getByRole('button', {name: 'Sign in', exact: true}).click();
    await expect(page).toHaveURL(new RegExp(home + '$'));
    const sidebar = page.getByRole('navigation', {name: 'Workspace modules'});
    await expect(sidebar.getByRole('link')).toHaveText(workspaceModules([role]).map(item => item.label));
    await expect(page.locator('.module-sidebar')).toContainText(title);
    for (const module of workspaceModules([role])) {
      await sidebar.getByRole("link", {name: module.label, exact: true}).click();
      await expect(page).toHaveURL(new RegExp(module.path + "$"));
      await expect(page.locator("main h1")).toBeVisible();
      await expect(page.locator("main [role=alert]")).toHaveCount(0);
    }
    const denied = role === 'super_admin' ? '/supplier' : '/legal-templates';
    await page.goto(denied);
    await expect(page.getByRole('heading', {name: 'Module unavailable for this account'})).toBeVisible();
  });
}

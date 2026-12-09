import { expect, test } from '@playwright/test'

// KO is not in the default watchlist (served by /api/v1/watchlist/default), so the page starts with it unwatched.
test('a stock can be watched and an alert set on it, and both show on the watchlist', async ({ page }) => {
  await page.goto('/stocks/KO')
  await page.getByRole('button', { name: 'Add KO to watchlist' }).click()
  await expect(page.getByRole('button', { name: 'Remove KO from watchlist' })).toBeVisible()

  await page.getByRole('button', { name: 'Set Alert' }).click()
  const dialog = page.getByRole('dialog')
  await dialog.getByRole('button', { name: /Rises Above/ }).click()
  await dialog.locator('input[type="number"]').fill('1000')
  await dialog.getByRole('button', { name: 'Set Alert' }).click()
  await expect(dialog).toBeHidden()

  await page.goto('/us/watchlist')
  await expect(page.getByRole('link', { name: 'KO', exact: true }).first()).toBeVisible()
  const alert = page.getByRole('listitem').filter({ hasText: 'KO' }).filter({ hasText: '≥ $1,000.00' })
  await expect(alert).toBeVisible()

  // Clean up: the alert can be deleted from the watchlist page.
  await alert.getByRole('button', { name: 'Delete alert' }).click()
  await expect(alert).toHaveCount(0)
})

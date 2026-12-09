import { expect, test } from '@playwright/test'

test('a position can be added to the portfolio and deleted again', async ({ page }) => {
  await page.goto('/global/portfolio')
  await page.getByRole('button', { name: 'Add Position' }).click()
  await page.getByPlaceholder('e.g. NVDA, D05.SI, BBCA.JK, CSPX.L').fill('KO')
  await page.getByPlaceholder('e.g. NVIDIA Corporation').fill('Coca-Cola Company')
  await page.getByPlaceholder('e.g. 100').fill('3')
  await page.getByPlaceholder('e.g. 115.00').fill('60')
  await page.getByRole('button', { name: 'Save Position' }).click()

  const row = page.locator('tr', { hasText: 'Coca-Cola Company' })
  await expect(row).toBeVisible()

  await row.getByTitle('Delete position').click()
  await expect(page.locator('tr', { hasText: 'Coca-Cola Company' })).toHaveCount(0)
})

test('P9: a market tab is a filtered view with a link to the whole portfolio', async ({ page }) => {
  await page.goto('/us/portfolio')
  await expect(page.getByTestId('market-share')).toBeVisible()
  await expect(page.getByRole('link', { name: /Whole portfolio on Global/ })).toHaveAttribute('href', '/global/portfolio')
  await expect(page.getByText(/Position Caps & Risk Metrics/)).toHaveCount(0)
})
